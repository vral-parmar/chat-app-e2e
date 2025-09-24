# Flask Chat App

A simple real-time one-to-one chat using Flask, SQLite, Tailwind, and Flask-SocketIO.

## Features
- User registration/login/logout (Flask-Login)
- One-to-one private messaging saved to SQLite
- Real-time delivery with Socket.IO
- Typing indicator
- Presence (online/last seen)
- User search & start chat

## Tech
- Backend: Flask, Flask-SocketIO (threading mode)
- DB: SQLite via SQLAlchemy
- Auth: Flask-Login
- UI: Tailwind from CDN

## Dev Setup
```bash
./run.sh
# or manual
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python wsgi.py
```

App defaults:
- URL: `http://127.0.0.1:5000`
- Env: `SECRET_KEY`, `DATABASE_URL` in `.env`

## Usage
1. Register two users in different browsers or private windows.
2. Click a user in the list to open a conversation.
3. Send messages; observe real-time updates and typing indicators.
4. Presence updates show online/last seen.

## Notes
- Running in development with Werkzeug; do not use in production.
- If you need async workers, switch to an async server (e.g., `gunicorn` + `gevent`) and set `async_mode` accordingly.
