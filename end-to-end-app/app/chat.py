from datetime import datetime
from flask import Blueprint, render_template, request, jsonify
from flask_login import login_required, current_user
from sqlalchemy import or_, and_
from .models import User, Message
from . import db, socketio
from .signal_protocol import signal_key_manager
from flask_socketio import join_room, leave_room, emit
from cryptography.hazmat.backends import default_backend

chat_bp = Blueprint('chat', __name__)


@chat_bp.route('/')
@login_required
def root():
    return render_template('redirect.html')


@chat_bp.route('/chat')
@login_required
def chat():
    # Only show users with whom the current user has exchanged messages
    partner_ids = db.session.query(Message.sender_id).filter(Message.receiver_id == current_user.id)
    partner_ids = partner_ids.union(
        db.session.query(Message.receiver_id).filter(Message.sender_id == current_user.id)
    )
    partner_ids = [pid for (pid,) in partner_ids.distinct().all() if pid != current_user.id]
    users = User.query.filter(User.id.in_(partner_ids)).order_by(User.username.asc()).all() if partner_ids else []
    return render_template('chat.html', users=users)


@chat_bp.route('/api/messages/<int:other_user_id>')
@login_required
def get_messages(other_user_id: int):
    messages = Message.query.filter(
        or_(
            and_(Message.sender_id == current_user.id, Message.receiver_id == other_user_id),
            and_(Message.sender_id == other_user_id, Message.receiver_id == current_user.id),
        )
    ).order_by(Message.timestamp.asc()).all()
    return jsonify([m.to_dict() for m in messages])


@chat_bp.route('/api/users')
@login_required
def list_users():
    q = request.args.get('q', '').strip()
    base = User.query.filter(User.id != current_user.id)
    if q:
        base = base.filter(User.username.ilike(f'%{q}%'))
    users = base.order_by(User.username.asc()).limit(50).all()
    resp = []
    for u in users:
        resp.append({
            'id': u.id,
            'username': u.username,
            'profile_pic': u.profile_pic,
            'identity_public': u.identity_public,  # Include identity public key for Signal Protocol
            'signed_prekey_public': u.signed_prekey_public,  # Include signed prekey
            'one_time_prekey_public': u.one_time_prekey_public,  # Include one-time prekey
            'online': u.id in online_users,
            'last_seen': (u.last_seen.isoformat() + 'Z') if u.last_seen else None,
        })
    return jsonify(resp)


@chat_bp.route('/api/user/<int:user_id>/key_bundle')
@login_required
def get_user_key_bundle(user_id):
    """Get Signal Protocol key bundle for a specific user"""
    user = User.query.get(user_id)
    if not user:
        return jsonify({'error': 'User not found'}), 404
    
    return jsonify({
        'user_id': user.id,
        'username': user.username,
        'identity_public': user.identity_public,
        'signed_prekey_public': user.signed_prekey_public,
        'one_time_prekey_public': user.one_time_prekey_public
    })


@chat_bp.route('/api/prekeys', methods=['POST'])
@login_required
def upload_prekeys():
    """Accept public prekey bundle from the authenticated client.
    Private keys MUST NOT be sent here.
    """
    data = request.get_json(silent=True) or {}
    identity_public = (data.get('identity_public') or '').strip()
    signed_prekey_public = (data.get('signed_prekey_public') or '').strip()
    one_time_prekey_public = (data.get('one_time_prekey_public') or '').strip()

    # Basic validation: base64 format and reasonable sizes
    try:
        import base64
        if identity_public:
            base64.b64decode(identity_public, validate=True)
        if signed_prekey_public:
            base64.b64decode(signed_prekey_public, validate=True)
        if one_time_prekey_public:
            base64.b64decode(one_time_prekey_public, validate=True)
    except Exception:
        return jsonify({'error': 'invalid prekey bundle'}), 400

    # Save only public parts on server
    current_user.identity_public = identity_public or current_user.identity_public
    current_user.signed_prekey_public = signed_prekey_public or current_user.signed_prekey_public
    current_user.one_time_prekey_public = one_time_prekey_public or current_user.one_time_prekey_public
    try:
        db.session.commit()
    except Exception:
        db.session.rollback()
        return jsonify({'error': 'db_error'}), 500
    return jsonify({'status': 'ok'})


# Presence tracking
online_users = set()
user_rooms = {}

def _room_for_users(uid1: int, uid2: int) -> str:
    return f"room:{min(uid1, uid2)}:{max(uid1, uid2)}"


@socketio.on('connect')
@login_required
def handle_connect():
    online_users.add(current_user.id)
    current_user.last_seen = datetime.utcnow()
    db.session.commit()
    # Join a personal room so we can deliver messages even if not viewing the conversation
    join_room(f"user:{current_user.id}")
    emit('presence_update', {'user_id': current_user.id, 'status': 'online'}, broadcast=True)


@socketio.on('disconnect')
@login_required
def handle_disconnect():
    online_users.discard(current_user.id)
    current_user.last_seen = datetime.utcnow()
    db.session.commit()
    emit('presence_update', {'user_id': current_user.id, 'status': 'offline', 'last_seen': current_user.last_seen.isoformat() + 'Z'}, broadcast=True)


@socketio.on('join_conversation')
@login_required
def join_conversation(data):
    other_id = int(data.get('other_user_id'))
    room = _room_for_users(current_user.id, other_id)
    join_room(room)
    user_rooms[current_user.id] = room


@socketio.on('leave_conversation')
@login_required
def leave_conversation(data):
    other_id = int(data.get('other_user_id'))
    room = _room_for_users(current_user.id, other_id)
    leave_room(room)
    user_rooms.pop(current_user.id, None)


@socketio.on('send_message')
@login_required
def send_message(data):
    receiver_id = int(data.get('receiver_id'))
    encrypted_b64 = (data.get('encrypted_content') or '').strip()
    nonce_b64 = (data.get('nonce') or '').strip()
    algorithm = (data.get('algorithm') or 'AES-GCM').strip()
    # Basic validation
    if not encrypted_b64 or not nonce_b64:
        # Strict E2E: reject plaintext submissions
        return
    if algorithm not in {'AES-GCM'}:
        return
    if receiver_id == current_user.id:
        return
    # Size limits (defense-in-depth)
    if len(encrypted_b64) > 32 * 1024 or len(nonce_b64) > 256:
        return
    # Validate base64 format
    try:
        import base64
        enc_bytes = base64.b64decode(encrypted_b64, validate=True)
        nonce_bytes = base64.b64decode(nonce_b64, validate=True)
        # Nonce length for AES-GCM should be 12 bytes
        if len(nonce_bytes) != 12:
            return
        # Encrypted payload must include auth tag; minimal length check
        if len(enc_bytes) < 16:
            return
    except Exception:
        return
    
    # Validate receiver exists (server does not encrypt/decrypt)
    receiver = User.query.get(receiver_id)
    if not receiver:
        return
    
    # Store encrypted message only (no plaintext)
    msg = Message(
        sender_id=current_user.id, 
        receiver_id=receiver_id,
        encrypted_content=encrypted_b64,
        nonce=nonce_b64,
        algorithm=algorithm
    )
    try:
        db.session.add(msg)
        db.session.commit()
    except Exception:
        db.session.rollback()
        return
    
    # Send encrypted message to clients
    payload = msg.to_dict()
    emit('new_message', payload, to=f"user:{receiver_id}")
    emit('new_message', payload, to=f"user:{current_user.id}")


@socketio.on('typing')
@login_required
def typing(data):
    other_id = int(data.get('other_user_id'))
    is_typing = bool(data.get('is_typing'))
    emit('typing', {'user_id': current_user.id, 'is_typing': is_typing}, to=f"user:{other_id}", include_self=False)
