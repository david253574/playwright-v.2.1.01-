"""
worker_daemon.py
----------------
Cross-platform helper for detecting, starting, and stopping background_worker.py
without PowerShell self-matching or asynchronous Popen race conditions.
"""

import os
import subprocess
import sys
import time
from typing import List, Optional, Tuple


DEFAULT_BASE_DIR = os.path.dirname(os.path.abspath(__file__))


def get_worker_pids() -> List[str]:
    """Returns PIDs of running background_worker.py Python processes."""
    my_pid = str(os.getpid())
    try:
        if os.name == "nt":
            # Filter strictly to Python executables so powershell.exe never matches its own -Command text.
            ps_cmd = (
                "Get-CimInstance Win32_Process | "
                "Where-Object { ($_.Name -like 'python*' -or $_.Name -eq 'py.exe') "
                "-and $_.CommandLine -like '*background_worker.py*' -and $_.ProcessId -ne $PID } | "
                "Select-Object -ExpandProperty ProcessId"
            )
            res = subprocess.run(
                ["powershell", "-NoProfile", "-Command", ps_cmd],
                capture_output=True,
                text=True,
                timeout=8,
            )
        else:
            res = subprocess.run(
                ["pgrep", "-f", r"python.*background_worker\.py"],
                capture_output=True,
                text=True,
                timeout=5,
            )
        return [p.strip() for p in res.stdout.strip().split() if p.strip() and p.strip() != my_pid]
    except Exception:
        return []


def is_worker_running() -> bool:
    """Returns True when at least one background_worker.py process is alive."""
    return bool(get_worker_pids())


def _clear_worker_state(base_dir: str) -> None:
    state_path = os.path.join(base_dir, "worker_state.json")
    if os.path.exists(state_path):
        try:
            os.remove(state_path)
        except Exception:
            pass


def stop_worker_daemon(base_dir: Optional[str] = None) -> Tuple[bool, str]:
    """Stops all running background_worker.py processes and verifies exit."""
    root = base_dir or DEFAULT_BASE_DIR
    try:
        if os.name == "nt":
            stop_script = os.path.join(root, "stop_worker.bat")
            if os.path.isfile(stop_script):
                subprocess.run(
                    ["cmd.exe", "/c", stop_script],
                    cwd=root,
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                    timeout=15,
                )
            for pid in get_worker_pids():
                subprocess.run(
                    ["taskkill", "/F", "/PID", pid],
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                    timeout=5,
                )
        else:
            stop_script = os.path.join(root, "stop_worker.sh")
            if os.path.isfile(stop_script):
                subprocess.run(
                    ["bash", stop_script],
                    cwd=root,
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                    timeout=15,
                )
            else:
                subprocess.run(
                    ["pkill", "-f", r"python.*background_worker\.py"],
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                    timeout=5,
                )

        deadline = time.time() + 3.0
        while time.time() < deadline:
            remaining = get_worker_pids()
            if not remaining:
                _clear_worker_state(root)
                return True, "Background worker daemon stopped."
            time.sleep(0.25)

        remaining = get_worker_pids()
        if not remaining:
            _clear_worker_state(root)
            return True, "Background worker daemon stopped."
        return False, f"Worker process(es) still running: {', '.join(remaining)}"
    except Exception as e:
        return False, f"Failed to stop worker daemon: {e}"


def start_worker_daemon(base_dir: Optional[str] = None) -> Tuple[bool, str]:
    """Starts background_worker.py detached and verifies it stays alive."""
    root = base_dir or DEFAULT_BASE_DIR

    # Ensure no duplicate worker holds log files or browser sessions.
    if get_worker_pids():
        stop_worker_daemon(root)

    try:
        if os.name == "nt":
            py_exe = os.path.join(root, "venv", "Scripts", "python.exe")
            if not os.path.isfile(py_exe):
                py_exe = sys.executable or "python"
            worker_py = os.path.join(root, "background_worker.py")
            if not os.path.isfile(worker_py):
                return False, f"background_worker.py not found in {root}"

            log_path = os.path.join(root, "worker.log")
            err_path = os.path.join(root, "worker.err.log")
            env = os.environ.copy()
            env["PYTHONUNBUFFERED"] = "1"
            env["PYTHONIOENCODING"] = "utf-8"
            env["PYTHONUTF8"] = "1"

            creationflags = (
                getattr(subprocess, "DETACHED_PROCESS", 0)
                | getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0)
                | getattr(subprocess, "CREATE_NO_WINDOW", 0)
            )
            log_f = open(log_path, "w", encoding="utf-8")
            err_f = open(err_path, "w", encoding="utf-8")
            try:
                proc = subprocess.Popen(
                    [py_exe, "-u", "background_worker.py"],
                    cwd=root,
                    stdin=subprocess.DEVNULL,
                    stdout=log_f,
                    stderr=err_f,
                    env=env,
                    creationflags=creationflags,
                    close_fds=True,
                )
            finally:
                log_f.close()
                err_f.close()

            deadline = time.time() + 3.0
            while time.time() < deadline:
                if proc.poll() is not None:
                    err_txt = ""
                    try:
                        with open(err_path, "r", encoding="utf-8", errors="ignore") as ef:
                            err_txt = ef.read().strip()[-400:]
                    except Exception:
                        pass
                    return False, f"Worker exited immediately (code {proc.returncode}). {err_txt}".strip()
                pids = get_worker_pids()
                if pids:
                    return True, f"Background worker daemon started (PID: {', '.join(pids)})."
                time.sleep(0.25)

            if proc.poll() is None:
                return True, f"Background worker daemon started (PID: {proc.pid})."
            return False, f"Worker exited unexpectedly (code {proc.returncode})."

        start_script = os.path.join(root, "start_worker.sh")
        if os.path.isfile(start_script):
            subprocess.run(
                ["bash", start_script],
                cwd=root,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                timeout=15,
            )
        else:
            py_exe = os.path.join(root, "venv", "bin", "python3")
            if not os.path.isfile(py_exe):
                py_exe = sys.executable or "python3"
            log_f = open(os.path.join(root, "worker.log"), "w", encoding="utf-8")
            try:
                subprocess.Popen(
                    [py_exe, "-u", "background_worker.py"],
                    cwd=root,
                    stdin=subprocess.DEVNULL,
                    stdout=log_f,
                    stderr=subprocess.STDOUT,
                    start_new_session=True,
                )
            finally:
                log_f.close()

        deadline = time.time() + 3.0
        while time.time() < deadline:
            pids = get_worker_pids()
            if pids:
                return True, f"Background worker daemon started (PID: {', '.join(pids)})."
            time.sleep(0.25)
        return False, "Worker script finished, but background_worker.py process was not detected."
    except Exception as e:
        return False, f"Failed to start worker daemon: {e}"
