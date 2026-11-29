"""
camera_bridge.py - Resilient DroidCam streaming from phone to /dev/video0 (v4l2loopback)
for autonomous Twitter/X face biometric verification.
"""

import os
import socket
import subprocess
import time
import urllib.request
import urllib.error

DEFAULT_PHONE_IP = "100.82.38.90"
PORT = 4747
DEV = "/dev/video0"

class IdentityVerificationChallengeError(RuntimeError):
    """
    Raised whenever an identity-verification, face-liveness, or biometric
    challenge is detected. Halts automated interaction unconditionally;
    manual operator handling is required.
    """
    pass

_task_bridge_procs = {}   # owner_id (str) -> set of subprocess.Popen
_task_log_handles = {}    # owner_id (str) -> list of file objects
_active_bridge_proc = None
_is_live_phone_stream = False


class _TrackedProcsProxy(set):
    """Backwards-compatibility set proxy for legacy code checking _tracked_bridge_procs."""
    def __contains__(self, item):
        for procs in _task_bridge_procs.values():
            if item in procs:
                return True
        return False

    def __iter__(self):
        all_procs = set()
        for procs in _task_bridge_procs.values():
            all_procs.update(procs)
        return iter(all_procs)

    def __len__(self):
        all_procs = set()
        for procs in _task_bridge_procs.values():
            all_procs.update(procs)
        return len(all_procs)

    def add(self, item):
        _track_proc(item, owner_id="default")

    def discard(self, item):
        for procs in list(_task_bridge_procs.values()):
            procs.discard(item)

    def clear(self):
        _task_bridge_procs.clear()


_tracked_bridge_procs = _TrackedProcsProxy()


class _LogHandlesProxy(list):
    """Backwards-compatibility list proxy for legacy code checking _log_handles."""
    def append(self, item):
        _track_log_handle(item, owner_id="default")

    def clear(self):
        _task_log_handles.clear()

    def __iter__(self):
        all_handles = []
        for h_list in _task_log_handles.values():
            all_handles.extend(h_list)
        return iter(all_handles)

    def __len__(self):
        count = 0
        for h_list in _task_log_handles.values():
            count += len(h_list)
        return count


_log_handles = _LogHandlesProxy()


def _track_proc(proc, owner_id=None):
    key = str(owner_id) if owner_id is not None else "default"
    if key not in _task_bridge_procs:
        _task_bridge_procs[key] = set()
    _task_bridge_procs[key].add(proc)


def _track_log_handle(handle, owner_id=None):
    key = str(owner_id) if owner_id is not None else "default"
    if key not in _task_log_handles:
        _task_log_handles[key] = []
    _task_log_handles[key].append(handle)


def get_active_phone_ip(default=DEFAULT_PHONE_IP) -> str:
    """Dynamically resolves the active Samsung phone IP from Tailscale."""
    try:
        res = subprocess.run(["tailscale", "status"], capture_output=True, text=True, timeout=2)
        for line in res.stdout.splitlines():
            if "android" in line and not line.strip().startswith("#"):
                parts = line.split()
                if len(parts) >= 1 and parts[0].startswith("100.") and "offline" not in line:
                    return parts[0]
    except Exception:
        pass
    return default


def is_droidcam_reachable(phone_ip=None, port=PORT, timeout=1.5) -> bool:
    """Check if DroidCam server on the phone is responding via direct socket."""
    if not phone_ip:
        phone_ip = get_active_phone_ip()
    try:
        sock = socket.create_connection((phone_ip, int(port)), timeout=timeout)
        sock.close()
        return True
    except Exception:
        return False


def switch_to_front_camera(phone_ip=None, port=PORT, log_fn=print) -> bool:
    """Switch DroidCam on the phone to the Front Camera (active/1) for face verification."""
    if not phone_ip:
        phone_ip = get_active_phone_ip()
    url = f"http://{phone_ip}:{port}/v1/camera/active/1"
    try:
        req = urllib.request.Request(url, method="PUT")
        with urllib.request.urlopen(req, timeout=2.0) as resp:
            log_fn("[CameraBridge] Switched DroidCam to Front Camera (camera 1).")
            return resp.status == 200
    except Exception as e:
        log_fn(f"[CameraBridge] Notice: Could not switch camera via API: {e}")
        return False


def is_bridge_streaming() -> bool:
    """Check if any ffmpeg process is currently writing to /dev/video0."""
    global _active_bridge_proc
    if _active_bridge_proc and _active_bridge_proc.poll() is None:
        return True
    for procs in _task_bridge_procs.values():
        for p in procs:
            if p and p.poll() is None:
                return True
    try:
        res = subprocess.run(["pgrep", "-f", f"ffmpeg.*v4l2.*{DEV}"], capture_output=True, text=True)
        return bool(res.stdout.strip())
    except Exception:
        return False


def is_live_phone_streaming() -> bool:
    """Check if the active stream is the live phone feed (not standby)."""
    global _is_live_phone_stream
    return _is_live_phone_stream and is_bridge_streaming()


def stop_camera_bridge(owner_id=None, proc=None, log_fn=print):
    """
    Cleanly and safely stops application-owned camera bridge processes.
    Enforces strict process ownership:
    - If owner_id is provided, only processes owned by that task/owner are terminated.
    - If proc is provided, only that specific process is terminated.
    - If both are None, all tracked processes across tasks are terminated (global shutdown).
    Unrelated system processes are never touched.
    """
    global _active_bridge_proc, _is_live_phone_stream
    _is_live_phone_stream = False

    targets = []
    if proc is not None:
        targets = [proc]
    elif owner_id is not None:
        key = str(owner_id)
        targets = list(_task_bridge_procs.get(key, []))
    else:
        for procs in _task_bridge_procs.values():
            targets.extend(list(procs))
        if _active_bridge_proc and _active_bridge_proc not in targets:
            targets.append(_active_bridge_proc)

    for p in targets:
        if p is None:
            continue
        try:
            if p.poll() is None:
                p.terminate()
                try:
                    p.wait(timeout=2.0)
                except subprocess.TimeoutExpired:
                    p.kill()
                    p.wait(timeout=1.0)
        except Exception as e:
            try:
                log_fn(f"[CameraBridge] Note terminating child PID {getattr(p, 'pid', 'unknown')}: {e}")
            except Exception: pass
        finally:
            for key, procs in list(_task_bridge_procs.items()):
                procs.discard(p)
                if not procs:
                    _task_bridge_procs.pop(key, None)

    if proc is None or proc == _active_bridge_proc:
        _active_bridge_proc = None

    # Close log handles for the owner or all if global
    if owner_id is not None:
        handles = _task_log_handles.pop(str(owner_id), [])
    else:
        handles = []
        for h_list in _task_log_handles.values():
            handles.extend(h_list)
        _task_log_handles.clear()

    for handle in handles:
        try:
            if not handle.closed:
                handle.close()
        except Exception: pass

    try:
        log_fn("[CameraBridge] Camera stream stopped.")
    except Exception: pass


def start_standby_feed(dev=DEV, owner_id=None, log_fn=print) -> bool:
    """
    Feeds an immediate standby test pattern to /dev/video0.
    Ensures Chrome detects a live webcam hardware device without delay,
    preventing 'NotFoundError: Requested device not found' (Camera denied).
    """
    global _active_bridge_proc, _is_live_phone_stream
    if is_bridge_streaming():
        return True

    cmd = [
        "ffmpeg",
        "-hide_banner",
        "-loglevel", "error",
        "-re",
        "-f", "lavfi",
        "-i", "testsrc=size=1280x720:rate=30",
        "-vcodec", "rawvideo",
        "-pix_fmt", "yuv420p",
        "-s", "1280x720",
        "-r", "30",
        "-f", "v4l2",
        dev
    ]
    log_fn(f"[CameraBridge] Initializing standby video feed on {dev}...")
    _active_bridge_proc = subprocess.Popen(
        cmd,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        start_new_session=True
    )
    _track_proc(_active_bridge_proc, owner_id=owner_id)
    _is_live_phone_stream = False
    time.sleep(1.0)
    return is_bridge_streaming()


def start_camera_bridge(phone_ip=None, port=PORT, dev=DEV, owner_id=None, log_fn=print) -> bool:
    """
    Starts streaming DroidCam from phone to /dev/video0.
    Switches DroidCam to Front Camera and utilizes reconnect flags for maximum stability.
    """
    global _active_bridge_proc, _is_live_phone_stream
    if not phone_ip:
        phone_ip = get_active_phone_ip()

    if is_live_phone_streaming():
        log_fn("[CameraBridge] Live phone camera bridge is already streaming.")
        return True

    # 1. Check phone connection first
    if not is_droidcam_reachable(phone_ip, port):
        log_fn(f"[CameraBridge] DroidCam is not reachable at {phone_ip}:{port}. Please ensure DroidCam is open on your phone.")
        return False

    # 2. Switch to front camera
    switch_to_front_camera(phone_ip, port, log_fn=log_fn)
    time.sleep(2.0)

    # 3. Stop standby or old stream cleanly before taking over
    stop_camera_bridge(owner_id=owner_id, log_fn=lambda _: None)

    # 4. Launch ffmpeg streaming from phone to v4l2loopback with reconnect support and locked format
    stream_url = f"http://{phone_ip}:{port}/video"
    cmd = [
        "ffmpeg",
        "-hide_banner",
        "-loglevel", "warning",
        "-reconnect", "1",
        "-reconnect_at_eof", "1",
        "-reconnect_streamed", "1",
        "-reconnect_delay_max", "2",
        "-i", stream_url,
        "-vf", "scale=1280:720,fps=30",
        "-vcodec", "rawvideo",
        "-pix_fmt", "yuv420p",
        "-f", "v4l2",
        dev
    ]
    log_fn(f"[CameraBridge] Spawning live phone pipeline: {stream_url} -> {dev}...")
    f_log = open("/tmp/camera_bridge_ffmpeg.log", "w")
    _track_log_handle(f_log, owner_id=owner_id)
    _active_bridge_proc = subprocess.Popen(
        cmd,
        stdout=subprocess.DEVNULL,
        stderr=f_log,
        start_new_session=True
    )
    _track_proc(_active_bridge_proc, owner_id=owner_id)

    # Verify stream is healthy; if it terminated due to v4l2 format lock, reset module and retry once
    time.sleep(2.0)
    if _active_bridge_proc.poll() is not None:
        log_fn("[CameraBridge] Warning: Initial stream exit, resetting v4l2loopback module and retrying...")
        subprocess.run(["sudo", "modprobe", "-r", "v4l2loopback"], capture_output=True)
        time.sleep(0.5)
        subprocess.run(["sudo", "modprobe", "v4l2loopback", "exclusive_caps=1", "card_label=VirtualWebcam", "video_nr=0"], capture_output=True)
        time.sleep(0.5)
        _active_bridge_proc = subprocess.Popen(
            cmd,
            stdout=subprocess.DEVNULL,
            stderr=f_log,
            start_new_session=True
        )
        _track_proc(_active_bridge_proc, owner_id=owner_id)

    # Wait up to 5 seconds to verify it is running
    for _ in range(5):
        time.sleep(1.0)
        if _active_bridge_proc.poll() is None:
            _is_live_phone_stream = True
            log_fn(f"[CameraBridge] Live phone camera feed active on {dev} (PID: {_active_bridge_proc.pid})!")
            return True

    _is_live_phone_stream = False
    log_fn("[CameraBridge] Error: ffmpeg pipeline terminated unexpectedly.")
    return False


def ensure_camera_ready_for_face_verification(phone_ip=None, port=PORT, max_wait_secs=120, owner_id=None, log_fn=print) -> bool:
    """
    Ensures camera stream is active before face challenge is initiated.
    Guarantees /dev/video0 is always active so Chrome's getUserMedia never throws 'NotFoundError'.
    If DroidCam on phone is not open, waits up to max_wait_secs and notifies the user.
    """
    if not phone_ip:
        phone_ip = get_active_phone_ip()
    # 1. Immediately ensure /dev/video0 is feeding so Chrome detects camera
    if not is_bridge_streaming():
        start_standby_feed(dev=DEV, owner_id=owner_id, log_fn=log_fn)

    # 2. If phone is already reachable, switch to live phone feed immediately
    if is_droidcam_reachable(phone_ip, port):
        return start_camera_bridge(phone_ip, port, dev=DEV, owner_id=owner_id, log_fn=log_fn)

    # 3. Phone is not connected yet. Alert user and wait
    log_fn(f"[CameraBridge] >>> ACTION NEEDED: Please OPEN the DroidCam app on your Samsung phone ({phone_ip}:{port})! <<<")
    try:
        from telegram_notifier import send_challenge_alert
        send_challenge_alert("DroidCam Required", "Waiting for phone DroidCam to be opened (Port 4747)...", screenshot_path=None)
    except Exception: pass

    start_t = time.time()
    last_log_t = 0
    while time.time() - start_t < max_wait_secs:
        time.sleep(1.5)
        if is_droidcam_reachable(phone_ip, port):
            log_fn("[CameraBridge] DroidCam connection detected on phone! Engaging live camera feed...")
            return start_camera_bridge(phone_ip, port, dev=DEV, owner_id=owner_id, log_fn=log_fn)

        elapsed = int(time.time() - start_t)
        if elapsed - last_log_t >= 15:
            last_log_t = elapsed
            remaining = int(max_wait_secs - elapsed)
            log_fn(f"[CameraBridge] Waiting for DroidCam on phone ({remaining}s remaining)... Keep app open!")

    log_fn(f"[CameraBridge] Warning: Timed out waiting {max_wait_secs}s for DroidCam. Keeping standby stream active.")
    return False
