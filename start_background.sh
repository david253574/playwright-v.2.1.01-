#!/bin/bash
DIR="$( cd "$( dirname "${BASH_SOURCE[0]}" )" >/dev/null 2>&1 && pwd )"
cd "$DIR"

# Ensure shared virtual display :99 is running with access control disabled (-ac)
if ! pgrep -f "Xvfb :99" > /dev/null; then
    echo "Starting virtual display :99..."
    rm -f /tmp/.X99-lock /tmp/.X11-unix/X99 2>/dev/null || true
    setsid Xvfb :99 -screen 0 1920x1080x24 -ac +extension GLX +render -noreset > /dev/null 2>&1 &
    sleep 1
fi

if [ -e /tmp/.X11-unix/X0 ]; then
    DISPLAY=:0 XAUTHORITY=/run/user/1000/gdm/Xauthority xhost +local: >/dev/null 2>&1 || true
fi

export DISPLAY=:99
echo "Starting Streamlit in the background on display :99..."
setsid -f "$DIR/venv/bin/streamlit" run "$DIR/app.py" >> "$DIR/streamlit.log" 2>&1
echo "Streamlit is now running in the background. Check streamlit.log for output."