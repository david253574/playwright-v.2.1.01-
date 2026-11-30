#!/usr/bin/env bash
cd "$(dirname "$0")"
export DISPLAY=:99
export PYTHONUNBUFFERED=1
pkill -f "background_worker.py" || true
sleep 1
nohup ./venv/bin/python3 -u background_worker.py > worker.log 2>&1 < /dev/null &
echo "Background worker started (PID: $!). Logs: tail -f worker.log"
