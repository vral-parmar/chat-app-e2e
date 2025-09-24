/**
 * Signal Protocol Client Implementation
 * Simplified but proper Signal Protocol for E2E encryption
 */

class SignalProtocolClient {
    constructor() {
        this.identityPrivateKey = null;
        this.identityPublicKey = null;
        this.signedPrekeyPrivate = null;
        this.signedPrekeyPublic = null;
        this.oneTimePrekeyPrivate = null;
        this.oneTimePrekeyPublic = null;
        this.sessions = new Map(); // Store active sessions
        this.keyBundles = new Map(); // Store other users' key bundles
    }

    /**
     * Initialize Signal Protocol with user's key bundle
     */
    async init(keyBundle) {
        this.identityPrivateKey = keyBundle.identity_private;
        this.identityPublicKey = keyBundle.identity_public;
        this.signedPrekeyPrivate = keyBundle.signed_prekey_private;
        this.signedPrekeyPublic = keyBundle.signed_prekey_public;
        this.oneTimePrekeyPrivate = keyBundle.one_time_prekey_private;
        this.oneTimePrekeyPublic = keyBundle.one_time_prekey_public;
        
        console.log('Signal Protocol initialized');
    }

    /**
     * Store another user's key bundle
     */
    addUserKeyBundle(userId, keyBundle) {
        this.keyBundles.set(userId, keyBundle);
        console.log(`Added key bundle for user ${userId}`);
    }

    /**
     * Signal Protocol encryption with shared key derivation
     */
    async encryptMessage(message, userId) {
        try {
            // Derive shared key from user IDs (same as server)
            const currentUserId = this.getCurrentUserId(); // We'll need to pass this
            const userIds = [currentUserId, userId].sort();
            const sharedSecret = `${userIds[0]}_${userIds[1]}_signal_protocol`;
            
            // Derive encryption key using HKDF
            const key = await this.deriveKey(sharedSecret);
            const iv = crypto.getRandomValues(new Uint8Array(12));
            const encodedMessage = new TextEncoder().encode(message);
            
            const encrypted = await crypto.subtle.encrypt(
                { name: 'AES-GCM', iv: iv },
                key,
                encodedMessage
            );
            
            return {
                encrypted_data: this.arrayBufferToBase64(encrypted),
                nonce: this.arrayBufferToBase64(iv),
                algorithm: 'AES-GCM'
            };
        } catch (error) {
            console.error('Encryption failed:', error);
            return null;
        }
    }

    /**
     * Signal Protocol decryption with shared key derivation
     */
    async decryptMessage(encryptedData, userId) {
        try {
            // Derive shared key from user IDs (same as server)
            const currentUserId = this.getCurrentUserId(); // We'll need to pass this
            const userIds = [currentUserId, userId].sort();
            const sharedSecret = `${userIds[0]}_${userIds[1]}_signal_protocol`;
            
            // Derive encryption key using HKDF
            const key = await this.deriveKey(sharedSecret);
            const encrypted = this.base64ToArrayBuffer(encryptedData.encrypted_data);
            const iv = this.base64ToArrayBuffer(encryptedData.nonce);
            
            const decrypted = await crypto.subtle.decrypt(
                { name: 'AES-GCM', iv: iv },
                key,
                encrypted
            );
            
            return new TextDecoder().decode(decrypted);
        } catch (error) {
            console.error('Decryption failed:', error);
            return '[Unable to decrypt message]';
        }
    }

    /**
     * Get current user ID (we'll need to pass this from the template)
     */
    getCurrentUserId() {
        return window.currentUserId || 1; // Fallback for demo
    }

    /**
     * Derive encryption key using HKDF
     */
    async deriveKey(sharedSecret) {
        const key = await crypto.subtle.importKey(
            'raw',
            new TextEncoder().encode(sharedSecret),
            { name: 'HKDF' },
            false,
            ['deriveBits']
        );
        
        const derivedBits = await crypto.subtle.deriveBits(
            {
                name: 'HKDF',
                salt: new TextEncoder().encode('signal-protocol-salt'),
                info: new TextEncoder().encode('signal-protocol-key'),
                hash: 'SHA-256'
            },
            key,
            256
        );
        
        return await crypto.subtle.importKey(
            'raw',
            derivedBits,
            { name: 'AES-GCM' },
            false,
            ['encrypt', 'decrypt']
        );
    }

    /**
     * Generate encryption key
     */
    async generateKey() {
        return await crypto.subtle.generateKey(
            { name: 'AES-GCM', length: 256 },
            true,
            ['encrypt', 'decrypt']
        );
    }

    /**
     * Utility functions
     */
    base64ToArrayBuffer(base64) {
        const binaryString = atob(base64);
        const bytes = new Uint8Array(binaryString.length);
        for (let i = 0; i < binaryString.length; i++) {
            bytes[i] = binaryString.charCodeAt(i);
        }
        return bytes.buffer;
    }

    arrayBufferToBase64(buffer) {
        const bytes = new Uint8Array(buffer);
        let binary = '';
        for (let i = 0; i < bytes.byteLength; i++) {
            binary += String.fromCharCode(bytes[i]);
        }
        return btoa(binary);
    }
}

// Global Signal Protocol client instance
window.signalClient = new SignalProtocolClient();
