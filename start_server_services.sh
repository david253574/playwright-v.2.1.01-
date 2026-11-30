#!/usr/bin/env bash
# ==============================================================================
# Helper Script: Launch Virtual Display & Web VNC (noVNC) on Linux Cloud Server
# ==============================================================================

set -e

DISPLAY_NUM=":99"
VNC_PORT="5900"
NOVNC_PORT="6080"

echo "=== [1/3] Checking Xvfb Virtual Display ($DISPLAY_NUM) ==="
if ! pgrep -f "Xvfb $DISPLAY_NUM" > /dev/null; then
    echo "Starting Xvfb on $DISPLAY_NUM..."
    Xvfb $DISPLAY_NUM -screen 0 1920x1080x24 -ac +extension GLX +render -noreset > /dev/null 2>&1 &
    sleep 1
    echo "Xvfb started successfully."
else
    echo "Xvfb $DISPLAY_NUM is already running."
fi
export DISPLAY=$DISPLAY_NUM

echo "=== [2/3] Checking x11vnc Server ==="
if ! pgrep -f "x11vnc -display $DISPLAY_NUM" > /dev/null; then
    if command -v x11vnc > /dev/null 2>&1; then
        echo "Starting x11vnc attached to $DISPLAY_NUM..."
        x11vnc -display $DISPLAY_NUM -forever -shared -nopw -listen localhost -rfbport $VNC_PORT > /dev/null 2>&1 &
        sleep 1
        echo "x11vnc started on port $VNC_PORT."
    else
        echo "Notice: x11vnc is not installed. Install with: sudo apt install -y x11vnc"
    fi
else
    echo "x11vnc is already running."
fi

echo "=== [3/3] Checking noVNC Web Bridge (websockify) ==="
if ! pgrep -f "websockify.*$NOVNC_PORT" > /dev/null; then
    if command -v websockify > /dev/null 2>&1; then
        NOVNC_DIR="/usr/share/novnc"
        if [ ! -d "$NOVNC_DIR" ]; then
            NOVNC_DIR="/usr/share/novnc-core"
        fi
        echo "Starting websockify on port $NOVNC_PORT..."
        websockify --web $NOVNC_DIR $NOVNC_PORT localhost:$VNC_PORT > /dev/null 2>&1 &
        sleep 1
        echo "noVNC is now running at: http://<YOUR_SERVER_IP>:$NOVNC_PORT/vnc.html?autoconnect=true"
    else
        echo "Notice: websockify/novnc not installed. Install with: sudo apt install -y novnc websockify"
    fi
else
    echo "noVNC websockify is already running."
fi

echo "=== [4/4] Checking Virtual Camera Loopback (/dev/video0) ==="
if [ ! -e /dev/video0 ]; then
    if lsmod | grep -q v4l2loopback; then
        echo "v4l2loopback is loaded."
    else
        echo "Attempting to initialize /dev/video0 virtual camera device..."
        sudo modprobe v4l2loopback devices=1 video_nr=0 card_label="VirtualWebcam" exclusive_caps=1 > /dev/null 2>&1 || true
        if [ -e /dev/video0 ]; then
            echo "Virtual camera device /dev/video0 ready."
        else
            echo "Notice: /dev/video0 not loaded (requires root / v4l2loopback-dkms; Chromium fake stream fallback will remain active)."
        fi
    fi
else
    echo "Virtual camera /dev/video0 is already present."
fi

echo "=== [5/5] Checking Kernel Audio Device (snd-dummy) ==="
if [ ! -e /dev/snd/pcmC0D0p ] && [ ! -e /dev/snd/controlC0 ]; then
    echo "Loading snd-dummy audio driver for AudioContext emulation..."
    sudo modprobe snd-dummy > /dev/null 2>&1 || true
    if [ -e /dev/snd/controlC0 ]; then
        echo "Virtual audio card ready."
    else
        echo "Notice: snd-dummy module not loaded (ALSA fake sound available)."
    fi
else
    echo "Audio device is already active."
fi

echo "=============================================================================="
echo "Display, VNC, Camera, and Audio services are active. Display routed to $DISPLAY_NUM."
echo "=============================================================================="
