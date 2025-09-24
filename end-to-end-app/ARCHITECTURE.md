# Flask Chat App - End-to-End Encryption Architecture

## Overview
This document outlines the architecture for implementing end-to-end encryption using libsignal protocol in the Flask chat application.

## Architecture Components

### 1. Core Components
```
┌─────────────────┐    ┌─────────────────┐    ┌─────────────────┐
│   Client A      │    │   Flask Server  │    │   Client B      │
│                 │    │                 │    │                 │
│ ┌─────────────┐ │    │ ┌─────────────┐ │    │ ┌─────────────┐ │
│ │ E2E Client  │ │    │ │ Key Manager │ │    │ │ E2E Client  │ │
│ │ - Encrypt   │ │    │ │ - Identity  │ │    │ │ - Decrypt   │ │
│ │ - Decrypt   │ │    │ │ - PreKeys   │ │    │ │ - Encrypt   │ │
│ │ - Key Sync  │ │    │ │ - Sessions  │ │    │ │ - Key Sync  │ │
│ └─────────────┘ │    │ └─────────────┘ │    │ └─────────────┘ │
│                 │    │                 │    │                 │
│ ┌─────────────┐ │    │ ┌─────────────┐ │    │ ┌─────────────┐ │
│ │ UI Layer    │ │    │ │ Message     │ │    │ │ UI Layer    │ │
│ │ - Chat UI   │ │    │ │ Storage     │ │    │ │ - Chat UI   │ │
│ │ - Key Mgmt  │ │    │ │ - Encrypted │ │    │ │ - Key Mgmt  │ │
│ └─────────────┘ │    │ └─────────────┘ │    │ └─────────────┘ │
└─────────────────┘    └─────────────────┘    └─────────────────┘
```

### 2. Data Flow
1. **Key Exchange**: Users generate identity keys and prekeys on registration
2. **Session Establishment**: Signal protocol establishes encrypted sessions
3. **Message Encryption**: Messages encrypted client-side before transmission
4. **Secure Storage**: Only encrypted data stored in database
5. **Message Decryption**: Messages decrypted client-side after receipt

### 3. Database Schema Updates
```sql
-- New tables for E2E encryption
CREATE TABLE user_identity_keys (
    id INTEGER PRIMARY KEY,
    user_id INTEGER REFERENCES user(id),
    identity_key_public BLOB NOT NULL,
    identity_key_private BLOB NOT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE user_prekeys (
    id INTEGER PRIMARY KEY,
    user_id INTEGER REFERENCES user(id),
    prekey_id INTEGER NOT NULL,
    prekey_public BLOB NOT NULL,
    prekey_private BLOB NOT NULL,
    used BOOLEAN DEFAULT FALSE,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE user_sessions (
    id INTEGER PRIMARY KEY,
    user_id INTEGER REFERENCES user(id),
    contact_user_id INTEGER REFERENCES user(id),
    session_data BLOB NOT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Update messages table
ALTER TABLE message ADD COLUMN encrypted_content BLOB;
ALTER TABLE message ADD COLUMN message_type VARCHAR(20) DEFAULT 'text';
ALTER TABLE message ADD COLUMN ephemeral_key BLOB;
```

### 4. Security Features
- **Perfect Forward Secrecy**: New keys for each session
- **Deniable Authentication**: No long-term signing keys
- **Replay Protection**: Message ordering and timestamps
- **Key Ratcheting**: Automatic key updates
- **Prekey Rotation**: Regular prekey updates

### 5. Implementation Phases
1. **Phase 1**: Core libsignal integration and key management
2. **Phase 2**: Message encryption/decryption service
3. **Phase 3**: Database schema updates
4. **Phase 4**: Client-side encryption integration
5. **Phase 5**: Socket.IO E2E message handling
6. **Phase 6**: UI updates for key management

## Security Considerations
- Private keys never leave client devices
- Server only stores public keys and encrypted data
- Session keys are ephemeral and not stored
- Regular key rotation and cleanup
- Secure key generation using cryptographically secure random

## Migration Note: Temporary Crypto vs. Target Signal Protocol

Current status (temporary):
- Client encrypts messages before sending; server stores/relays ciphertext only.
- A stopgap shared-key derivation was used; this is NOT Signal Protocol and is not acceptable for production.

Target (to implement next):
- Full libsignal Double Ratchet with X3DH and prekey bundles using `libsignal-protocol-javascript` (or `libsignal-client` via WASM).
- Keys generated and stored only on clients (IndexedDB); server acts as: prekey bundle registry, message relay, presence.
- No deterministic or server-derived shared keys; all session keys come from Signal’s X3DH + Double Ratchet.

Server endpoints to support:
- POST /api/prekeys (upload one-time prekeys)
- GET /api/users/:id/prekey_bundle (identity key + signed prekey + one-time prekey)
- POST /api/messages (relay only; body is ciphertext, header has sender/receiver IDs)

Client responsibilities:
- On registration/login: ensure identity keypair exists locally; publish public identity/signed prekey and a set of one-time prekeys.
- On opening a conversation: fetch recipient bundle, run X3DH, create session, then Double Ratchet for each message.
- Encrypt before emit; decrypt on receive; rotate message keys per ratchet.

Threat model guarantees after migration:
- Server cannot decrypt content; even with DB and traffic, cannot reconstruct session keys.
- Forward secrecy and post-compromise security per Signal spec.
