from flask import Blueprint, render_template, request, redirect, url_for, flash
from flask_login import login_user, logout_user, login_required, current_user
from .models import User
from . import db
from .signal_protocol import signal_key_manager

auth_bp = Blueprint('auth', __name__)


@auth_bp.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        username = request.form.get('username', '').strip()
        password = request.form.get('password', '')
        if not username or not password:
            flash('Username and password are required', 'danger')
            return redirect(url_for('auth.register'))
        if User.query.filter_by(username=username).first():
            flash('Username already exists', 'warning')
            return redirect(url_for('auth.register'))
        
        # Generate Signal Protocol key bundle
        key_bundle = signal_key_manager.generate_user_bundle()
        
        user = User(username=username)
        user.set_password(password)
        user.identity_private = key_bundle['identity_private']
        user.identity_public = key_bundle['identity_public']
        user.signed_prekey_id = key_bundle['signed_prekey_id']
        user.signed_prekey_private = key_bundle['signed_prekey_private']
        user.signed_prekey_public = key_bundle['signed_prekey_public']
        user.one_time_prekey_id = key_bundle['one_time_prekey_id']
        user.one_time_prekey_private = key_bundle['one_time_prekey_private']
        user.one_time_prekey_public = key_bundle['one_time_prekey_public']
        
        db.session.add(user)
        db.session.commit()
        flash('Registration successful. Please login.', 'success')
        return redirect(url_for('auth.login'))
    return render_template('register.html')


@auth_bp.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        username = request.form.get('username', '').strip()
        password = request.form.get('password', '')
        user = User.query.filter_by(username=username).first()
        if user and user.check_password(password):
            login_user(user)
            return redirect(url_for('chat.chat'))
        flash('Invalid credentials', 'danger')
        return redirect(url_for('auth.login'))
    return render_template('login.html')


@auth_bp.route('/logout')
@login_required
def logout():
    logout_user()
    return redirect(url_for('auth.login'))
