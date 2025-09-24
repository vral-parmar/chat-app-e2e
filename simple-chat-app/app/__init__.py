import os
from datetime import datetime
from flask import Flask
from flask_sqlalchemy import SQLAlchemy
from flask_login import LoginManager
from flask_socketio import SocketIO
from dotenv import load_dotenv

load_dotenv()

# Globals

db = SQLAlchemy()
login_manager = LoginManager()
socketio = SocketIO(async_mode='threading')


def create_app():
    app = Flask(__name__, instance_relative_config=True, static_folder='static', template_folder='templates')
    app.config['SECRET_KEY'] = os.getenv('SECRET_KEY', 'dev-secret')
    app.config['SQLALCHEMY_DATABASE_URI'] = os.getenv('DATABASE_URL', 'sqlite:///chat.db')
    app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False

    db.init_app(app)
    login_manager.init_app(app)
    login_manager.login_view = 'auth.login'

    socketio.init_app(app, cors_allowed_origins='*')

    # Blueprints
    from .auth import auth_bp
    from .chat import chat_bp
    app.register_blueprint(auth_bp)
    app.register_blueprint(chat_bp)

    with app.app_context():
        from . import models  # noqa
        db.create_all()

    return app
