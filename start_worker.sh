#!/bin/bash
DIR="$( cd "$( dirname "${BASH_SOURCE[0]}" )" >/dev/null 2>&1 && pwd )"
cd "$DIR"

# Ensure old worker instances are terminated cleanly
pkill -f background_worker.py 2>/dev/null || true
sleep 1

# Ensure shared virtual display :99 is running with access control disabled (-ac)
if ! pgrep -f "Xvfb :99" > /dev/null; then
    echo "Starting virtual display :99..."
    rm -f /tmp/.X99-lock /tmp/.X11-unix/X99 2>/dev/null || true
    setsid Xvfb :99 -screen 0 1920x1080x24 -ac +extension GLX +render -noreset > /dev/null 2>&1 &
    sleep 1
fi

export DISPLAY=:99
echo "Starting background worker on display :99..."
setsid -f "$DIR/venv/bin/python" -u "$DIR/background_worker.py" </dev/null >> "$DIR/worker.log" 2>&1
echo "Worker is now running in the background. Check worker.log for output."
