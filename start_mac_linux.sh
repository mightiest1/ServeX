#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
if [ ! -x .venv/bin/python ]; then
  python3 -m venv .venv
fi
source .venv/bin/activate
python -m pip install --upgrade pip
pip install -r requirements.txt
if [ ! -f .env ]; then cp .env.example .env; fi
printf '\nServeX is starting at http://127.0.0.1:8000\nDashboard: http://127.0.0.1:8000/dashboard\nDemo key: dev-servex-key-change-me\nStop with Ctrl+C.\n\n'
uvicorn app.main:app --host 127.0.0.1 --port 8000
