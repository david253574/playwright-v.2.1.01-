#!/usr/bin/env bash
# Camera Bridge: Streams phone DroidCam feed to /dev/video0 (v4l2loopback)
PHONE_IP="100.107.140.20"
PORT="4747"
STREAM_URL="http://${PHONE_IP}:${PORT}/video"
DEV="/dev/video0"

pkill -f 'ffmpeg.*100.107.140.20.*4747' || true
pkill -f "ffmpeg.*v4l2.*${DEV}" || true

echo "Starting DroidCam Camera Bridge to ${DEV}..."

while true; do
    # Check if DroidCam port on phone is responding
    if nc -z -w 2 "$PHONE_IP" "$PORT" 2>/dev/null || curl -s -m 2 "http://${PHONE_IP}:${PORT}/v1/phone/name" >/dev/null 2>&1; then
        # Switch to Front Camera (camera 1) for face verification
        curl -s -X PUT "http://${PHONE_IP}:${PORT}/v1/camera/active/1" >/dev/null 2>&1
        echo "[$(date '+%Y-%m-%d %H:%M:%S')] Phone DroidCam online (Front camera). Streaming to ${DEV}..."
        ffmpeg -hide_banner -loglevel warning -reconnect 1 -reconnect_at_eof 1 -reconnect_streamed 1 -reconnect_delay_max 2 -i "$STREAM_URL" -vf format=yuv420p -f v4l2 "$DEV"
        echo "[$(date '+%Y-%m-%d %H:%M:%S')] ffmpeg stream exited. Reconnecting in 2s..."
    fi
    sleep 2
done
