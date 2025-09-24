from datetime import datetime
from flask_login import UserMixin
from werkzeug.security import generate_password_hash, check_password_hash
from . import db, login_manager


class User(db.Model, UserMixin):
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(80), unique=True, nullable=False)
    password_hash = db.Column(db.String(255), nullable=False)
    profile_pic = db.Column(db.String(255), nullable=True)
    last_seen = db.Column(db.DateTime, default=datetime.utcnow)
    
    # Signal Protocol keys
    identity_private = db.Column(db.Text, nullable=True)  # Ed25519 identity private key
    identity_public = db.Column(db.Text, nullable=True)   # Ed25519 identity public key
    signed_prekey_id = db.Column(db.Integer, nullable=True)
    signed_prekey_private = db.Column(db.Text, nullable=True)  # X25519 signed prekey private
    signed_prekey_public = db.Column(db.Text, nullable=True)  # X25519 signed prekey public
    one_time_prekey_id = db.Column(db.Integer, nullable=True)
    one_time_prekey_private = db.Column(db.Text, nullable=True)  # X25519 one-time prekey private
    one_time_prekey_public = db.Column(db.Text, nullable=True)  # X25519 one-time prekey public

    messages_sent = db.relationship('Message', foreign_keys='Message.sender_id', backref='sender', lazy=True)
    messages_received = db.relationship('Message', foreign_keys='Message.receiver_id', backref='receiver', lazy=True)

    def set_password(self, password: str) -> None:
        self.password_hash = generate_password_hash(password)

    def check_password(self, password: str) -> bool:
        return check_password_hash(self.password_hash, password)

    def __repr__(self) -> str:
        return f"<User {self.username}>"


class Message(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    sender_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    receiver_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    
    # Plaintext column retained for backward compatibility (not used)
    message = db.Column(db.Text, nullable=True)
    
    # E2E Encrypted content
    encrypted_content = db.Column(db.Text, nullable=True)  # Base64 encoded encrypted data
    nonce = db.Column(db.Text, nullable=True)              # Base64 encoded nonce
    algorithm = db.Column(db.String(50), default='ChaCha20-Poly1305')
    
    # Message metadata
    message_type = db.Column(db.String(20), default='text')
    timestamp = db.Column(db.DateTime, default=datetime.utcnow, index=True)

    def to_dict(self):
        return {
            'id': self.id,
            'sender_id': self.sender_id,
            'receiver_id': self.receiver_id,
            # Do not expose plaintext
            'encrypted_content': self.encrypted_content,
            'nonce': self.nonce,
            'algorithm': self.algorithm,
            'message_type': self.message_type,
            'timestamp': self.timestamp.isoformat() + 'Z',
        }


@login_manager.user_loader
def load_user(user_id):
    return User.query.get(int(user_id))
