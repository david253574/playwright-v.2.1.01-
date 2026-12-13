#!/usr/bin/env python3
"""
run_tampermonkey_sequence.py

Launches the real browsers installed on this laptop (NOT Playwright's bundled browsers)
in Incognito / Private mode, one after another in sequence, and acts as a local
timer + controller for `x_autonomous_laptop.user.js` (Tampermonkey) on http://127.0.0.1:8766.

When an account is created, it saves the profile locally into profiles.json + ./user_data/
and pushes it to the Oracle VM via oracle_syncer.py.
"""

import argparse
import json
import os
import socket
import subprocess
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any, Dict, List, Optional, Tuple

import import_account
import oracle_syncer
import relay_syncer


SIGNUP_URL = "https://x.com/i/flow/signup"
CONTROL_HOST = "127.0.0.1"
CONTROL_PORT = 8766
SMS_BRIDGE_PORT = 8765


def log(msg: str) -> None:
    ts = time.strftime("%H:%M:%S")
    print(f"[{ts}] {msg}", flush=True)


def get_installed_browser_candidates() -> List[Tuple[str, str, str, List[str]]]:
    """
    Returns ordered list of (key, display_name, incognito_flag, candidate_paths)
    for real browsers installed on the laptop (never ms-playwright).
    """
    if os.name == "nt":
        local = os.environ.get("LOCALAPPDATA", "")
        pf = os.environ.get("ProgramFiles", r"C:\Program Files")
        pf86 = os.environ.get("ProgramFiles(x86)", r"C:\Program Files (x86)")
        return [
            (
                "chrome",
                "Google Chrome (Incognito)",
                "--incognito",
                [
                    os.path.join(pf, "Google", "Chrome", "Application", "chrome.exe"),
                    os.path.join(pf86, "Google", "Chrome", "Application", "chrome.exe"),
                    os.path.join(local, "Google", "Chrome", "Application", "chrome.exe"),
                ],
            ),
            (
                "msedge",
                "Microsoft Edge (InPrivate)",
                "--inprivate",
                [
                    os.path.join(pf86, "Microsoft", "Edge", "Application", "msedge.exe"),
                    os.path.join(pf, "Microsoft", "Edge", "Application", "msedge.exe"),
                    os.path.join(local, "Microsoft", "Edge", "Application", "msedge.exe"),
                ],
            ),
            (
                "brave",
                "Brave Browser (Incognito)",
                "--incognito",
                [
                    os.path.join(pf, "BraveSoftware", "Brave-Browser", "Application", "brave.exe"),
                    os.path.join(pf86, "BraveSoftware", "Brave-Browser", "Application", "brave.exe"),
                    os.path.join(local, "BraveSoftware", "Brave-Browser", "Application", "brave.exe"),
                ],
            ),
            (
                "opera",
                "Opera (Private)",
                "--private",
                [
                    os.path.join(local, "Programs", "Opera", "opera.exe"),
                    os.path.join(pf, "Opera", "opera.exe"),
                    os.path.join(pf86, "Opera", "opera.exe"),
                ],
            ),
            (
                "opera_gx",
                "Opera GX (Private)",
                "--private",
                [
                    os.path.join(local, "Programs", "Opera GX", "opera.exe"),
                    os.path.join(pf, "Opera GX", "opera.exe"),
                ],
            ),
            (
                "firefox",
                "Mozilla Firefox (Private Window)",
                "-private-window",
                [
                    os.path.join(pf, "Mozilla Firefox", "firefox.exe"),
                    os.path.join(pf86, "Mozilla Firefox", "firefox.exe"),
                ],
            ),
        ]

    return [
        ("chrome", "Google Chrome (Incognito)", "--incognito", ["/usr/bin/google-chrome", "/usr/bin/google-chrome-stable"]),
        ("msedge", "Microsoft Edge (InPrivate)", "--inprivate", ["/usr/bin/microsoft-edge", "/usr/bin/microsoft-edge-stable"]),
        ("brave", "Brave Browser (Incognito)", "--incognito", ["/usr/bin/brave-browser", "/usr/bin/brave"]),
        ("opera", "Opera (Private)", "--private", ["/usr/bin/opera"]),
        ("firefox", "Mozilla Firefox (Private Window)", "-private-window", ["/usr/bin/firefox"]),
    ]


def detect_installed_browsers(selected_keys: Optional[List[str]] = None) -> List[Dict[str, str]]:
    """Finds all real installed browsers matching selected_keys (or all if None)."""
    found: List[Dict[str, str]] = []
    wanted = {k.strip().lower() for k in selected_keys if k.strip()} if selected_keys else None

    for key, label, flag, paths in get_installed_browser_candidates():
        if wanted and key not in wanted:
            continue
        exe = next((p for p in paths if p and os.path.isfile(p)), None)
        if exe:
            found.append({
                "key": key,
                "label": label,
                "flag": flag,
                "exe": exe,
            })
    return found


def _get_visible_window_titles() -> Dict[int, str]:
    """Windows helper: returns {hwnd: title} for all visible top-level windows."""
    if os.name != "nt":
        return {}
    try:
        import ctypes
        user32 = ctypes.windll.user32
        EnumWindows = user32.EnumWindows
        EnumWindowsProc = ctypes.WINFUNCTYPE(ctypes.c_bool, ctypes.c_void_p, ctypes.c_void_p)
        result: Dict[int, str] = {}

        def _cb(hwnd, _lparam):
            if user32.IsWindowVisible(hwnd):
                length = user32.GetWindowTextLengthW(hwnd)
                if length > 0:
                    buf = ctypes.create_unicode_buffer(length + 1)
                    user32.GetWindowTextW(hwnd, buf, length + 1)
                    result[int(hwnd)] = buf.value
            return True

        EnumWindows(EnumWindowsProc(_cb), 0)
        return result
    except Exception:
        return {}


def _close_new_incognito_windows(pre_hwnds: Dict[int, str], browser_key: str) -> None:
    """Closes any newly opened browser/incognito windows created during this run."""
    if os.name != "nt":
        return
    try:
        import ctypes
        user32 = ctypes.windll.user32
        post_windows = _get_visible_window_titles()
        b_hints = {
            "chrome": ["google chrome", "incognito"],
            "msedge": ["microsoft edge", "inprivate"],
            "brave": ["brave", "incognito"],
            "opera": ["opera", "private"],
            "opera_gx": ["opera", "private"],
            "firefox": ["firefox", "private"],
        }.get(browser_key, [browser_key])

        for hwnd, title in post_windows.items():
            if hwnd in pre_hwnds:
                continue
            tl = title.lower()
            if any(h in tl for h in b_hints) or any(k in tl for k in ("incognito", "inprivate", " / x", "x.com")):
                user32.PostMessageW(hwnd, 0x0010, 0, 0)
                log(f"  [{browser_key}] Closed incognito window: {title[:60]}")
    except Exception as exc:
        log(f"  [{browser_key}] Note closing window: {exc}")


def is_port_open(host: str, port: int, timeout: float = 1.0) -> bool:
    try:
        with socket.create_connection((host, port), timeout=timeout):
            return True
    except OSError:
        return False


def _save_and_sync_profile(payload: Dict[str, Any], push_oracle: bool = True) -> Optional[Dict[str, Any]]:
    """Saves an account received from Tampermonkey locally and pushes it to Oracle VM."""
    username = str(payload.get("username") or "").strip().lstrip("@")
    password = str(payload.get("password") or "07058478793David=.").strip()
    phone = str(payload.get("phone") or "").strip()
    bio = str(payload.get("bio") or "").strip()
    website = str(payload.get("website") or "").strip()
    auth_token = str(payload.get("auth_token") or "").strip()
    ct0 = str(payload.get("ct0") or "").strip()

    if not username:
        log("[Save] Received REGISTER_PROFILE with empty username; skipping.")
        return None

    saved_entry: Optional[Dict[str, Any]] = None
    if auth_token:
        saved_entry = import_account.import_account(
            username=username,
            auth_token=auth_token,
            password=password,
            verify=False,
            log_fn=log,
        )
    else:
        saved_entry = relay_syncer._save_account_without_auth_token(
            username=username,
            password=password,
            phone=phone,
            ct0=ct0,
            log_fn=log,
        )

    if not saved_entry:
        return None

    account_id = saved_entry.get("id")
    # Enrich local profiles.json entry with phone, bio, website, ct0
    profiles_path = "profiles.json"
    if os.path.exists(profiles_path):
        try:
            with open(profiles_path, "r", encoding="utf-8") as f:
                profiles = json.load(f)
            for p in profiles:
                if p.get("id") == account_id:
                    if phone:
                        p["phone"] = phone
                    if bio:
                        p["bio"] = bio
                    if website:
                        p["website"] = website
                    if ct0:
                        p["ct0"] = ct0
                    saved_entry = p
                    break
            with open(profiles_path, "w", encoding="utf-8") as f:
                json.dump(profiles, f, indent=4)
        except Exception as exc:
            log(f"[Save] Warning updating metadata in profiles.json: {exc}")

    if push_oracle and account_id:
        if not auth_token:
            log(f"[OracleSync] Skipping Oracle VM push for [{account_id}] (@{username}) — auth_token missing.")
        else:
            def _bg_oracle_push(acc_id: str, entry: Dict[str, Any], uname: str) -> None:
                try:
                    ok = oracle_syncer.sync_account_to_oracle(acc_id, profile_dict=entry, log_fn=log)
                    if ok:
                        log(f"[OracleSync] Pushed [{acc_id}] (@{uname}) to Oracle VM.")
                    else:
                        log(f"[OracleSync] Failed to push [{acc_id}] (@{uname}) to Oracle VM.")
                except Exception as exc:
                    log(f"[OracleSync] Error pushing [{acc_id}] to Oracle VM: {exc}")

            threading.Thread(
                target=_bg_oracle_push,
                args=(account_id, dict(saved_entry), username),
                daemon=True,
                name=f"OraclePush-{account_id}",
            ).start()

    return saved_entry


class BotControlState:
    """Thread-safe shared state between the HTTP control server and the browser runner."""

    def __init__(self, push_oracle: bool = True, website: str = "") -> None:
        self.lock = threading.Lock()
        self.command = "idle"
        self.session_id = ""
        self.browser = ""
        self.deadline_ts = 0.0
        self.push_oracle = push_oracle
        self.website = website.strip()
        self.done_event = threading.Event()
        self.registered_usernames = set()
        self.last_log_line = ""
        self.last_result: Optional[Dict[str, Any]] = None

    def start_session(self, session_id: str, browser_key: str, timeout_secs: int) -> None:
        with self.lock:
            self.command = "run"
            self.session_id = session_id
            self.browser = browser_key
            self.deadline_ts = time.time() + timeout_secs
            self.last_result = None
            self.last_log_line = ""
            self.done_event.clear()

    def stop_session(self) -> None:
        with self.lock:
            self.command = "stop"
            self.deadline_ts = 0.0

    def get_control_payload(self) -> Dict[str, Any]:
        with self.lock:
            rem_ms = max(0, int((self.deadline_ts - time.time()) * 1000)) if self.deadline_ts > 0 else 0
            return {
                "command": self.command,
                "session_id": self.session_id,
                "browser": self.browser,
                "remaining_ms": rem_ms,
                "website": self.website,
            }

    def handle_log(self, data: Dict[str, Any]) -> Dict[str, Any]:
        action = str(data.get("action") or "").strip()
        msg = str(data.get("message") or "").strip()
        step = str(data.get("step") or "").strip()

        if msg:
            line = f"[{self.browser or 'TM'}] {msg}"
            with self.lock:
                if line != self.last_log_line and not msg.startswith("Status:"):
                    self.last_log_line = line
                    log(line)

        if action == "REGISTER_PROFILE":
            uname = str(data.get("username") or "").strip().lstrip("@").lower()
            with self.lock:
                already = uname in self.registered_usernames
                if uname:
                    self.registered_usernames.add(uname)
            if not already:
                saved = _save_and_sync_profile(data, push_oracle=self.push_oracle)
                with self.lock:
                    self.last_result = saved or {"username": uname, "status": "Saved"}
            return {"ok": True, "registered": True}

        if action == "SESSION_COMPLETE":
            incoming_sid = str(data.get("session_id") or "").strip()
            with self.lock:
                active_sid = self.session_id
                is_active = (self.command == "run")
            if not is_active or (incoming_sid and active_sid and incoming_sid != active_sid):
                log(f"[{self.browser or 'TM'}] Ignoring stale SESSION_COMPLETE (session_id={incoming_sid}).")
                return {"ok": True, "ignored": True}
            log(f"[{self.browser or 'TM'}] Session complete ({data.get('reason', 'DONE')}).")
            self.done_event.set()
            return {"ok": True, "completed": True}

        if step == "SIGNUP_SUCCESS" and not action:
            # Fallback if script reached home without SESSION_COMPLETE
            return {"ok": True}

        return {"ok": True}


def make_handler(state: BotControlState):
    class ControlHandler(BaseHTTPRequestHandler):
        def _send_json(self, code: int, payload: Dict[str, Any]) -> None:
            body = json.dumps(payload).encode("utf-8")
            try:
                self.send_response(code)
                self.send_header("Content-Type", "application/json")
                self.send_header("Access-Control-Allow-Origin", "*")
                self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
                self.send_header("Access-Control-Allow-Headers", "Content-Type")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)
            except (ConnectionAbortedError, ConnectionResetError, BrokenPipeError):
                pass

        def do_OPTIONS(self) -> None:
            self._send_json(200, {"ok": True})

        def do_GET(self) -> None:
            if self.path.split("?")[0] == "/control":
                self._send_json(200, state.get_control_payload())
            else:
                self._send_json(404, {"error": "Not found"})

        def do_POST(self) -> None:
            if self.path.split("?")[0] == "/log":
                length = int(self.headers.get("Content-Length", "0") or "0")
                raw = self.rfile.read(length) if length > 0 else b"{}"
                try:
                    data = json.loads(raw.decode("utf-8"))
                except Exception:
                    data = {}
                resp = state.handle_log(data if isinstance(data, dict) else {})
                self._send_json(200, resp)
            else:
                self._send_json(404, {"error": "Not found"})

        def log_message(self, format: str, *args: Any) -> None:
            return

    return ControlHandler


def run_sequence(args: argparse.Namespace) -> None:
    selected = [b.strip() for b in args.browsers.split(",")] if args.browsers and args.browsers.lower() != "all" else None
    browsers = detect_installed_browsers(selected)

    if args.list_browsers:
        print("Detected installed browsers:")
        for b in browsers:
            print(f"  - {b['key']}: {b['label']} -> {b['exe']} ({b['flag']})")
        return

    if not browsers:
        log("ERROR: No supported browsers found on this laptop.")
        sys.exit(1)

    log("=" * 65)
    log("TAMPERMONKEY SEQUENTIAL INCOGNITO RUNNER (REAL LAPTOP BROWSERS)")
    log(f"Browsers ({len(browsers)}): {', '.join(b['key'] for b in browsers)}")
    log(f"Timer per browser: {args.timeout}s | Cooldown: {args.cooldown}s | Cycles: {args.cycles}")
    log(f"Oracle VM Push: {'ENABLED' if not args.no_oracle else 'DISABLED'}")
    log("=" * 65)

    sms_proc = None
    if not is_port_open("127.0.0.1", SMS_BRIDGE_PORT):
        if args.start_sms_bridge and os.path.exists("telegram_sms_bridge.py"):
            log(f"Starting telegram_sms_bridge.py on port {SMS_BRIDGE_PORT}...")
            sms_proc = subprocess.Popen([sys.executable, "telegram_sms_bridge.py"])
            time.sleep(2.0)
        else:
            log(f"WARNING: Nothing listening on 127.0.0.1:{SMS_BRIDGE_PORT} (Telegram SMS bridge). Start it or switch Tampermonkey to HeroSMS.")

    state = BotControlState(push_oracle=not args.no_oracle, website=args.website)
    server = ThreadingHTTPServer((CONTROL_HOST, CONTROL_PORT), make_handler(state))
    srv_thread = threading.Thread(target=server.serve_forever, daemon=True, name="BotControlServer")
    srv_thread.start()
    log(f"Bot Control & Monitor server listening on http://{CONTROL_HOST}:{CONTROL_PORT}")

    results: List[Dict[str, str]] = []
    total_runs = len(browsers) * args.cycles

    try:
        run_idx = 0
        for cycle in range(1, args.cycles + 1):
            for b in browsers:
                run_idx += 1
                session_id = f"{b['key']}_{cycle}_{int(time.time())}"
                log(f"\n[{run_idx}/{total_runs}] Launching {b['label']} in Incognito...")
                log(f"  Executable: {b['exe']} {b['flag']}")

                state.start_session(session_id=session_id, browser_key=b["key"], timeout_secs=args.timeout)
                pre_hwnds = _get_visible_window_titles()
                proc = subprocess.Popen([b["exe"], b["flag"], args.url])

                deadline = time.time() + args.timeout
                last_tick = 0.0
                completed = False
                while time.time() < deadline:
                    if state.done_event.wait(timeout=1.0):
                        completed = True
                        time.sleep(2.5)  # Allow any final telemetry/save to settle
                        break
                    now = time.time()
                    if now - last_tick >= 30.0:
                        rem = max(0, int(deadline - now))
                        log(f"  [{b['key']}] Timer remaining: {rem}s")
                        last_tick = now

                state.stop_session()
                if not completed:
                    log(f"  [{b['key']}] Timer expired ({args.timeout}s). Stopping session.")

                try:
                    if proc.poll() is None:
                        proc.terminate()
                except Exception:
                    pass
                _close_new_incognito_windows(pre_hwnds, b["key"])

                res_entry = state.last_result
                results.append({
                    "browser": b["label"],
                    "status": "Success" if res_entry else ("Completed" if completed else "Timed Out"),
                    "username": f"@{res_entry.get('username')}" if res_entry else "-",
                    "account_id": str(res_entry.get("id", "-")) if res_entry else "-",
                })

                if run_idx < total_runs:
                    is_end_of_wave = (run_idx % len(browsers) == 0)
                    if is_end_of_wave and args.wave_interval > 0:
                        log(f"Wave {cycle} finished. Sleeping {args.wave_interval}m before next wave...")
                        time.sleep(args.wave_interval * 60)
                    elif args.cooldown > 0:
                        log(f"Cooling down {args.cooldown}s before next browser...")
                        time.sleep(args.cooldown)
    except KeyboardInterrupt:
        log("Interrupted by user.")
    finally:
        state.stop_session()
        server.shutdown()
        server.server_close()
        if sms_proc and sms_proc.poll() is None:
            sms_proc.terminate()

    log("\n" + "=" * 65)
    log("SEQUENTIAL RUN SUMMARY:")
    for r in results:
        log(f"  - {r['browser']}: {r['status']} | {r['username']} ({r['account_id']})")
    log("=" * 65)


def main() -> None:
    parser = argparse.ArgumentParser(description="Sequential Incognito Browser Runner for Tampermonkey Bot")
    parser.add_argument("--browsers", default="all", help="Comma-separated browser keys (chrome,msedge,brave,opera,firefox) or 'all'")
    parser.add_argument("--list-browsers", action="store_true", help="List detected installed browsers and exit")
    parser.add_argument("--timeout", type=int, default=300, help="Timer per browser in seconds (default: 300)")
    parser.add_argument("--cooldown", type=int, default=15, help="Seconds to wait between browsers (default: 15)")
    parser.add_argument("--wave-interval", type=int, default=0, help="Minutes to wait between full cycles (default: 0)")
    parser.add_argument("--cycles", type=int, default=1, help="Number of full browser cycles (default: 1)")
    parser.add_argument("--url", default=SIGNUP_URL, help="Target URL to open in incognito")
    parser.add_argument("--no-oracle", action="store_true", help="Skip pushing created accounts to Oracle VM")
    parser.add_argument("--start-sms-bridge", action="store_true", help="Auto-start telegram_sms_bridge.py if port 8765 is closed")
    parser.add_argument("--website", default="", help="Profile bio website link pushed to Tampermonkey via /control")
    args = parser.parse_args()
    run_sequence(args)


if __name__ == "__main__":
    main()
