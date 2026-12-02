#!/usr/bin/env sh
# TollVision backend helper (Linux/macOS/Git Bash)
#   ./run.sh         -> create venv if missing, install deps, start API on :8000 with reload
#   ./run.sh test    -> run the pytest suite
#   ./run.sh reset   -> delete the SQLite DB (re-seeded on next start)
set -e
cd "$(dirname "$0")"
if [ ! -d .venv ]; then
  python3 -m venv .venv 2>/dev/null || python -m venv .venv
  NEW=1
fi
if [ -d .venv/Scripts ]; then PY=.venv/Scripts/python; else PY=.venv/bin/python; fi
if [ -n "$NEW" ]; then
  $PY -m pip install --upgrade pip
  $PY -m pip install -r requirements.txt
fi
case "${1:-start}" in
  test)  $PY -m pytest -q ;;
  reset) rm -f tollvision.db tollvision.db-wal tollvision.db-shm && echo "Database removed" ;;
  *)     $PY -m uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload ;;
esac
