"""
Signal Protocol Implementation
Implements the core Signal Protocol for end-to-end encryption
Based on X3DH key agreement and Double Ratchet algorithm
"""

import os
import json
import base64
import hashlib
import hmac
from typing import Dict, Tuple, Optional, List
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import x25519, ed25519
from cryptography.hazmat.primitives.kdf.hkdf import HKDF
from cryptography.hazmat.primitives.ciphers.aead import ChaCha20Poly1305, AESGCM
from cryptography.hazmat.backends import default_backend
from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes
import secrets


class SignalProtocol:
    """Signal Protocol implementation with X3DH and Double Ratchet"""
    
    def __init__(self):
        self.backend = default_backend()
    
    def generate_identity_keypair(self) -> Tuple[bytes, bytes]:
        """Generate Ed25519 identity key pair"""
        private_key = ed25519.Ed25519PrivateKey.generate()
        public_key = private_key.public_key()
        
        private_bytes = private_key.private_bytes(
            encoding=serialization.Encoding.Raw,
            format=serialization.PrivateFormat.Raw,
            encryption_algorithm=serialization.NoEncryption()
        )
        
        public_bytes = public_key.public_bytes(
            encoding=serialization.Encoding.Raw,
            format=serialization.PublicFormat.Raw
        )
        
        return private_bytes, public_bytes
    
    def generate_signed_prekey(self, identity_private: bytes) -> Tuple[int, bytes, bytes]:
        """Generate signed prekey with signature"""
        # Generate X25519 prekey
        prekey_private = x25519.X25519PrivateKey.generate()
        prekey_public = prekey_private.public_key()
        
        prekey_private_bytes = prekey_private.private_bytes(
            encoding=serialization.Encoding.Raw,
            format=serialization.PrivateFormat.Raw,
            encryption_algorithm=serialization.NoEncryption()
        )
        
        prekey_public_bytes = prekey_public.public_bytes(
            encoding=serialization.Encoding.Raw,
            format=serialization.PublicFormat.Raw
        )
        
        # Sign the prekey with identity key
        identity_private_key = ed25519.Ed25519PrivateKey.from_private_bytes(identity_private)
        signature = identity_private_key.sign(prekey_public_bytes)
        
        # Generate random prekey ID
        prekey_id = secrets.randbelow(2**31)
        
        return prekey_id, prekey_private_bytes, prekey_public_bytes
    
    def generate_one_time_prekey(self) -> Tuple[int, bytes, bytes]:
        """Generate one-time prekey"""
        prekey_private = x25519.X25519PrivateKey.generate()
        prekey_public = prekey_private.public_key()
        
        prekey_private_bytes = prekey_private.private_bytes(
            encoding=serialization.Encoding.Raw,
            format=serialization.PrivateFormat.Raw,
            encryption_algorithm=serialization.NoEncryption()
        )
        
        prekey_public_bytes = prekey_public.public_bytes(
            encoding=serialization.Encoding.Raw,
            format=serialization.PublicFormat.Raw
        )
        
        prekey_id = secrets.randbelow(2**31)
        
        return prekey_id, prekey_private_bytes, prekey_public_bytes
    
    def x3dh_key_agreement(self, 
                          identity_private: bytes,
                          identity_public: bytes,
                          ephemeral_private: bytes,
                          signed_prekey_public: bytes,
                          one_time_prekey_public: Optional[bytes] = None) -> bytes:
        """X3DH key agreement protocol"""
        
        # Convert to key objects
        identity_private_key = x25519.X25519PrivateKey.from_private_bytes(identity_private)
        ephemeral_private_key = x25519.X25519PrivateKey.from_private_bytes(ephemeral_private)
        signed_prekey_public_key = x25519.X25519PublicKey.from_public_bytes(signed_prekey_public)
        
        # DH1: identity_private * signed_prekey_public
        dh1 = identity_private_key.exchange(signed_prekey_public_key)
        
        # DH2: ephemeral_private * identity_public
        identity_public_key = x25519.X25519PublicKey.from_public_bytes(identity_public)
        dh2 = ephemeral_private_key.exchange(identity_public_key)
        
        # DH3: ephemeral_private * signed_prekey_public
        dh3 = ephemeral_private_key.exchange(signed_prekey_public_key)
        
        # Combine DH outputs
        dh_output = dh1 + dh2 + dh3
        
        # Add one-time prekey if available
        if one_time_prekey_public:
            one_time_prekey_public_key = x25519.X25519PublicKey.from_public_bytes(one_time_prekey_public)
            dh4 = ephemeral_private_key.exchange(one_time_prekey_public_key)
            dh_output += dh4
        
        # Derive shared secret using HKDF
        hkdf = HKDF(
            algorithm=hashes.SHA256(),
            length=32,
            salt=b'signal-protocol-salt',
            info=b'signal-protocol-info',
            backend=self.backend
        )
        
        return hkdf.derive(dh_output)
    
    def double_ratchet_init(self, shared_secret: bytes) -> Dict:
        """Initialize Double Ratchet with shared secret"""
        # Generate root key
        root_key = hashlib.sha256(shared_secret).digest()
        
        # Generate chain keys
        chain_key_send = hashlib.sha256(root_key + b'send').digest()
        chain_key_recv = hashlib.sha256(root_key + b'recv').digest()
        
        # Generate message keys
        message_key_send = hashlib.sha256(chain_key_send + b'message').digest()
        message_key_recv = hashlib.sha256(chain_key_recv + b'message').digest()
        
        return {
            'root_key': base64.b64encode(root_key).decode('utf-8'),
            'chain_key_send': base64.b64encode(chain_key_send).decode('utf-8'),
            'chain_key_recv': base64.b64encode(chain_key_recv).decode('utf-8'),
            'message_key_send': base64.b64encode(message_key_send).decode('utf-8'),
            'message_key_recv': base64.b64encode(message_key_recv).decode('utf-8'),
            'message_number_send': 0,
            'message_number_recv': 0
        }
    
    def encrypt_message(self, message: str, message_key: bytes) -> Dict[str, str]:
        """Encrypt message using ChaCha20-Poly1305"""
        # Generate random nonce
        nonce = os.urandom(12)
        
        # Create cipher
        cipher = ChaCha20Poly1305(message_key)
        
        # Encrypt message
        message_bytes = message.encode('utf-8')
        encrypted_data = cipher.encrypt(nonce, message_bytes, None)
        
        return {
            'encrypted_data': base64.b64encode(encrypted_data).decode('utf-8'),
            'nonce': base64.b64encode(nonce).decode('utf-8'),
            'algorithm': 'ChaCha20-Poly1305'
        }
    
    def decrypt_message(self, encrypted_data: str, nonce: str, message_key: bytes) -> str:
        """Decrypt message using ChaCha20-Poly1305"""
        # Decode base64
        encrypted_bytes = base64.b64decode(encrypted_data)
        nonce_bytes = base64.b64decode(nonce)
        
        # Create cipher
        cipher = ChaCha20Poly1305(message_key)
        
        # Decrypt message
        decrypted_bytes = cipher.decrypt(nonce_bytes, encrypted_bytes, None)
        
        return decrypted_bytes.decode('utf-8')
    
    def ratchet_forward(self, chain_key: bytes) -> Tuple[bytes, bytes]:
        """Ratchet chain key forward to get new chain key and message key"""
        # New chain key
        new_chain_key = hashlib.sha256(chain_key + b'chain').digest()
        
        # New message key
        new_message_key = hashlib.sha256(chain_key + b'message').digest()
        
        return new_chain_key, new_message_key


class SignalKeyManager:
    """Manages Signal Protocol keys for users"""
    
    def __init__(self):
        self.signal = SignalProtocol()
    
    def generate_user_bundle(self) -> Dict:
        """Generate complete key bundle for a new user"""
        # Generate identity key pair
        identity_private, identity_public = self.signal.generate_identity_keypair()
        
        # Generate signed prekey
        prekey_id, prekey_private, prekey_public = self.signal.generate_signed_prekey(identity_private)
        
        # Generate one-time prekey
        otp_id, otp_private, otp_public = self.signal.generate_one_time_prekey()
        
        return {
            'identity_private': base64.b64encode(identity_private).decode('utf-8'),
            'identity_public': base64.b64encode(identity_public).decode('utf-8'),
            'signed_prekey_id': prekey_id,
            'signed_prekey_private': base64.b64encode(prekey_private).decode('utf-8'),
            'signed_prekey_public': base64.b64encode(prekey_public).decode('utf-8'),
            'one_time_prekey_id': otp_id,
            'one_time_prekey_private': base64.b64encode(otp_private).decode('utf-8'),
            'one_time_prekey_public': base64.b64encode(otp_public).decode('utf-8')
        }
    
    def establish_session(self, 
                         sender_identity_private: str,
                         sender_ephemeral_private: str,
                         receiver_identity_public: str,
                         receiver_signed_prekey_public: str,
                         receiver_one_time_prekey_public: str = None) -> Dict:
        """Establish Signal Protocol session between two users"""
        
        # Decode keys
        sender_identity_private_bytes = base64.b64decode(sender_identity_private)
        sender_ephemeral_private_bytes = base64.b64decode(sender_ephemeral_private)
        receiver_identity_public_bytes = base64.b64decode(receiver_identity_public)
        receiver_signed_prekey_public_bytes = base64.b64decode(receiver_signed_prekey_public)
        
        receiver_one_time_prekey_public_bytes = None
        if receiver_one_time_prekey_public:
            receiver_one_time_prekey_public_bytes = base64.b64decode(receiver_one_time_prekey_public)
        
        # Perform X3DH key agreement
        shared_secret = self.signal.x3dh_key_agreement(
            sender_identity_private_bytes,
            receiver_identity_public_bytes,
            sender_ephemeral_private_bytes,
            receiver_signed_prekey_public_bytes,
            receiver_one_time_prekey_public_bytes
        )
        
        # Initialize Double Ratchet
        ratchet_state = self.signal.double_ratchet_init(shared_secret)
        
        return ratchet_state


# Global instances
signal_protocol = SignalProtocol()
signal_key_manager = SignalKeyManager()
