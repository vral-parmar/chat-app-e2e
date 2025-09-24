#!/usr/bin/env bash
set -euo pipefail
cd /home/kali/Desktop/APP
python3 -m venv .venv || true
source .venv/bin/activate
pip install -r requirements.txt
export SECRET_KEY=dev-secret
DATABASE_URL=sqlite:///chat.db
FLASK_APP=wsgi.py
FLASK_DEBUG=1
python wsgi.py
