#!/usr/bin/env python3
"""
Migration script to add E2E encryption support to existing database
Run this script to update existing users with encryption keys
"""

import sys
import os
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from app import create_app, db
from app.models import User
from app.e2e_encryption import key_manager

def migrate_users_to_e2e():
    """Add E2E keys to existing users who don't have them"""
    app = create_app()
    
    with app.app_context():
        # Get all users without E2E keys
        users_without_keys = User.query.filter(
            (User.private_key.is_(None)) | (User.public_key.is_(None))
        ).all()
        
        print(f"Found {len(users_without_keys)} users without E2E keys")
        
        for user in users_without_keys:
            print(f"Generating E2E keys for user: {user.username}")
            
            # Generate E2E keys
            e2e_keys = key_manager.generate_user_keys()
            
            # Update user with keys
            user.private_key = e2e_keys['private_key']
            user.public_key = e2e_keys['public_key']
            
            print(f"  - Private key: {e2e_keys['private_key'][:20]}...")
            print(f"  - Public key: {e2e_keys['public_key'][:20]}...")
        
        # Commit all changes
        db.session.commit()
        print(f"Successfully migrated {len(users_without_keys)} users to E2E encryption")

if __name__ == '__main__':
    migrate_users_to_e2e()
