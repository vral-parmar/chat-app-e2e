from datetime import datetime
from flask import Blueprint, render_template, request, jsonify
from flask_login import login_required, current_user
from sqlalchemy import or_, and_
from .models import User, Message
from . import db, socketio
from flask_socketio import join_room, leave_room, emit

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
            'online': u.id in online_users,
            'last_seen': (u.last_seen.isoformat() + 'Z') if u.last_seen else None,
        })
    return jsonify(resp)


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
    message_text = (data.get('message') or '').strip()
    if not message_text:
        return
    msg = Message(sender_id=current_user.id, receiver_id=receiver_id, message=message_text)
    db.session.add(msg)
    db.session.commit()
    payload = msg.to_dict()
    # Emit to per-user rooms only to avoid duplicates when both are in a shared room
    emit('new_message', payload, to=f"user:{receiver_id}")
    emit('new_message', payload, to=f"user:{current_user.id}")


@socketio.on('typing')
@login_required
def typing(data):
    other_id = int(data.get('other_user_id'))
    is_typing = bool(data.get('is_typing'))
    emit('typing', {'user_id': current_user.id, 'is_typing': is_typing}, to=f"user:{other_id}", include_self=False)
