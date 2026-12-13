class IdentityVerificationChallengeError(RuntimeError): pass
import os
import time
import re
import json
import math
import random
import string
import threading
import queue
import shutil

try:
    from patchright.sync_api import sync_playwright
except ImportError:
    from playwright.sync_api import sync_playwright

import email_alias_manager
from herosms_client import HeroSMSClient
from stealth_config import STEALTH_USER_AGENT, apply_stealth_to_context
import subprocess
import urllib.request

try:
    import female_profile_vault
except ImportError:
    female_profile_vault = None

from account_login import (
    STRIP_AUTOMATION_ARGS,
    cleanup_profile_locks,
    update_twitter_profile,
    enable_chat_messages,
    setup_chat_passcode,
    terminate_chrome_processes,
    join_target_communities_in_browser
)
from account_creator import (
    human_move,
    human_click,
    human_type,
    safe_type_input,
    generate_random_profile,
    get_next_account_id,
    dismiss_cookie_banner_if_present,
    fill_birthday_if_present,
    prepare_phone_input_dialog,
    handle_post_signup_onboarding,
    fill_unified_setup_if_present,
    fill_individual_setup_screens_if_present,
    dismiss_error_retry_modals_if_present,
    handle_privacy_and_settings_review,
    handle_full_post_sms_flow,
    dismiss_leave_signup_if_present,
    handle_connect_friends_if_present
)

def is_cdp_ready(port=9222):
    try:
        with urllib.request.urlopen(f'http://127.0.0.1:{port}/json/version', timeout=1) as res:
            return res.status == 200
    except Exception:
        return False

def find_chrome_executable():
    import shutil
    if os.name == "nt":
        candidates = [
            os.path.expandvars(r"%ProgramFiles%\Google\Chrome\Application\chrome.exe"),
            os.path.expandvars(r"%ProgramFiles(x86)%\Google\Chrome\Application\chrome.exe"),
            os.path.expandvars(r"%LocalAppData%\Google\Chrome\Application\chrome.exe"),
            os.path.expandvars(r"%ProgramFiles%\Microsoft\Edge\Application\msedge.exe"),
            os.path.expandvars(r"%ProgramFiles(x86)%\Microsoft\Edge\Application\msedge.exe"),
            os.path.expandvars(r"%LocalAppData%\Microsoft\Edge\Application\msedge.exe"),
            os.path.expandvars(r"%ProgramFiles%\BraveSoftware\Brave-Browser\Application\brave.exe"),
            os.path.expandvars(r"%LocalAppData%\BraveSoftware\Brave-Browser\Application\brave.exe"),
        ]
        for c in candidates:
            if os.path.exists(c):
                return c
        for cmd in ["chrome", "chrome.exe", "msedge", "msedge.exe"]:
            w = shutil.which(cmd)
            if w:
                return w
        return "chrome"

    candidates = [
        "/opt/google/chrome/chrome",
        "/usr/bin/google-chrome",
        "/usr/bin/google-chrome-stable",
        "/usr/bin/chromium-browser",
        "/usr/bin/chromium",
    ]
    import glob
    candidates.extend(glob.glob(os.path.expanduser("~/.cache/ms-playwright/chromium-*/chrome-linux*/chrome")))
    for c in candidates:
        if os.path.exists(c) and os.access(c, os.X_OK):
            return c
    return "/opt/google/chrome/chrome"

def ensure_cdp_chrome_running(port=9222, user_data_dir=None, incognito=False, log_fn=print):
    if not user_data_dir:
        user_data_dir = os.path.expanduser('~/.config/google-chrome-cdp')
    os.makedirs(user_data_dir, exist_ok=True)
    cleanup_profile_locks(user_data_dir)
        
    env = dict(os.environ)
    if os.name != "nt":
        if os.path.exists('/tmp/.X11-unix/X0'):
            env['DISPLAY'] = ':0'
            if os.path.exists('/run/user/1000/gdm/Xauthority'):
                env['XAUTHORITY'] = '/run/user/1000/gdm/Xauthority'
            elif os.path.exists(os.path.expanduser('~/.Xauthority')):
                env['XAUTHORITY'] = os.path.expanduser('~/.Xauthority')
        elif 'DISPLAY' not in env:
            env['DISPLAY'] = ':99'
        
    mode_str = "INCOGNITO MODE" if incognito else "NORMAL MODE"
    log_fn(f"Spawning native Google Chrome on port {port} in [{mode_str}] (profile: {user_data_dir}, display {env.get('DISPLAY')})...")
    chrome_bin = find_chrome_executable()
    chrome_cmd = [
        chrome_bin,
        f'--remote-debugging-port={port}',
        '--remote-allow-origins=*',
        f'--user-data-dir={user_data_dir}',
        '--use-fake-ui-for-media-stream',
        '--disable-blink-features=AutomationControlled',
        '--disable-infobars',
        '--disable-features=Translate',
        '--disable-sync',
        '--no-first-run',
        '--no-default-browser-check',
        '--start-maximized',
        '--window-size=1920,1080',
    ]
    if incognito:
        chrome_cmd.append('--incognito')
    try:
        from stealth_config import get_safe_proxy_kwargs
        proxy_kw = get_safe_proxy_kwargs()
        if "proxy" in proxy_kw and "server" in proxy_kw["proxy"]:
            proxy_srv = proxy_kw["proxy"]["server"]
            chrome_cmd.append(f'--proxy-server={proxy_srv}')
            log_fn(f"CDP Chrome routing via mobile proxy: {proxy_srv}")
    except Exception as pe:
        log_fn(f"Notice: Proxy check: {pe}")

    startupinfo = None
    if os.name == "nt":
        try:
            startupinfo = subprocess.STARTUPINFO()
            startupinfo.lpDesktop = r"WinSta0\Default"
            startupinfo.dwFlags |= subprocess.STARTF_USESHOWWINDOW
            startupinfo.wShowWindow = 1  # SW_SHOWNORMAL
        except Exception:
            pass

    proc = subprocess.Popen(chrome_cmd, env=env, startupinfo=startupinfo, start_new_session=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    
    for _ in range(12):
        time.sleep(1)
        if is_cdp_ready(port):
            log_fn(f"Native Chrome CDP bound and listening on port {port}!")
            return proc
            
    log_fn(f"Warning: CDP port {port} did not respond within timeout.")
    return proc

def stop_cdp_chrome(port=9222, log_fn=print, proc=None, **kwargs):
    """Cleanly terminates the CDP Chrome instance so the next account starts in a pristine browser."""
    if proc is not None:
        try:
            if hasattr(proc, "poll") and proc.poll() is None:
                proc.terminate()
                try:
                    proc.wait(timeout=2.0)
                except Exception:
                    proc.kill()
                    try:
                        proc.wait(timeout=1.0)
                    except Exception: pass
            if log_fn: log_fn("CDP Chrome process cleanly terminated via process handle.")
        except Exception: pass
    if os.name != "nt":
        try:
            subprocess.run(["fuser", "-k", "-9", f"{port}/tcp"], capture_output=True, timeout=5)
        except Exception: pass
        try:
            subprocess.run(f"pkill -9 -f 'remote-debugging-port={port}'", shell=True, capture_output=True, timeout=5)
        except Exception: pass
    else:
        try:
            import csv
            out = subprocess.check_output(
                ['wmic', 'process', 'get', 'ProcessId,CommandLine', '/format:csv'],
                text=True, timeout=5, stderr=subprocess.DEVNULL
            )
            reader = csv.reader([l for l in out.splitlines() if l.strip()])
            next(reader, None)
            port_flag = f"remote-debugging-port={port}".lower()
            for row in reader:
                if len(row) >= 3 and port_flag in row[1].lower() and row[2].strip().isdigit():
                    subprocess.run(['taskkill', '/F', '/T', '/PID', row[2].strip()], capture_output=True, timeout=3)
        except Exception:
            pass
    cdp_dir = os.path.expanduser('~/.config/google-chrome-cdp')
    terminate_chrome_processes(user_data_dir=cdp_dir, port=port, log_fn=log_fn)

def parse_joinflow_response_error(raw_bytes: bytes):
    """Extracts human-readable error strings from Jetfuel (jf.x.com) binary/text action responses."""
    if not raw_bytes:
        return None
    try:
        runs = [m.decode("ascii", errors="ignore") for m in re.findall(rb'[\x20-\x7e]{6,}', raw_bytes)]
    except Exception:
        return None
    if not runs:
        return None
    joined = " | ".join(runs)
    joined_low = joined.lower()
    error_markers = [
        "sorry, something is not right",
        "please try using a different method",
        "something went wrong",
        "try again later",
        "rate limit",
        "suspicious",
        "blocked",
        "unavailable",
        "already registered",
        "already in use",
        "phone number",
    ]
    if "begin_verification2" in joined_low or "errors" in joined_low or any(m in joined_low for m in error_markers):
        for r in runs:
            r_low = r.lower()
            if any(m in r_low for m in error_markers):
                # Strip Jetfuel length-prefix char before message (e.g. 'errorsNSorry...' or 'codeNSorry...')
                cleaned = re.sub(r'^(?:errors|error|code|message)[A-Za-z]?(?=[A-Z])', '', r).strip()
                return cleaned or r
    return None

def ensure_country_is_us(x_page, log_fn=print):
    """Guarantees country picker is set to United States (+1), preventing area code prefix auto-detection traps."""
    try:
        c_btn = x_page.locator("button.jf-phone-country-button").first
        if c_btn.is_visible(timeout=1000):
            lbl = c_btn.get_attribute("aria-label") or ""
            if "United States" not in lbl and "+1" not in lbl:
                if log_fn: log_fn(f"Notice: Country selector switched to '{lbl}'. Reverting to United States (+1)...")
                try: human_click(x_page, c_btn)
                except Exception: c_btn.click(force=True)
                time.sleep(1.0)
                us_opt = x_page.locator('div[role="option"]:has-text("United States"), button:has-text("United States"), li:has-text("United States"), span:text-is("United States")').first
                if us_opt.is_visible(timeout=2000):
                    try: human_click(x_page, us_opt)
                    except Exception: us_opt.click(force=True)
                    time.sleep(1.0)
    except Exception as e:
        if log_fn: log_fn(f"Country switch note: {e}")

def submit_phone_registration(x_page, phone_input=None, log_fn=print):
    """
    Resiliently submits the phone number form in Twitter JoinFlow.
    Handles styled div/p/button Continue elements, Enter keypress, and DOM JS submit.
    """
    if phone_input:
        try:
            phone_input.focus()
            phone_input.evaluate("el => { el.dispatchEvent(new Event('input', { bubbles: true })); el.dispatchEvent(new Event('change', { bubbles: true })); }")
            time.sleep(0.2)
            # If Continue button is disabled, trigger validation mask by cycling last digit
            cont_check = x_page.locator('button:has-text("Continue"):visible, div[role="button"]:has-text("Continue"):visible, button:has-text("Next"):visible').first
            if cont_check.is_visible(timeout=400):
                if cont_check.get_attribute("aria-disabled") == "true" or cont_check.get_attribute("disabled") is not None:
                    cur_val = phone_input.input_value()
                    digits = re.sub(r'\D', '', cur_val)
                    if digits:
                        phone_input.focus()
                        x_page.keyboard.press("End")
                        x_page.keyboard.press("Backspace")
                        time.sleep(0.1)
                        x_page.keyboard.press(digits[-1])
                        time.sleep(0.3)
            phone_input.press("Enter")
            time.sleep(0.5)
        except Exception:
            pass

    cont_selectors = [
        'div[role="dialog"] button:has-text("Continue"):visible',
        'div[role="dialog"] div[role="button"]:has-text("Continue"):visible',
        'div[role="dialog"] button:has(p:has-text("Continue")):visible',
        'div[role="dialog"] button[type="submit"]:has-text("Continue"):visible',
        'div[role="dialog"] div:text-is("Continue"):visible',
        'div[role="dialog"] p:text-is("Continue"):visible',
        'div[role="dialog"] span:text-is("Continue"):visible',
        'button:has-text("Continue"):visible',
        'div[role="button"]:has-text("Continue"):visible',
        'div:text-is("Continue"):visible',
        'p:text-is("Continue"):visible',
        'span:text-is("Continue"):visible',
        'button:has-text("Next"):visible',
        'div[role="button"]:has-text("Next"):visible'
    ]
    p_cont = x_page.locator(", ".join(cont_selectors)).last
    try:
        if p_cont.is_visible(timeout=1000):
            try:
                human_click(x_page, p_cont)
            except Exception:
                p_cont.click(force=True)
            time.sleep(1.0)
    except Exception:
        pass

    # DOM JavaScript fallback: direct click or form submit
    try:
        x_page.evaluate("""() => {
            const walker = document.createTreeWalker(document.body, NodeFilter.SHOW_ELEMENT);
            let node;
            while (node = walker.nextNode()) {
                if (node.children.length === 0 && (node.textContent || '').trim().toLowerCase() === 'continue') {
                    if (node.offsetParent !== null) {
                        node.click();
                        if (node.parentElement) node.parentElement.click();
                        return true;
                    }
                }
            }
            const forms = document.querySelectorAll('form');
            for (const f of forms) {
                if (f.offsetParent !== null) {
                    f.requestSubmit ? f.requestSubmit() : f.submit();
                    return true;
                }
            }
            return false;
        }""")
    except Exception:
        pass
    time.sleep(1.0)

    # Safety: ensure 'Leave sign up?' or 'Connect with friends' is not misidentified
    dismiss_leave_signup_if_present(x_page, log_fn=log_fn)
    handle_connect_friends_if_present(x_page, log_fn=log_fn)

    # Dismiss any immediate confirmation dialog (OK / Verify) using exact matching only
    ok_selectors = [
        'button[data-testid="confirmationSheetConfirm"]:visible',
        'div[role="button"][data-testid="confirmationSheetConfirm"]:visible',
        'button:text-is("OK"):visible',
        'button:text-is("Ok"):visible',
        'div[role="button"]:text-is("OK"):visible',
        'div[role="button"]:text-is("Ok"):visible',
        'span:text-is("OK"):visible',
        'span:text-is("Ok"):visible'
    ]
    ok_modal = x_page.locator(", ".join(ok_selectors)).first
    try:
        if ok_modal.is_visible(timeout=2000):
            if log_fn: log_fn("Confirming phone verification dispatch modal (OK)...")
            try: human_click(x_page, ok_modal)
            except Exception: ok_modal.click(force=True)
            time.sleep(1.5)
            return True
    except Exception:
        pass
    return True

def is_browser_closed_error(exc) -> bool:
    """Returns True if the exception was caused by the browser window/tab being closed or disconnected."""
    if not exc:
        return False
    msg = str(exc).lower()
    closed_keywords = [
        "target page, context or browser has been closed",
        "target closed",
        "browser has been closed",
        "browser closed",
        "page closed",
        "connection closed",
        "page was closed",
        "session closed",
        "browser window was closed",
        "browser tab or window was closed",
        "registration cancelled by operator"
    ]
    return any(k in msg for k in closed_keywords)

ACTIVE_EMAIL_SESSIONS = {}

class EmailRegistrationSession:
    """
    Manages an interactive or automated email-based X account registration.
    Uses native Google Chrome via Patchright on display :0 (Hardware GPU) with
    the exact stealth patches from Multi-Account Batch Onboarding.
    If Twitter requests a phone number, automatically rents a US line from HeroSMS.
    """
    def __init__(self, account_id=None, base_email="", strategy="dot",
                 custom_name=None, custom_username=None, custom_password=None,
                 custom_bio=None, custom_website="",
                 custom_avatar=None, browser_engine="chrome", incognito=True,
                 auto_vault=True, use_herosms_fallback=False, use_cdp=True, log_fn=print, **kwargs):
        self.account_id = account_id or get_next_account_id()
        self.strategy = strategy
        self.cooldown_minutes = kwargs.get("cooldown_minutes", 15)
        self.auto_rotate_browser = kwargs.get("auto_rotate_browser", True) or (browser_engine in ["auto", "rotate", "auto_rotate"])
        if "skip_chat_passcode" in kwargs and kwargs["skip_chat_passcode"] is not None:
            self.skip_chat_passcode = bool(kwargs["skip_chat_passcode"])
        else:
            self.skip_chat_passcode = (strategy in ("discord", "unify", "unify_x"))
        direct_input = kwargs.get("direct_email") or kwargs.get("email")
        if direct_input:
            self.base_email = direct_input.strip()
            self.alias_email = direct_input.strip()
            self.strategy = "direct"
        elif self.strategy in ("discord", "unify", "unify_x"):
            self.base_email = "pending_discord_acquisition@outlook.com"
            self.alias_email = "pending_discord_acquisition@outlook.com"
            self.strategy = "discord"
        elif self.strategy in ("direct", "exact", "raw"):
            self.base_email = base_email.strip()
            self.alias_email = self.base_email
            self.strategy = "direct"
        else:
            self.base_email = base_email.strip()
            self.alias_email = kwargs.get("alias_email") or kwargs.get("custom_alias") or email_alias_manager.get_or_create_alias_for_account(
                self.account_id, base_email=self.base_email, strategy=self.strategy
            )
        self.code_timeout = kwargs.get("code_timeout", 600)
        self.use_herosms_fallback = use_herosms_fallback
        self.use_cdp = use_cdp
        self.browser_engine = browser_engine
        self.incognito = incognito
        self.custom_avatar = custom_avatar
        self.rented_phone = None
        self.user_data_dir = None
        self.page = None
        
        self.creds = generate_random_profile(
            first_name="Amy" if (custom_name and "amy" in custom_name.lower()) else None
        )
        is_placeholder_name = (custom_name or "").strip().lower() in ["jessica miller", "jessica"]
        is_placeholder_user = (custom_username or "").strip().lower() in ["jessica_m102", "user123"]

        if custom_name and not (auto_vault and is_placeholder_name):
            self.creds["name"] = custom_name.strip()
        elif auto_vault and female_profile_vault:
            self.creds["name"] = female_profile_vault.get_random_female_name()
            
        if custom_username and not (auto_vault and is_placeholder_user):
            self.creds["username"] = custom_username.strip()
        else:
            name_parts = self.creds["name"].split()
            f = name_parts[0].lower()
            l = name_parts[-1].lower()[:3] if len(name_parts) > 1 else "x"
            suffix = "".join(random.choices(string.digits, k=3))
            self.creds["username"] = f"{f}_{l}{suffix}"
        
        DEFAULT_PWD = os.getenv("DEFAULT_ACCOUNT_PASSWORD", self.creds.get("password", "ChangeMe_Pass!8"))
        if custom_password:
            self.creds["password"] = custom_password.strip()
        elif self.strategy in ("direct", "discord", "unify", "unify_x"):
            self.creds["password"] = DEFAULT_PWD
        
        self.bio = custom_bio
        if not self.bio and auto_vault and female_profile_vault:
            self.bio = female_profile_vault.get_random_female_bio()
            
        # Parse website: support single, multiple/smashed, and Amy rotation
        target_web = custom_website
        try:
            if female_profile_vault:
                parsed_w = female_profile_vault.parse_urls(custom_website) if custom_website else []
                if len(parsed_w) > 1:
                    target_web = random.choice(parsed_w)
                elif parsed_w:
                    target_web = parsed_w[0]
                
                if female_profile_vault.is_amy_profile(self.creds):
                    if not target_web:
                        target_web = female_profile_vault.get_random_amy_website()
        except Exception:
            pass
        self.website = target_web
        
        self.log_fn = log_fn
        self.logs = []
        self.discord_channel_url = (kwargs.get("discord_channel_url") or "").strip()
        self.status = "idle" # idle, running, awaiting_code, completing, success, failed
        self.status_detail = ""
        self.code_queue = queue.Queue()
        self.cancel_requested = False
        self.last_screenshot = None
        self.result_profile = None
        self.chrome_proc = None
        self.error_message = None
        self.thread = None
        self.rented_phone = None
        self.browser = None
        self.context = None
        self.code_type = "email" # "email" or "sms"
        self.code_recipient = self.alias_email
        self.last_joinflow_error = None
        self.reached_code_screen = False
        self._explicit_auto_rotate = (
            kwargs.get("auto_rotate_browser") is True
            or (browser_engine or "").lower().strip() in ["auto", "rotate", "auto_rotate"]
        )

    def log(self, msg):
        self.status_detail = msg
        self.logs.append(f"[{time.strftime('%H:%M:%S')}] {msg}")
        if len(self.logs) > 200:
            self.logs = self.logs[-200:]
        self.log_fn(msg)

    def provide_verification_code(self, code):
        """Called by Streamlit UI or CLI when the user inputs the received code."""
        cleaned = code.strip()
        self.log(f"Verification code received: {cleaned}")
        self.code_queue.put(cleaned)

    def check_cancelled(self):
        """Raises RuntimeError immediately if cancellation was requested or the browser window was closed."""
        if self.cancel_requested or os.path.exists("batch_creator.stop"):
            self.status = "cancelled"
            raise RuntimeError("Registration cancelled by operator.")
        if hasattr(self, "page") and self.page:
            try:
                if self.page.is_closed():
                    self.status = "cancelled"
                    self.cancel_requested = True
                    raise RuntimeError("Browser window was closed by user.")
            except Exception as pe:
                if is_browser_closed_error(pe):
                    self.status = "cancelled"
                    self.cancel_requested = True
                    raise RuntimeError("Browser window was closed by user.")

    def safe_sleep(self, seconds, step=0.25):
        """Interruptible sleep that checks every `step` seconds for cancellation or closed browser."""
        t0 = time.time()
        while time.time() - t0 < seconds:
            self.check_cancelled()
            time.sleep(min(step, max(0.01, seconds - (time.time() - t0))))

    def cancel(self):
        self.cancel_requested = True
        self.status = "cancelled"
        self.log("Cancellation requested by operator. Halting browser session...")
        self.code_queue.put(None)
        
        # Terminate any running browser process associated with this profile directory
        if self.user_data_dir and os.path.exists(self.user_data_dir):
            if os.name != "nt":
                try:
                    abs_dir = os.path.abspath(self.user_data_dir)
                    import subprocess
                    subprocess.run(f"pkill -9 -f '.*--user-data-dir={abs_dir}'", shell=True, capture_output=True, timeout=2)
                except Exception:
                    pass
        if self.chrome_proc:
            try:
                self.chrome_proc.terminate()
            except Exception:
                pass


    def start_background(self):
        """Starts registration in a background thread for non-blocking UI."""
        ACTIVE_EMAIL_SESSIONS[self.account_id] = self
        self.status = "running"
        self.thread = threading.Thread(target=self.run, daemon=True)
        self.thread.start()

    def handle_face_verification(self, x_page, dialog=None, max_wait_sec=180) -> bool:
        """
        Assistance gate for Twitter's biometric face liveness challenge ('Confirm you're a human' / 'Confirm with Face').
        1. Keeps the Chrome window open and visible on screen :0.
        2. Notifies operator: "Face challenge visible on screen. Waiting up to 180s for you to complete it...".
        3. Polls in the background without closing the page until Twitter detects the face scan has passed and transitions.
        4. Resumes automation automatically once operator completes it.
        """
        cur_url = (getattr(x_page, "url", "") or "").lower()
        if not dialog:
            dialog = x_page.locator('div[role="dialog"]').first
        dialog_text = ""
        try:
            if dialog.is_visible(timeout=500):
                dialog_text = dialog.inner_text().lower()
        except Exception: pass

        face_btn = x_page.locator('button:has-text("Confirm with Face"), div[role="button"]:has-text("Confirm with Face")').first
        captcha_frame = x_page.locator('iframe[src*="arkoselabs"], iframe[title*="challenge" i], div:has-text("Authenticate your account")').first

        is_face = (
            "face_liveness" in cur_url 
            or "confirm with face" in dialog_text 
            or "confirm you're a human" in dialog_text 
            or face_btn.is_visible(timeout=500)
            or captcha_frame.is_visible(timeout=500)
        )
        if not is_face:
            return False

        self.log(f"[Security Notice] Face challenge visible on screen for account [{self.account_id}]. Waiting up to {max_wait_sec}s for you to complete it...")
        
        # Ensure browser window is focused and visible on desktop display :0
        try:
            x_page.bring_to_front()
            if os.name != "nt":
                subprocess.run(["wmctrl", "-a", "Chrome"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=1.0)
        except Exception: pass

        face_shot = f"face_challenge_{self.account_id}_manual.png"
        try:
            x_page.screenshot(path=face_shot)
            self.log(f"Preserved diagnostic screenshot: {face_shot}")
        except Exception as se:
            self.log(f"[Screenshot Notice] Could not capture diagnostic screenshot: {se}")

        try:
            from telegram_notifier import send_challenge_alert
            send_challenge_alert(
                "Biometric / Face Verification Visible",
                f"Account {self.account_id}: Face challenge visible on screen. Waiting up to {max_wait_sec}s for operator to complete it...",
                screenshot_path=face_shot if os.path.exists(face_shot) else None
            )
        except Exception as te:
            self.log(f"[Telegram Notice] Alert could not be dispatched: {te}")

        # If 'Confirm with Face' button is visible, click it to activate the laptop webcam directly
        try:
            if face_btn.is_visible(timeout=1000):
                self.log("Clicking 'Confirm with Face' button to activate laptop webcam stream...")
                human_click(x_page, face_btn)
                time.sleep(1.5)
        except Exception as be:
            self.log(f"Notice activating face button: {be}")

        # Poll in the background without closing the page until Twitter detects face scan passed
        start_t = time.time()
        last_log_t = start_t
        while time.time() - start_t < max_wait_sec:
            elapsed = int(time.time() - start_t)
            time.sleep(2.0)

            cur_url = (getattr(x_page, "url", "") or "").lower()

            # Check target progression elements
            code_field = x_page.locator('input.jf-code-input-field, input[autocomplete="one-time-code"], input[name="code"], input[name="verification_code"], input[data-testid="ocfEnterTextTextInput"]').first
            pass_field = x_page.locator('input[name="password"]').first
            dismiss_leave_signup_if_present(x_page, log_fn=self.log)
            ok_modal = x_page.locator('button[data-testid="confirmationSheetConfirm"]:visible, div[role="button"][data-testid="confirmationSheetConfirm"]:visible, button:text-is("OK"):visible, button:text-is("Ok"):visible, div[role="button"]:text-is("OK"):visible, div[role="button"]:text-is("Ok"):visible, span:text-is("OK"):visible, span:text-is("Ok"):visible').first

            # Progression elements detected
            if code_field.is_visible(timeout=200):
                self.log(f"[Security Notice] SMS verification code screen detected ({elapsed}s)! Face challenge passed.")
                return True
            if pass_field.is_visible(timeout=200):
                self.log(f"[Security Notice] Password entry screen detected ({elapsed}s)! Face challenge passed.")
                return True
            if ok_modal.is_visible(timeout=200):
                self.log(f"[Security Notice] SMS dispatch confirmation prompt detected ({elapsed}s)! Face challenge passed.")
                return True

            # Check if challenge elements still exist
            still_challenging = False
            try:
                if "face_liveness" in cur_url:
                    still_challenging = True
                elif face_btn.is_visible(timeout=200):
                    still_challenging = True
                elif dialog.is_visible(timeout=200):
                    d_txt = dialog.inner_text().lower()
                    if "confirm with face" in d_txt or "confirm you're a human" in d_txt:
                        still_challenging = True
                elif captcha_frame.is_visible(timeout=200):
                    still_challenging = True
            except Exception:
                pass

            # If challenge elements are gone and progression is reached or dialog closed:
            if not still_challenging:
                time.sleep(1.0)
                self.log(f"[Security Notice] Face verification cleared successfully after {elapsed}s! Resuming registration workflow...")
                return True

            if time.time() - last_log_t >= 15:
                last_log_t = time.time()
                self.log(f"Face challenge visible on screen. Waiting up to {max_wait_sec - elapsed}s more for you to complete it...")

        self.log(f"[Security Notice] Timed out waiting for face verification ({max_wait_sec}s).")
        return False

    def run(self):
        """
        Orchestrates account creation with dual-mode browser switching:
        1. Starts in INCOGNITO MODE first for pristine fingerprint isolation.
        2. If Incognito mode is blocked, flags an error, or stalls, automatically
           switches to NORMAL BROWSER MODE and retries for a successful creation.
        """
        self.status = "running"
        modes = ["incognito", "normal"] if self.incognito else ["normal"]
        last_error = None

        for mode in modes:
            if self.cancel_requested or os.path.exists("batch_creator.stop"):
                self.status = "cancelled"
                self.log("Registration cancelled by operator.")
                return None

            is_incognito = (mode == "incognito")
            self.current_browser_mode = mode
            self.log(f"=== Starting Account Provisioning for [{self.account_id}] in [{mode.upper()} MODE] ===")

            try:
                profile = self._execute_registration(incognito=is_incognito)
                if profile and self.status == "success":
                    self.log(f"SUCCESS: Account [{self.account_id}] successfully provisioned using [{mode.upper()} MODE]!")
                    return profile
            except Exception as e:
                last_error = e
                if self.cancel_requested or os.path.exists("batch_creator.stop"):
                    self.status = "cancelled"
                    self.log("Registration cancelled by operator.")
                    raise e

                if is_browser_closed_error(e):
                    self.status = "cancelled"
                    self.cancel_requested = True
                    self.log("Browser window was closed by user. Aborting registration without retrying.")
                    raise e

                err_lower = str(e).lower()
                if self.last_joinflow_error or "rejected email" in err_lower:
                    self.status = "failed"
                    self.error_message = str(e)
                    self.log(f"Email rejected by X JoinFlow ({e}); skipping same-alias browser-mode retry so a different email alias can be used.")
                    raise e

                if is_incognito:
                    self.status = "running"
                    self.error_message = None
                    self.log(f"[Browser Mode Switch] Incognito attempt encountered: {e}")
                    self.log(f"[Browser Mode Switch] Switching browser to NORMAL MODE for [{self.account_id}] and retrying...")
                    self.safe_sleep(2.5)
                    continue
                else:
                    self.status = "failed"
                    self.error_message = str(e)
                    self.log(f"Registration Error (Normal mode): {e}")
                    raise e

        if last_error:
            self.status = "failed"
            self.error_message = str(last_error)
            raise last_error

    def _attach_telemetry_listeners(self, x_page, x_context=None):
        """Attaches console, pageerror, and X/JoinFlow network telemetry listeners to both CDP and non-CDP contexts."""
        def _on_console(msg):
            if msg.type == "error":
                self.log(f"[Browser Console ERROR]: {msg.text}")

        x_page.on("console", _on_console)
        x_page.on("pageerror", lambda err: self.log(f"[Browser PageError]: {err}"))

        def _on_response(res):
            u = res.url
            status = res.status
            is_jf_action = "jf.x.com/onboarding/web/actions/" in u
            is_x_api = any(k in u for k in ["/1.1/onboarding/", "/i/api/", "prelude", "flow/viewer"])
            if not (is_jf_action or is_x_api or status >= 400):
                return
            if status < 400 and u.split("?")[0].endswith((".js", ".css", ".png", ".jpg", ".svg", ".woff2", ".ico")):
                return

            self.log(f"[Net {status}]: {u.split('?')[0]}")
            if is_jf_action:
                try:
                    raw_body = res.body()
                    jf_err = parse_joinflow_response_error(raw_body)
                    if jf_err:
                        self.last_joinflow_error = jf_err
                        self.log(f"[JoinFlow Rejection]: {jf_err}")
                except Exception:
                    pass
            elif status in [400, 401, 403, 429] or "task.json" in u:
                try:
                    t = res.text()
                    if len(t) > 300:
                        t = t[:300] + "..."
                    self.log(f"  -> Body: {t}")
                except Exception:
                    pass

        target_emitter = x_context if x_context is not None else x_page
        target_emitter.on("response", _on_response)

    def _execute_registration(self, incognito=True):
        self.last_joinflow_error = None
        self.reached_code_screen = False
        mode_label = "INCOGNITO" if incognito else "NORMAL"
        user_data_dir = os.path.abspath(f"./user_data/{self.account_id}")
        self.user_data_dir = user_data_dir
        if os.path.exists(user_data_dir) and not os.path.exists(os.path.join(user_data_dir, "state.json")):
            shutil.rmtree(user_data_dir, ignore_errors=True)
        os.makedirs(user_data_dir, exist_ok=True)
        
        if self.strategy == "direct":
            self.log(f"Starting Direct Email Registration for [{self.account_id}] ({mode_label} Browser)...")
            self.log(f"Target Email: {self.alias_email}")
        elif self.strategy in ("discord", "unify", "unify_x"):
            self.log(f"Starting Discord Unify-X Registration for [{self.account_id}] ({mode_label} Browser)...")
            self.log("Mailbox will be dynamically requested from Discord Unify-X bot.")
        else:
            self.log(f"Starting Email Alias Registration for [{self.account_id}] ({mode_label} Browser)...")
            self.log(f"Target Alias: {self.alias_email} (Base: {self.base_email})")
        self.log(f"Profile Blueprint: Name='{self.creds['name']}', Handle='@{self.creds['username']}'")
        
        # 0. Resolve browser engine with rotation & cooldown check
        chosen_eng = (self.browser_engine or "chrome").lower().strip()
        resolved_browser = chosen_eng
        should_rotate = (
            chosen_eng in ["auto", "rotate", "auto_rotate"]
            or (self.strategy in ("discord", "unify", "unify_x") and getattr(self, "auto_rotate_browser", False))
            or getattr(self, "_explicit_auto_rotate", False)
        )
        if should_rotate:
            try:
                import browser_cooldown_manager
                best_eng, is_ready, rem_sec, rot_msg = browser_cooldown_manager.get_next_available_engine(
                    preferred=self.browser_engine,
                    cooldown_minutes=self.cooldown_minutes
                )
                self.log(f"[BrowserRotation] {rot_msg}")
                resolved_browser = best_eng
                self.browser_engine = best_eng
            except Exception as be:
                self.log(f"Browser cooldown note: {be}")

        import importlib
        import browser_manager
        importlib.reload(browser_manager)
        browser_manager.setup_display_env()

        is_ff = (self.browser_engine or "").lower().strip() in ["firefox", "camoufox", "webkit", "safari_mobile"]
        if is_ff:
            import playwright.sync_api
            pw_factory = playwright.sync_api.sync_playwright
        else:
            import patchright.sync_api
            pw_factory = patchright.sync_api.sync_playwright

        with pw_factory() as p:
            x_context = None
            hero_context = None
            discord_client = None
            d_ctx = None
            d_page = None
            try:
                # 1. Setup Display & Hardware GPU Xauthority (identical to Multi-Account Batch setup)
                browser_manager.setup_display_env()

                # 1b. Launch Discord session to acquire fresh Outlook mailbox from Unify - X channel
                if self.strategy in ("discord", "unify", "unify_x"):
                    self.log("[Discord Unify-X] Connecting to Discord session to obtain fresh Outlook mailbox...")
                    from discord_mailbox_client import DiscordMailboxClient, DISCORD_CHANNEL_URL
                    target_channel = self.discord_channel_url or DISCORD_CHANNEL_URL
                    discord_client = DiscordMailboxClient(channel_url=target_channel)
                    d_ctx, d_page = discord_client.launch_session(p, headless=False, log_fn=self.log)
                    if not discord_client.ensure_logged_in(d_page, timeout_sec=120, log_fn=self.log):
                        raise RuntimeError("Discord session not logged in. Please authenticate in the opened Discord window.")
                    outlook_mail = discord_client.request_outlook_email(d_page, max_wait_sec=60, log_fn=self.log)
                    if not outlook_mail:
                        raise RuntimeError("Failed to obtain Outlook mailbox from Unify - X bot in Discord.")
                    self.alias_email = outlook_mail
                    self.base_email = outlook_mail
                    self.creds["email"] = outlook_mail
                    self.log(f"[Discord Unify-X] Acquired Outlook mailbox: {self.alias_email}")

                is_chrome = (self.browser_engine or "chrome").lower().strip() in ["chrome", "google-chrome"]
                if self.use_cdp and is_chrome:
                    self.log(f"Browser Engine: Native Google Chrome via CDP (localhost:9222) in [{mode_label} MODE] on display {os.environ.get('DISPLAY')} (No automation flags)")
                    stop_cdp_chrome(port=9222, log_fn=self.log)
                    self.chrome_proc = ensure_cdp_chrome_running(port=9222, user_data_dir=user_data_dir, incognito=incognito, log_fn=self.log)
                    browser = p.chromium.connect_over_cdp("http://127.0.0.1:9222")
                    self.browser = browser
                    x_context = browser.contexts[0]
                    self.context = x_context
                    try:
                        # Ensure no leftover login credentials exist from prior accounts
                        cookies = x_context.cookies(["https://x.com", "https://twitter.com"])
                        if any(c.get("name") in ["auth_token", "twid", "kdt"] for c in cookies):
                            self.log("Notice: Prior login session detected in browser. Clearing auth cookies for fresh creation...")
                            x_context.clear_cookies()
                    except Exception: pass
                    try:
                        for orig in ["https://x.com", "https://jf.x.com", "https://twitter.com"]:
                            try: x_context.grant_permissions(["camera", "microphone"], origin=orig)
                            except Exception: pass
                        x_context.grant_permissions(["camera", "microphone"])
                    except Exception: pass
                    # Consistent Linux desktop environment alignment
                    x_context.add_init_script("""
                        try {
                            if (navigator.webdriver !== undefined) {
                                Object.defineProperty(Object.getPrototypeOf(navigator), 'webdriver', { get: () => undefined });
                            }
                        } catch(e) {}
                    """)
                    x_page = x_context.pages[0] if x_context.pages else x_context.new_page()
                    self.page = x_page
                    self._attach_telemetry_listeners(x_page, x_context)
                    try:
                        browser_manager.raise_browser_window("chrome")
                    except Exception:
                        pass
                else:
                    import browser_manager
                    if not hasattr(browser_manager, "launch_browser_context"):
                        import importlib
                        browser_manager = importlib.reload(browser_manager)
                    self.log(f"Browser Engine: {self.browser_engine.upper()} (Incognito: {incognito}) on display {os.environ.get('DISPLAY')}")
                    x_context, resolved_eng = browser_manager.launch_browser_context(
                        playwright_instance=p,
                        engine=self.browser_engine,
                        incognito=incognito,
                        user_data_dir=user_data_dir,
                        headless=False,
                        permissions=["camera", "microphone"],
                        log_fn=self.log
                    )
                    resolved_browser = resolved_eng
                    self.context = x_context
                    try:
                        for orig in ["https://x.com", "https://jf.x.com", "https://twitter.com"]:
                            try: x_context.grant_permissions(["camera", "microphone"], origin=orig)
                            except Exception: pass
                        x_context.grant_permissions(["camera", "microphone"])
                    except Exception: pass
                    x_page = x_context.pages[0] if x_context.pages else x_context.new_page()
                    self.page = x_page
                    self._attach_telemetry_listeners(x_page, x_context)
                    try:
                        browser_manager.raise_browser_window("chrome")
                    except Exception:
                        pass
                
                # 2. Warm up guest session on x.com to ensure guest token (gt) and bot management cookies exist
                try:
                    cookies = x_context.cookies(["https://x.com", "https://twitter.com"])
                    if any(c.get("name") in ["auth_token", "twid", "kdt"] for c in cookies):
                        self.log("Clearing prior account login session to ensure clean guest registration...")
                        x_context.clear_cookies()
                        cookies = []
                    has_gt = any(c.get("name") == "gt" for c in cookies)
                    if not has_gt:
                        self.log("Warming up guest session on https://x.com...")
                        x_page.goto("https://x.com", wait_until="domcontentloaded", timeout=75000)
                        time.sleep(3.0)
                        if "/home" in getattr(x_page, "url", ""):
                            self.log("Notice: Redirected to /home from cached state. Resetting to guest mode...")
                            x_context.clear_cookies()
                            x_page.goto("https://x.com", wait_until="domcontentloaded", timeout=75000)
                            time.sleep(2.0)
                except Exception as we:
                    self.log(f"Notice: Warmup navigation: {we}")

                # 3. Navigate to X signup flow
                self.log("Navigating to https://x.com/i/flow/signup...")
                x_page.goto("https://x.com/i/flow/signup", wait_until="domcontentloaded", timeout=75000)
                time.sleep(3.0)
                
                # Dismiss cookie banner upfront if present so it doesn't trigger reloads or intercept clicks later
                try:
                    cookie_btn = x_page.locator('button:text-is("Accept all cookies"):visible, button:text-is("Refuse non-essential cookies"):visible, div[role="button"]:text-is("Accept all cookies"):visible').first
                    if cookie_btn.is_visible(timeout=3000):
                        self.log("Dismissing cookie banner upfront...")
                        cookie_btn.click(force=True)
                        time.sleep(1.0)
                except Exception: pass
                
                # Check for dialog visibility
                dialog = x_page.locator('div[role="dialog"]').first
                try:
                    dialog.wait_for(state="visible", timeout=30000)
                except Exception:
                    self.log("Notice: Waiting for JoinFlow dialog...")
                    
                # 4. Wait for JoinFlow modal to settle and detect stage (up to 75s with periodic telemetry)
                self.log("Detecting active JoinFlow stage (monitoring for up to 75s)...")
                stage = None
                for poll in range(75):
                    self.check_cancelled()
                    dialog = x_page.locator('div[role="dialog"]').first
                    try:
                        if x_page.is_closed():
                            raise RuntimeError("Browser window was closed by user.")
                        if dialog.is_visible():
                            dialog_text = dialog.inner_text().lower()
                        else:
                            dialog_text = x_page.inner_text("body").lower()
                    except Exception as de:
                        if is_browser_closed_error(de):
                            raise RuntimeError("Browser window was closed by user.")
                        dialog_text = ""
                    scope = dialog if dialog.is_visible() else x_page
                    landing_email_input = scope.locator('#jf-input-username_or_email:visible, input[name="username_or_email"]:visible').first
                    phone_input = scope.locator('#jf-phone-input-phone, input[name="phone"], input[type="tel"]').first
                    phone_btn = scope.locator('button:has-text("Continue with phone"), div[role="button"]:has-text("Continue with phone"), a:has-text("Continue with phone")').first
                    face_btn = scope.locator('button:has-text("Confirm with Face"), div[role="button"]:has-text("Confirm with Face")').first
                    code_inp = scope.locator('input[name="code"], input[name="verfication_code"], input[autocomplete="one-time-code"]').first
                    email_inp = scope.locator('input[name="email"]:visible, input[type="email"]:visible').first
                    name_field = scope.locator('input[name="name"]:visible, input[autocomplete="name"]:visible').first
                    create_acc_btn = scope.locator('button:has-text("Create account"), div[role="button"]:has-text("Create account"), a:has-text("Create account"), button:has-text("Sign up with phone or email")').first
                    use_email_btn = scope.locator('button:has-text("Use email instead"), span:has-text("Use email instead"), a:has-text("Use email instead"), div[role="button"]:has-text("Use email instead")').first

                    if "confirm with face" in dialog_text or "confirm you're a human" in dialog_text or face_btn.is_visible():
                        stage = "face_challenge"
                        break
                    elif "verification code" in dialog_text or "we sent you a code" in dialog_text or code_inp.is_visible():
                        stage = "code_entry"
                        break
                    elif landing_email_input.is_visible():
                        stage = "landing_email_entry"
                        break
                    elif name_field.is_visible() or email_inp.is_visible() or use_email_btn.is_visible():
                        stage = "email_entry"
                        break
                    elif create_acc_btn.is_visible():
                        stage = "landing_choice"
                        break
                    elif "enter your phone number" in dialog_text or phone_input.is_visible():
                        stage = "phone_entry"
                        break
                    elif phone_btn.is_visible():
                        stage = "landing_choice"
                        break

                    if (poll + 1) % 15 == 0:
                        self.log(f"Waiting for JoinFlow stage detection ({poll+1}/75s)... url: {x_page.url}")
                    self.safe_sleep(1.0)

                self.log(f"Active JoinFlow Stage detected: [{stage}]")
                screenshot_stage = f"email_signup_{self.account_id}_stage_{stage}.png"
                try:
                    x_page.screenshot(path=screenshot_stage)
                    self.last_screenshot = screenshot_stage
                except Exception as sc_err:
                    if is_browser_closed_error(sc_err):
                        raise RuntimeError("Browser window was closed by user.")

                if not stage:
                    raise RuntimeError(f"JoinFlow failed to resolve an active stage after 75s on {x_page.url}. Halting.")

                # Handle Face Challenge if present (prelude challenge)
                face_btn = dialog.locator('button:has-text("Confirm with Face"), div[role="button"]:has-text("Confirm with Face")').first
                if stage == "face_challenge" or face_btn.is_visible(timeout=1000) or ("face_liveness" in (getattr(x_page, "url", "") or "").lower()):
                    if not self.handle_face_verification(x_page, dialog):
                        raise RuntimeError("Camera initialization or verification failed during facial liveness challenge. Halting registration workflow.")
                    time.sleep(2.0)
                    dialog = x_page.locator('div[role="dialog"]').first
                    scope = dialog if dialog.is_visible() else x_page

                # Handle Email Registration Flow
                if stage in ["landing_email_entry", "landing_choice", "email_entry"] or not self.use_herosms_fallback:
                    dialog = x_page.locator('div[role="dialog"]').first
                    scope = dialog if dialog.is_visible() else x_page

                    # Path A: 'See what's happening' landing screen with 'Email or username' input
                    landing_inp = scope.locator('#jf-input-username_or_email:visible, input[name="username_or_email"]:visible').first
                    if landing_inp.is_visible(timeout=2000):
                        self.log(f"Entering target email alias: '{self.alias_email}' into landing input...")
                        human_click(x_page, landing_inp)
                        human_type(landing_inp, self.alias_email)
                        time.sleep(0.8)

                        self.log("Submitting email alias to proceed to registration...")
                        landing_inp.press("Enter")
                        time.sleep(1.0)

                        continue_submit = scope.locator('div:text-is("Continue"):visible, p:text-is("Continue"):visible, button:text-is("Continue"):visible').last
                        if continue_submit.is_visible(timeout=1500):
                            try:
                                human_click(x_page, continue_submit)
                            except Exception:
                                continue_submit.click(force=True)

                        # Wait for JoinFlow transition to settle (up to 35s for Castle.io token + begin_login)
                        self.log("Waiting for Twitter JoinFlow to process email and transition...")
                        code_selector = 'input.jf-code-input-field, input[autocomplete="one-time-code"], input[name="code"], input[name="verfication_code"], input[name="verification_code"], input[data-testid="ocfEnterTextTextInput"], input[aria-label*="verification code" i], input[aria-label*="security code" i], input[placeholder*="code" i]'
                        
                        transitioned_to_code = False
                        for t_poll in range(35):
                            self.check_cancelled()
                            dialog = x_page.locator('div[role="dialog"]').first
                            scope = dialog if dialog.is_visible() else x_page

                            # Check 0: Did JoinFlow begin_login already return an explicit rejection payload?
                            if self.last_joinflow_error:
                                err_txt = self.last_joinflow_error
                                if self.use_herosms_fallback and "different method" in err_txt.lower():
                                    phone_opt = scope.locator('button:has-text("Continue with phone"):visible, div[role="button"]:has-text("Continue with phone"):visible').first
                                    if phone_opt.is_visible(timeout=1000):
                                        self.log(f"JoinFlow refused email ({err_txt}). Switching to 'Continue with phone' for HeroSMS...")
                                        self.last_joinflow_error = None
                                        try:
                                            human_click(x_page, phone_opt)
                                        except Exception:
                                            phone_opt.click(force=True)
                                        time.sleep(2.0)
                                        break
                                raise RuntimeError(f"X JoinFlow rejected email '{self.alias_email}': {err_txt}")

                            # Check 1: Did Twitter transition directly to verification code screen?
                            code_elem = scope.locator(code_selector).first
                            try:
                                if code_elem.is_visible(timeout=500):
                                    self.log("Twitter JoinFlow transitioned directly to verification code screen!")
                                    transitioned_to_code = True
                                    break
                            except Exception: pass

                            # Check 2: Did Twitter transition to the registration form (Name / DOB)?
                            name_elem = scope.locator('input[name="name"]:visible, input[autocomplete="name"]:visible').first
                            try:
                                if name_elem.is_visible(timeout=500):
                                    self.log("Twitter JoinFlow transitioned to account profile registration form.")
                                    break
                            except Exception: pass

                            # Check 3: Did Twitter explicitly display a phone number requirement?
                            phone_elem = scope.locator('#jf-phone-input-phone:visible, input[name="phone"]:visible').first
                            try:
                                if phone_elem.is_visible(timeout=500):
                                    self.log("Twitter JoinFlow requested a phone number.")
                                    break
                            except Exception: pass

                            # Check 4: Only re-click Continue if not actively spinning (Continue text still visible)
                            if (t_poll + 1) % 6 == 0:
                                retry_landing = scope.locator('#jf-input-username_or_email:visible, input[name="username_or_email"]:visible').first
                                retry_cont = scope.locator('div:text-is("Continue"):visible, p:text-is("Continue"):visible, button:text-is("Continue"):visible').last
                                try:
                                    if retry_landing.is_visible(timeout=500) and retry_cont.is_visible(timeout=500):
                                        is_disabled = (retry_cont.get_attribute("aria-disabled") == "true" or retry_cont.get_attribute("disabled") is not None)
                                        if not is_disabled:
                                            self.log(f"Page still on landing input ({t_poll+1}/25s). Re-triggering Continue submit...")
                                            try: human_click(x_page, retry_cont)
                                            except Exception: retry_cont.click(force=True)
                                except Exception: pass

                            self.safe_sleep(1.0)

                        dialog = x_page.locator('div[role="dialog"]').first
                        scope = dialog if dialog.is_visible() else x_page

                    if not transitioned_to_code:
                        # Path B: Classic landing with 'Create account' button
                        classic_create = scope.locator('button:has-text("Create account"):visible, div[role="button"]:has-text("Create account"):visible, a:has-text("Create account"):visible, button:has-text("Sign up with phone or email"):visible').first
                        if classic_create.is_visible(timeout=1500):
                            self.log("Clicking 'Create account' to open registration form...")
                            try:
                                human_click(x_page, classic_create)
                            except Exception:
                                classic_create.click(force=True)
                            time.sleep(2.5)
                            dialog = x_page.locator('div[role="dialog"]').first
                            scope = dialog if dialog.is_visible() else x_page

                        # Check if 'Use email instead' option is present (if Twitter defaulted to phone field on the form)
                        use_email_toggle = scope.locator('button:has-text("Use email instead"):visible, span:has-text("Use email instead"):visible, a:has-text("Use email instead"):visible, div[role="button"]:has-text("Use email instead"):visible').first
                        if use_email_toggle.is_visible(timeout=3000):
                            self.log("Found 'Use email instead' toggle. Switching to Email registration form...")
                            try:
                                human_click(x_page, use_email_toggle)
                            except Exception:
                                use_email_toggle.click(force=True)
                            time.sleep(1.5)
                            dialog = x_page.locator('div[role="dialog"]').first
                            scope = dialog if dialog.is_visible() else x_page

                        # Enter Profile Name if prompted
                        name_field = scope.locator('input[name="name"]:visible, input[autocomplete="name"]:visible').first
                        if name_field.is_visible(timeout=2500):
                            self.log(f"Entering profile name: '{self.creds['name']}'...")
                            human_click(x_page, name_field)
                            human_type(name_field, self.creds["name"])
                            time.sleep(0.5)

                        # Enter Email Alias if email field is prompted on the form
                        email_field = scope.locator('input[name="email"]:visible, input[type="email"]:visible, input[autocomplete="email"]:visible').first
                        if email_field.is_visible(timeout=2500):
                            cur_val = ""
                            try: cur_val = email_field.input_value()
                            except Exception: pass
                            if not cur_val:
                                self.log(f"Entering target email alias: '{self.alias_email}'...")
                                human_click(x_page, email_field)
                                human_type(email_field, self.alias_email)
                                time.sleep(0.8)

                        # Fill Date of Birth if present on initial step
                        try:
                            fill_birthday_if_present(x_page, self.creds, log_fn=self.log, timeout=3000)
                        except Exception: pass

                        # Submit initial registration details (Click Next)
                        submit_reg = scope.locator('button:has(p:has-text("Next")):visible, div[role="button"]:has(p:has-text("Next")):visible, button[type="submit"]:has-text("Next"):visible, button:has-text("Next"):visible, div[role="button"]:has-text("Next"):visible, button:has(p:has-text("Continue")):visible, div[role="button"]:has(p:has-text("Continue")):visible, button:has-text("Continue"):visible, div:text-is("Next"):visible, p:text-is("Next"):visible').first
                        if submit_reg.is_visible(timeout=3000):
                            self.log("Submitting email registration details to Twitter JoinFlow...")
                            human_click(x_page, submit_reg)
                            time.sleep(3.0)

                        # Handle 'Customize your experience' / Next button if shown
                        dismiss_cookie_banner_if_present(x_page, log_fn=self.log)
                        dismiss_leave_signup_if_present(x_page, log_fn=self.log)
                        handle_connect_friends_if_present(x_page, log_fn=self.log)

                        next_step = x_page.locator('button:has-text("Next"):visible, div[role="button"]:has-text("Next"):visible, button:has-text("Sign up"):visible, div[role="button"]:has-text("Sign up"):visible').first
                        if next_step.is_visible(timeout=2500):
                            self.log("Clicking Next / Sign up on customization screen...")
                            human_click(x_page, next_step)
                            time.sleep(2.5)

                        # Handle 'Create your account' final confirmation (Sign up button)
                        signup_final = x_page.locator('button:has-text("Sign up"):visible, div[role="button"]:has-text("Sign up"):visible, button[data-testid="ocfSignupButton"]:visible').first
                        if signup_final.is_visible(timeout=2500):
                            self.log("Clicking 'Sign up' on review screen to dispatch verification code...")
                            human_click(x_page, signup_final)
                            time.sleep(2.5)

                        # Handle confirmation modal (OK) if shown
                        ok_modal = x_page.locator('button[data-testid="confirmationSheetConfirm"]:visible, div[role="button"][data-testid="confirmationSheetConfirm"]:visible, button:text-is("OK"):visible, button:text-is("Ok"):visible, div[role="button"]:text-is("OK"):visible, div[role="button"]:text-is("Ok"):visible').first
                        if ok_modal.is_visible(timeout=2500):
                            self.log("Confirming email verification dispatch modal (OK)...")
                            human_click(x_page, ok_modal)
                            time.sleep(2.0)

                # Check phone entry screen (ONLY as fallback if hero is enabled and email was refused)
                dialog = x_page.locator('div[role="dialog"]').first
                scope = dialog if dialog.is_visible() else x_page
                phone_input = scope.locator('#jf-phone-input-phone:visible, input[name="phone"]:visible, input[type="tel"]:visible').first
                dialog_text = scope.inner_text().lower() if hasattr(scope, "inner_text") else ""
                code_elem = scope.locator('input.jf-code-input-field, input[autocomplete="one-time-code"], input[name="code"], input[name="verfication_code"], input[data-testid="ocfEnterTextTextInput"]').first

                is_already_code = False
                try: is_already_code = code_elem.is_visible(timeout=500)
                except Exception: pass

                if not is_already_code and (stage == "phone_entry" or "enter your phone number" in dialog_text or phone_input.is_visible(timeout=2000)) and self.use_herosms_fallback:
                    self.log("Twitter JoinFlow requested phone verification. Engaging HeroSMS autonomous phone rental...")
                    hero = HeroSMSClient(min_wait_secs=15, max_wait_secs=180)
                    
                    cleanup_profile_locks("./user_data/herosms_session")
                    hero_context = p.chromium.launch_persistent_context(
                        user_data_dir="./user_data/herosms_session",
                        headless=True
                    )
                    hero_page = hero_context.pages[0] if hero_context.pages else hero_context.new_page()
                    
                    phone_allocated = None
                    sms_retrieved = None
                    for p_try in range(4):
                        self.log(f"HeroSMS: Requesting fresh US number (attempt {p_try+1}/4)...")
                        try:
                            phone_allocated = hero.request_phone_number(hero_page, log_fn=self.log)
                        except Exception as ne:
                            self.log(f"HeroSMS allocation note: {ne}")
                            time.sleep(3.0)
                            continue
                            
                        if not phone_allocated:
                            continue
                            
                        digits = re.sub(r'\D', '', phone_allocated)
                        us_phone_10 = digits[-10:] if len(digits) >= 10 else digits
                        self.log(f"Entering rented phone into Twitter: +1 {us_phone_10}...")
                        self.rented_phone = phone_allocated
                        
                        # Prepare phone input dialog reliably
                        dialog, phone_input = prepare_phone_input_dialog(x_page, log_fn=self.log)
                        ensure_country_is_us(x_page, log_fn=self.log)
                        safe_type_input(x_page, phone_input, us_phone_10)
                        time.sleep(1.0)
                        ensure_country_is_us(x_page, log_fn=self.log)
                        
                        # Double-check that phone was actually typed!
                        for type_retry in range(3):
                            ensure_country_is_us(x_page, log_fn=self.log)
                            cur_p = ""
                            try: cur_p = re.sub(r'\D', '', phone_input.input_value())
                            except Exception: pass
                            if cur_p == us_phone_10 or us_phone_10 in cur_p:
                                break
                            self.log(f"Notice: Phone input was not verified ('{cur_p}'). Retyping {us_phone_10}...")
                            safe_type_input(x_page, phone_input, us_phone_10)
                            time.sleep(1.0)
                            ensure_country_is_us(x_page, log_fn=self.log)
                        
                        # Submit phone
                        self.log(f"Submitting phone +1 {us_phone_10} to Twitter JoinFlow...")
                        submit_phone_registration(x_page, phone_input, log_fn=self.log)
                        time.sleep(2.0)
                        
                        # Wait for transition from phone entry screen (spinner to settle, up to 20s)
                        phone_accepted = False
                        for p_wait in range(20):
                            time.sleep(1.0)
                            cur_url = (getattr(x_page, "url", "") or "").lower()
                            dialog = x_page.locator('div[role="dialog"]').first
                            dialog_text = dialog.inner_text().lower() if dialog.is_visible() else ""

                            # Check rejection
                            rejection_phrases = [
                                "sorry, something is not right",
                                "please try using a different method",
                                "we couldn't send you a text message",
                                "please enter a valid phone number",
                                "unsupported phone number",
                                "this phone number has already been used",
                                "phone number already in use"
                            ]
                            if any(phrase in dialog_text for phrase in rejection_phrases):
                                self.log(f"[Notice] Phone +1 {us_phone_10} flagged by Twitter. Requesting replacement...")
                                hero.cancel_rental(hero_page, getattr(hero, "current_rental_id", None), log_fn=self.log)
                                phone_allocated = None
                                break

                            # Check Face Liveness Challenge triggered after phone submission!
                            face_btn = x_page.locator('button:has-text("Confirm with Face"), div[role="button"]:has-text("Confirm with Face")').first
                            if "face_liveness" in cur_url or "confirm with face" in dialog_text or "confirm you're a human" in dialog_text or face_btn.is_visible(timeout=500):
                                if not self.handle_face_verification(x_page, dialog):
                                    raise RuntimeError("Camera initialization or verification failed during facial liveness challenge after phone submission. Halting registration workflow.")
                                time.sleep(2.0)
                                # After biometric verification clears, Twitter often redirects back to phone submission (#/s/signup_phone)
                                cur_url = (getattr(x_page, "url", "") or "").lower()
                                phone_field = x_page.locator('#jf-phone-input-phone, input[name="phone"], input[type="tel"]').first
                                if phone_field.is_visible(timeout=2000):
                                    val = ""
                                    try: val = phone_field.input_value()
                                    except Exception: pass
                                    if not val or len(val.strip()) < 7:
                                        self.log(f"Re-entering rented phone +1 {us_phone_10} after biometric clearance...")
                                        try:
                                            phone_field.click()
                                            phone_field.fill(us_phone_10)
                                        except Exception: pass
                                        time.sleep(1.0)
                                    self.log("Clicking Continue on phone registration after biometric clearance...")
                                    submit_phone_registration(x_page, phone_field, log_fn=self.log)
                                    time.sleep(2.0)

                                # Check if confirmation sheet (OK) appeared
                                dismiss_leave_signup_if_present(x_page, log_fn=self.log)
                                handle_connect_friends_if_present(x_page, log_fn=self.log)
                                ok_modal = x_page.locator('button[data-testid="confirmationSheetConfirm"]:visible, div[role="button"][data-testid="confirmationSheetConfirm"]:visible, button:text-is("OK"):visible, button:text-is("Ok"):visible, div[role="button"]:text-is("OK"):visible, div[role="button"]:text-is("Ok"):visible, span:text-is("OK"):visible, span:text-is("Ok"):visible').first
                                if ok_modal.is_visible(timeout=2500):
                                    self.log("Confirming Twitter phone verification dispatch modal (OK) after biometric clearance...")
                                    try: human_click(x_page, ok_modal)
                                    except Exception:
                                        try: ok_modal.click(force=True)
                                        except Exception: pass
                                    time.sleep(2.0)

                                code_target = x_page.locator('input.jf-code-input-field, input[autocomplete="one-time-code"], input[name="code"], input[name="verification_code"], input[data-testid="ocfEnterTextTextInput"]').first
                                if "verify_code" in cur_url or code_target.is_visible(timeout=2000):
                                    phone_accepted = True
                                    break

                            # Dismiss confirmation modal (OK)
                            dismiss_leave_signup_if_present(x_page, log_fn=self.log)
                            handle_connect_friends_if_present(x_page, log_fn=self.log)
                            ok_modal = x_page.locator('button[data-testid="confirmationSheetConfirm"]:visible, div[role="button"][data-testid="confirmationSheetConfirm"]:visible, button:text-is("OK"):visible, button:text-is("Ok"):visible, div[role="button"]:text-is("OK"):visible, div[role="button"]:text-is("Ok"):visible, span:text-is("OK"):visible, span:text-is("Ok"):visible').first
                            if ok_modal.is_visible(timeout=500):
                                self.log("Dismissing Twitter phone verification dispatch modal (OK)...")
                                try: human_click(x_page, ok_modal)
                                except Exception:
                                    try: ok_modal.click(force=True)
                                    except Exception: pass
                                time.sleep(2.0)
                                phone_accepted = True
                                break

                            # Handle Arkose Captcha if prompted
                            captcha_frame = x_page.locator('iframe[src*="arkoselabs"], iframe[title*="challenge" i], div:has-text("Authenticate your account")').first
                            if captcha_frame.is_visible(timeout=500):
                                self.log("[Security Check] Arkose Labs Captcha / Human verification challenge detected.")
                                if not self.handle_face_verification(x_page, dialog, max_wait_sec=180):
                                    raise RuntimeError(f"Human verification challenge timed out for account [{self.account_id}]. Halting.")
                                time.sleep(2.0)

                            # Check if verification code screen already reached
                            code_target = x_page.locator('input.jf-code-input-field, input[autocomplete="one-time-code"], input[name="code"], input[name="verification_code"], input[data-testid="ocfEnterTextTextInput"]').first
                            if "verify_code" in cur_url or code_target.is_visible(timeout=500):
                                phone_accepted = True
                                break

                            # If phone screen is still visible after 3s, 7s, 11s, 15s, re-submit!
                            if p_wait in (3, 7, 11, 15):
                                phone_field = x_page.locator('#jf-phone-input-phone, input[name="phone"], input[type="tel"]').first
                                if phone_field.is_visible(timeout=300):
                                    self.log(f"Phone screen still active after {p_wait+1}s; re-triggering Continue submit...")
                                    submit_phone_registration(x_page, phone_field, log_fn=self.log)

                        if not phone_allocated:
                            # Replaced/flagged phone, retry loop
                            time.sleep(2.0)
                            continue

                        # Check transition state before claiming acceptance
                        if not phone_accepted:
                            code_target = x_page.locator('input.jf-code-input-field, input[autocomplete="one-time-code"], input[name="code"], input[name="verification_code"], input[data-testid="ocfEnterTextTextInput"]').first
                            if code_target.is_visible(timeout=1500):
                                phone_accepted = True

                        if not phone_accepted:
                            self.log(f"Warning: Phone +1 {us_phone_10} submission did not transition to verification screen after 20s. Retrying...")
                            continue

                        self.log(f"Phone +1 {us_phone_10} accepted by registration system!")
                        self.log(f"SMS code dispatched to +1 {us_phone_10}! Advancing to verification code entry...")
                        break

                # 4.5 Detection of Verification Code Screen (Email or SMS)
                code_input = x_page.locator('input.jf-code-input-field, input[autocomplete="one-time-code"], input[name="code"], input[name="verfication_code"], input[name="verification_code"], input[data-testid="ocfEnterTextTextInput"], input[placeholder*="code" i], input[aria-label*="verification code" i], input[aria-label*="security code" i], input[maxlength="6"], input[maxlength="8"]').first
                
                is_code_screen = False
                for code_poll in range(35):
                    try:
                        if code_input.is_visible(timeout=500):
                            is_code_screen = True
                            break
                        # Dismiss intermediate confirmation dialog if present
                        dismiss_leave_signup_if_present(x_page, log_fn=self.log)
                        handle_connect_friends_if_present(x_page, log_fn=self.log)
                        ok_modal = x_page.locator('button[data-testid="confirmationSheetConfirm"]:visible, div[role="button"][data-testid="confirmationSheetConfirm"]:visible, button:text-is("OK"):visible, button:text-is("Ok"):visible, div[role="button"]:text-is("OK"):visible, div[role="button"]:text-is("Ok"):visible, span:text-is("OK"):visible, span:text-is("Ok"):visible').first
                        if ok_modal.is_visible(timeout=500):
                            self.log("Confirming phone verification dispatch modal (OK)...")
                            try: human_click(x_page, ok_modal)
                            except Exception: ok_modal.click(force=True)
                            time.sleep(1.5)
                        
                        # Check and fill birthday if prompted before verification code screen
                        try:
                            dismiss_cookie_banner_if_present(x_page, log_fn=self.log)
                            fill_birthday_if_present(x_page, self.creds, log_fn=self.log, timeout=1000)
                        except Exception: pass

                        # If phone input is still visible and phone was not yet accepted, re-trigger submit once
                        if self.use_herosms_fallback and getattr(self, "rented_phone", None) and not phone_accepted:
                            phone_field = x_page.locator('#jf-phone-input-phone, input[name="phone"], input[type="tel"]').first
                            if phone_field.is_visible(timeout=500):
                                val = ""
                                try: val = phone_field.input_value()
                                except Exception: pass
                                if not val and getattr(self, "rented_phone", None):
                                    phone_field.fill(str(self.rented_phone)[-10:])
                                    time.sleep(0.5)
                                self.log("Phone screen still active during code detection; re-triggering Continue submit...")
                                submit_phone_registration(x_page, phone_field, log_fn=self.log)
                                time.sleep(1.5)

                    except Exception: pass

                    # Face liveness challenge check explicitly separated from DOM try/except to prevent error swallowing
                    if hasattr(x_page, "is_closed") and x_page.is_closed():
                        break
                    cur_u = (getattr(x_page, "url", "") or "").lower()
                    try:
                        face_visible = x_page.locator('button:has-text("Confirm with Face")').first.is_visible(timeout=200)
                    except Exception:
                        face_visible = False
                    if "face_liveness" in cur_u or face_visible:
                        if not self.handle_face_verification(x_page, max_wait_sec=180):
                            raise RuntimeError("Operator face verification timed out during code detection. Halting registration workflow.")
                    time.sleep(1.0)
                
                if not is_code_screen and self.rented_phone:
                    # Final check before failing
                    try:
                        if code_input.is_visible(timeout=3000):
                            is_code_screen = True
                    except Exception: pass
                
                if not is_code_screen:
                    screenshot_err = f"email_signup_{self.account_id}_code_prompt_failed.png"
                    try:
                        x_page.screenshot(path=screenshot_err)
                        self.last_screenshot = screenshot_err
                    except Exception: pass
                    cur_url = getattr(x_page, "url", "unknown")
                    if self.last_joinflow_error:
                        err_msg = f"X JoinFlow rejected email '{self.alias_email}': {self.last_joinflow_error}"
                        self.log(f"ERROR: {err_msg} (Page URL: {cur_url})")
                        raise RuntimeError(err_msg)
                    self.log(f"ERROR: Verification code screen was not detected on Twitter JoinFlow within 35s. Page URL: {cur_url}")
                    raise RuntimeError("Verification code screen was not detected on Twitter JoinFlow within timeout.")

                if is_code_screen:
                    self.reached_code_screen = True
                    # Detect whether Twitter sent code to SMS or Email
                    if self.rented_phone:
                        self.code_type = "sms"
                        self.code_recipient = self.rented_phone
                        self.status_detail = f"Awaiting SMS verification code sent to {self.rented_phone} (HeroSMS)"
                        self.log(f"Verification code screen active! Twitter dispatched SMS code to {self.rented_phone} (HeroSMS).")
                    else:
                        self.code_type = "email"
                        self.code_recipient = self.alias_email
                        self.status_detail = f"Awaiting email verification code sent to {self.alias_email}"
                        if self.strategy == "direct":
                            self.log(f"Verification code screen active! Please enter the code sent to {self.alias_email}.")
                        else:
                            self.log(f"Verification code screen active! Please enter the code sent to {self.base_email} (Alias: {self.alias_email}).")
                    
                    self.status = "awaiting_code"
                    screenshot_code = f"email_signup_{self.account_id}_code_prompt.png"
                    try:
                        x_page.screenshot(path=screenshot_code)
                        self.last_screenshot = screenshot_code
                    except Exception: pass
                    
                    # Concurrently poll HeroSMS in parallel with interactive user queue from Streamlit
                    user_code = None
                    poll_start = time.time()
                    last_hero_reload = time.time()
                    last_progress_log = time.time()
                    resends_done = set()
                    phone_replacement_attempts = 0
                    active_rental_id = getattr(hero, "current_rental_id", None) if ('hero' in locals()) else None
                    code_already_typed = False
                    page_already_advanced = False

                    poll_timeout = getattr(self, "code_timeout", 600)
                    while time.time() - poll_start < poll_timeout:
                        elapsed = int(time.time() - poll_start)

                        # Periodic progress logging every 15s so logs and UI stay active
                        if time.time() - last_progress_log >= 15:
                            last_progress_log = time.time()
                            if self.code_type == "sms" and self.rented_phone:
                                self.log(f"HeroSMS: Actively polling for SMS verification code on +1 {self.rented_phone}... ({elapsed}s / {poll_timeout}s)")
                            elif self.strategy == "direct":
                                self.log(f"Awaiting verification code sent to {self.alias_email}... ({elapsed}s / {poll_timeout}s)")
                            else:
                                self.log(f"Awaiting email verification code sent to {self.base_email} (Alias: {self.alias_email})... ({elapsed}s / {poll_timeout}s)")

                        # 1. Check interactive user input queue from Streamlit
                        try:
                            user_code = self.code_queue.get_nowait()
                            if user_code:
                                self.log(f"Received verification code from interactive user input: {user_code}")
                                break
                        except queue.Empty: pass

                        # 2. Check browser DOM: Did the user manually type the code or has page already advanced?
                        try:
                            # A. Check if the page has already moved past the code screen (e.g. user typed code & clicked Next)
                            is_pwd_screen = x_page.locator('input[type="password"], input[name="password"]').first.is_visible(timeout=200)
                            is_bday_screen = (
                                x_page.locator('select#SELECTOR_1, select[aria-label*="Month" i], #jf-date-date_of_birth-year').first.is_visible(timeout=200)
                                or x_page.get_by_text("When's your birthday?").first.is_visible(timeout=200)
                                or x_page.get_by_text("Date of birth").first.is_visible(timeout=200)
                            )
                            is_home_screen = x_page.locator('nav[aria-label="Primary"], a[aria-label="X"], a[aria-label="Twitter"]').first.is_visible(timeout=200)
                            if is_pwd_screen or is_bday_screen or is_home_screen:
                                self.log("Detected browser has already advanced past verification code screen! Resuming onboarding flow...")
                                user_code = "ALREADY_COMPLETED"
                                page_already_advanced = True
                                break

                            # B. Check if user typed code directly into input box on page
                            c_inp = x_page.locator('input.jf-code-input-field, input[autocomplete="one-time-code"], input[name="code"], input[name="verfication_code"], input[name="verification_code"], input[data-testid="ocfEnterTextTextInput"], input[placeholder*="code" i]').first
                            if c_inp.is_visible(timeout=200):
                                val = (c_inp.input_value() or "").strip()
                                digits_val = re.sub(r'\D', '', val)
                                if len(digits_val) >= 6:
                                    self.log(f"Detected 6-digit code manually typed directly into browser: {digits_val}")
                                    user_code = digits_val
                                    code_already_typed = True
                                    break
                            else:
                                # Check multiple PIN boxes
                                code_boxes = x_page.locator('input.jf-code-input-field, input[autocomplete="one-time-code"], input[name="code"], input[maxlength="1"]').all()
                                vis_boxes = [b for b in code_boxes if b.is_visible()]
                                if len(vis_boxes) >= 6:
                                    typed_chars = "".join([b.input_value() or "" for b in vis_boxes]).strip()
                                    if len(re.sub(r'\D', '', typed_chars)) >= 6:
                                        self.log(f"Detected code manually typed into PIN boxes: {typed_chars}")
                                        user_code = typed_chars
                                        code_already_typed = True
                                        break
                        except Exception:
                            pass

                        # 3a. Check Discord Unify-X for Outlook verification code autonomously
                        if self.strategy in ("discord", "unify", "unify_x") and discord_client and d_page and not user_code:
                            try:
                                if elapsed % 6 == 0:
                                    self.log(f"Discord Unify-X: Polling channel for verification code dispatched to '{self.alias_email}'...")
                                auto_code = discord_client.wait_for_verification_code(d_page, target_email=self.alias_email, timeout_sec=5, log_fn=self.log)
                                if auto_code and len(re.sub(r'\D', '', auto_code)) >= 6:
                                    self.log(f"Discord Unify-X: Autonomous extraction succeeded! Intercepted code: {auto_code}!")
                                    user_code = auto_code
                                    break
                            except Exception as d_err:
                                self.log(f"Discord code polling note: {d_err}")

                        # 3. Check IMAP for email verification code autonomously
                        if self.code_type == "email" and not user_code:
                            try:
                                import multi_email_manager
                                import imap_code_extractor
                                vault = multi_email_manager.load_master_vault()
                                resolved_master = multi_email_manager.resolve_master_for_alias(self.alias_email, vault, fallback_master=self.base_email)
                                master_email_addr = resolved_master or self.base_email
                                master_info = vault.get(master_email_addr, {}) if master_email_addr else {}
                                app_pass = master_info.get("password", "")

                                if master_email_addr and app_pass:
                                    if elapsed % 15 == 0:
                                        self.log(f"IMAP: Checking master inbox '{master_email_addr}' for code sent to '{self.alias_email}'...")
                                    e_code = imap_code_extractor.fetch_twitter_verification_code(
                                        master_email=master_email_addr,
                                        app_password=app_pass,
                                        target_alias=self.alias_email,
                                        imap_server=master_info.get("imap_server", "imap.gmail.com"),
                                        imap_port=master_info.get("imap_port", 993),
                                        timeout_seconds=8,
                                        poll_interval=2,
                                        log_fn=self.log
                                    )
                                    if e_code:
                                        self.log(f"IMAP: Autonomous extraction succeeded! Intercepted code: {e_code} from {master_email_addr}")
                                        user_code = e_code
                                        break
                                elif not app_pass:
                                    if elapsed % 30 == 0:
                                        self.log(f"IMAP Notice: No App Password saved for '{master_email_addr}' in vault. Auto-OTP unavailable until saved.")
                            except Exception as imap_err:
                                if elapsed % 30 == 0:
                                    self.log(f"IMAP check note: {imap_err}")

                        # 3. Check HeroSMS autonomously if SMS was dispatched
                        if self.code_type == "sms" and self.rented_phone and 'hero' in locals() and 'hero_page' in locals():
                            try:
                                h_code = hero.check_code_once(hero_page, self.rented_phone, log_fn=self.log)
                                if h_code:
                                    self.log(f"HeroSMS: Intercepted verification code autonomously: {h_code}!")
                                    user_code = h_code
                                    break
                            except Exception: pass

                            # Mid-cycle resends after 35s and 65s if code has not arrived yet
                            active_rental_id = getattr(hero, "current_rental_id", None)
                            if elapsed >= 35 and 1 not in resends_done and active_rental_id:
                                resends_done.add(1)
                                hero.resend_sms(hero_page, active_rental_id, log_fn=self.log)
                                try:
                                    resend_btn = x_page.locator('button:has-text("Send again"):visible, a:has-text("Send again"):visible, span:has-text("Send again"):visible, div[role="button"]:has-text("Send again"):visible, button:has-text("Didn\'t receive code"):visible, span:has-text("Didn\'t receive code"):visible, button:has-text("Resend"):visible, span:has-text("Resend"):visible').first
                                    if resend_btn.is_visible(timeout=1000):
                                        self.log("Triggering 'Send again' on Twitter interface...")
                                        try: human_click(x_page, resend_btn)
                                        except Exception: resend_btn.click(force=True)
                                except Exception: pass

                            elif elapsed >= 65 and 2 not in resends_done and active_rental_id:
                                resends_done.add(2)
                                hero.resend_sms(hero_page, active_rental_id, log_fn=self.log)
                                try:
                                    resend_btn = x_page.locator('button:has-text("Send again"):visible, a:has-text("Send again"):visible, span:has-text("Send again"):visible, div[role="button"]:has-text("Send again"):visible, button:has-text("Didn\'t receive code"):visible, span:has-text("Didn\'t receive code"):visible, button:has-text("Resend"):visible, span:has-text("Resend"):visible').first
                                    if resend_btn.is_visible(timeout=1000):
                                        self.log("Triggering 'Send again' on Twitter interface (attempt 2)...")
                                        try: human_click(x_page, resend_btn)
                                        except Exception: resend_btn.click(force=True)
                                except Exception: pass

                            # Fallback replacement number after 85s if code never delivered
                            if elapsed >= 85 and phone_replacement_attempts < 2 and active_rental_id:
                                phone_replacement_attempts += 1
                                self.log(f"[Notice] Code delivery timeout on +1 {self.rented_phone} after {elapsed}s. Attempting fresh replacement line from HeroSMS (Attempt {phone_replacement_attempts}/2)...")
                                try:
                                    hero.cancel_rental(hero_page, active_rental_id, log_fn=self.log)
                                except Exception: pass
                                
                                back_btn = x_page.locator('button[aria-label="Back"]:visible, div[aria-label="Back"]:visible, button[data-testid="app-bar-back"]:visible, div[data-testid="app-bar-back"]:visible, div[role="button"][aria-label="Back"]:visible').first
                                if back_btn.is_visible(timeout=2000):
                                    try:
                                        self.log("Navigating back to phone number entry screen for replacement attempt...")
                                        human_click(x_page, back_btn)
                                        time.sleep(2.5)
                                        
                                        # Rent fresh phone
                                        new_phone = hero.request_phone_number(hero_page, log_fn=self.log)
                                        if new_phone:
                                            digits = re.sub(r'\D', '', new_phone)
                                            us_phone_10 = digits[-10:] if len(digits) >= 10 else digits
                                            self.log(f"Entering replacement phone into Twitter: +1 {us_phone_10}...")
                                            self.rented_phone = new_phone
                                            self.code_recipient = new_phone
                                            
                                            dialog, phone_input = prepare_phone_input_dialog(x_page, log_fn=self.log)
                                            human_click(x_page, phone_input)
                                            time.sleep(0.2)
                                            phone_input.press("Control+A")
                                            phone_input.press("Backspace")
                                            time.sleep(0.3)
                                            human_type(phone_input, us_phone_10)
                                            time.sleep(random.uniform(0.8, 1.2))
                                            
                                            submit_phone_registration(x_page, phone_input, log_fn=self.log)
                                            time.sleep(2.0)
                                                
                                            # Reset polling timer for replacement number
                                            poll_start = time.time()
                                            resends_done.clear()
                                            active_rental_id = getattr(hero, "current_rental_id", None)
                                            self.status_detail = f"Awaiting SMS verification code sent to replacement +1 {new_phone} (HeroSMS)"
                                            self.log(f"Now actively polling replacement line +1 {new_phone}...")
                                            continue
                                    except Exception as rep_err:
                                        self.log(f"Phone replacement note: {rep_err}")

                            # Refresh HeroSMS tab every 25s so dashboard cards update
                            if time.time() - last_hero_reload > 25:
                                last_hero_reload = time.time()
                                try:
                                    hero_page.reload(wait_until="domcontentloaded", timeout=10000)
                                except Exception: pass

                        if self.cancel_requested:
                            break
                        time.sleep(2.0)
                        
                    if not user_code or self.cancel_requested:
                        # Auto-cancel HeroSMS rental on timeout or cancellation so slot is released & balance refunded
                        if self.code_type == "sms" and 'hero' in locals() and 'hero_page' in locals():
                            try:
                                hero.cancel_rental(hero_page, getattr(hero, "current_rental_id", None), log_fn=self.log)
                            except Exception: pass

                        if self.cancel_requested:
                            raise RuntimeError("Registration was cancelled by user.")
                        raise TimeoutError(f"Timed out waiting for verification code entry ({int(poll_timeout/60)}-minute limit exceeded).")
                        
                    self.status = "completing"
                    if page_already_advanced:
                        self.log("Verification step already submitted and page advanced in browser. Proceeding directly to next step...")
                    else:
                        if not code_already_typed:
                            self.log(f"Injecting verification code: {user_code}...")
                            code_boxes = x_page.locator('input.jf-code-input-field, input[autocomplete="one-time-code"], input[name="code"], input[maxlength="1"]').all()
                            visible_boxes = [b for b in code_boxes if b.is_visible()]
                            if len(visible_boxes) >= 6:
                                self.log(f"Detected {len(visible_boxes)} individual PIN boxes. Entering digits sequentially...")
                                clean_digits = re.sub(r'\D', '', str(user_code))
                                for idx, digit in enumerate(clean_digits[:len(visible_boxes)]):
                                    try:
                                        visible_boxes[idx].click()
                                        visible_boxes[idx].fill(digit)
                                        time.sleep(0.1)
                                    except Exception: pass
                            else:
                                code_input = x_page.locator('input.jf-code-input-field, input[autocomplete="one-time-code"], input[name="code"], input[name="verfication_code"], input[name="verification_code"], input[data-testid="ocfEnterTextTextInput"], input[placeholder*="code" i]').first
                                if code_input.is_visible(timeout=5000):
                                    human_click(x_page, code_input)
                                    human_type(code_input, user_code)
                                    time.sleep(1.0)
                        else:
                            self.log("Code already manually entered in browser input. Submitting form...")
                        
                        code_submit = x_page.locator('button:text-is("Continue"):visible, div:text-is("Continue"):visible, p:text-is("Continue"):visible, button:has-text("Next"):visible, div:has-text("Next"):visible, button:has-text("Verify"):visible, button[type="submit"]:visible').last
                        if code_submit.is_visible(timeout=3000):
                            try: human_click(x_page, code_submit)
                            except Exception: code_submit.click(force=True)
                        time.sleep(3.0)

                    # Resilient check: handle "Something went wrong. Please try again." or lingering active Continue button
                    for submit_retry in range(3):
                        if page_already_advanced:
                            break
                        # Stop retrying immediately if code input is gone or we navigated to birthday/next screen!
                        has_code_still = False
                        try:
                            has_code_still = code_input.is_visible(timeout=500)
                        except Exception:
                            pass

                        has_bday = False
                        try:
                            has_bday = (
                                x_page.locator('select, #jf-date-date_of_birth-year, #SELECTOR_3, input[name="name"]').first.is_visible(timeout=500)
                                or x_page.get_by_text("When's your birthday?").first.is_visible(timeout=500)
                                or x_page.get_by_text("Date of birth").first.is_visible(timeout=500)
                            )
                        except Exception:
                            pass

                        if not has_code_still or has_bday:
                            break

                        has_err = False
                        try:
                            has_err = (
                                x_page.get_by_text("Something went wrong").first.is_visible(timeout=500)
                                or x_page.get_by_text("Please try again").first.is_visible(timeout=500)
                                or x_page.get_by_text("Incorrect code").first.is_visible(timeout=500)
                            )
                        except Exception:
                            pass

                        if has_err:
                            self.log(f"Notice: Verification code submission retry {submit_retry+1}/3 (clicking Continue again)...")
                            time.sleep(2.0)
                            if code_submit.is_visible(timeout=2000):
                                human_click(x_page, code_submit)
                            time.sleep(3.0)
                        else:
                            break

                # 4.6 Check and fill adult birthday IMMEDIATELY if prompted after verification!
                dismiss_cookie_banner_if_present(x_page, log_fn=self.log)
                dismiss_leave_signup_if_present(x_page, log_fn=self.log)
                handle_connect_friends_if_present(x_page, log_fn=self.log)
                try:
                    fill_birthday_if_present(x_page, self.creds, log_fn=self.log, timeout=3000)
                except Exception as bde:
                    self.log(f"Notice: Birthday check: {bde}")

                # Handle Name / Email entry if prompted after verification or on JoinFlow form
                name_inp = x_page.locator('input[name="name"], input[autocomplete="name"]').first
                if name_inp.is_visible(timeout=2000):
                    self.log(f"Entering profile name: '{self.creds['name']}'...")
                    human_click(x_page, name_inp)
                    human_type(name_inp, self.creds["name"])
                    time.sleep(0.5)

                post_email_inp = x_page.locator('input[name="email"], input[type="email"]').first
                if post_email_inp.is_visible(timeout=2000):
                    self.log(f"Entering target email alias: {self.alias_email}...")
                    human_click(x_page, post_email_inp)
                    human_type(post_email_inp, self.alias_email)
                    time.sleep(0.5)
                    step_btn = x_page.locator('button[type="submit"]:has-text("Next"):visible, button:has-text("Next"):visible, button:has-text("Continue"):visible').first
                    if step_btn.is_visible(timeout=2000):
                        human_click(x_page, step_btn)
                        time.sleep(3.0)

                # Check birthday and connect friends right here if prompted
                dismiss_cookie_banner_if_present(x_page, log_fn=self.log)
                dismiss_leave_signup_if_present(x_page, log_fn=self.log)
                handle_connect_friends_if_present(x_page, log_fn=self.log)
                try:
                    fill_birthday_if_present(x_page, self.creds, log_fn=self.log, timeout=2000)
                except Exception as bde:
                    self.log(f"Notice: Birthday check: {bde}")

                # 4.7 Patiently orchestrate all post-verification setup and onboarding stages:
                # - Birthday ('When's your birthday?')
                # - 'Set up your account' popup modal (Name, Username, Password)
                # - Consent & Review Settings ('Keeping your trust' / 'Review your current settings')
                # - Post-Signup Onboarding (Interests, Suggested, Bio, Avatar, Notifications)
                self.log("Orchestrating post-verification account setup & onboarding pipeline...")
                self.creds["bio"] = self.bio
                self.creds["website"] = self.website
                handle_full_post_sms_flow(x_page, x_context, self.creds, log_fn=self.log, max_wait_sec=180)
                time.sleep(2.0)

                # 8.5. Ensure Session Finalization on Home Feed
                # Crucial: Twitter only finalizes the full session cookies when the user enters /home
                if "/home" not in x_page.url:
                    has_auth = False
                    try:
                        for c in x_context.cookies():
                            if c.get("name") in ["auth_token", "twid", "ct0"]:
                                has_auth = True
                                break
                    except Exception: pass
                    
                    if has_auth:
                        self.log("Finalizing onboarding: navigating to https://x.com/home...")
                        try:
                            x_page.goto("https://x.com/home", wait_until="domcontentloaded", timeout=25000)
                            time.sleep(3.0)
                        except Exception as e:
                            self.log(f"Navigation to home note: {e}")
                    else:
                        self.log("Registration pipeline complete. Verifying session state...")

                # Confirm authenticated state and verified user handle on screen
                confirmed_user = None
                for _ in range(8):
                    try:
                        switcher = x_page.locator('[data-testid="SideNav_AccountSwitcher_Button"]').first
                        if switcher.is_visible(timeout=1500):
                            confirmed_user = switcher.inner_text().replace('\n', ' ')
                            self.log(f"Verified authenticated profile on screen: {confirmed_user}")
                            m_handle = re.search(r'@([a-zA-Z0-9_]+)', confirmed_user)
                            if m_handle:
                                real_handle = m_handle.group(1).strip()
                                self.log(f"Extracted confirmed Twitter handle from session: @{real_handle}")
                                self.creds["username"] = real_handle
                            break
                    except Exception:
                        pass
                    time.sleep(1.0)

                # 9. Extract Final Session Tokens (auth_token, ct0) IMMEDIATELY after reaching authenticated state
                self.log("Extracting verified authentication tokens (auth_token, ct0)...")
                auth_token_val = None
                ct0_val = None
                raw_cookies = []

                for poll_attempt in range(12):
                    try:
                        raw_cookies = x_context.cookies()
                        if not any(c.get("name") == "auth_token" for c in raw_cookies):
                            try:
                                raw_cookies.extend(x_context.cookies(["https://x.com", "https://twitter.com"]))
                            except Exception: pass
                    except Exception:
                        raw_cookies = []

                    for c in raw_cookies:
                        c_name = c.get("name")
                        c_val = c.get("value")
                        c_domain = c.get("domain", "")
                        if c_name == "auth_token" and c_val:
                            if not auth_token_val or ".x.com" in c_domain:
                                auth_token_val = c_val
                        elif c_name == "ct0" and c_val:
                            if not ct0_val or ".x.com" in c_domain:
                                ct0_val = c_val

                    if auth_token_val:
                        break

                    try:
                        cdp = x_context.new_cdp_session(x_page)
                        all_cookies = cdp.send("Network.getCookies", {"urls": ["https://x.com", "https://twitter.com"]})
                        cdp_list = all_cookies.get("cookies", [])
                        if cdp_list and not any(c.get("name") == "auth_token" for c in raw_cookies):
                            raw_cookies = cdp_list
                        for c in cdp_list:
                            if c.get("name") == "auth_token" and c.get("value"):
                                auth_token_val = c.get("value")
                            elif c.get("name") == "ct0" and c.get("value"):
                                ct0_val = c.get("value")
                    except Exception: pass

                    if auth_token_val:
                        break
                    time.sleep(1.5)

                if not auth_token_val:
                    if self.status == "awaiting_code":
                        self.log("Session paused at Verification Code step.")
                        return None
                    else:
                        raise RuntimeError(f"Registration flow did not establish a session: auth_token missing from cookies.")

                self.log(f"SUCCESS: Extracted verified auth_token: {auth_token_val[:8]}... (ct0: {ct0_val[:8] if ct0_val else 'Pending'}...)")

                # 10. Persist authenticated session state into the account's user_data directory IMMEDIATELY
                try:
                    os.makedirs(user_data_dir, exist_ok=True)
                    state_file = os.path.join(user_data_dir, "state.json")
                    if not any(c.get("name") == "auth_token" for c in raw_cookies):
                        exp = int(time.time()) + 31536000
                        raw_cookies = list(raw_cookies) + [
                            {"name": "auth_token", "value": auth_token_val, "domain": ".x.com", "path": "/", "secure": True, "expires": exp},
                            {"name": "auth_token", "value": auth_token_val, "domain": ".twitter.com", "path": "/", "secure": True, "expires": exp},
                        ]
                        if ct0_val:
                            raw_cookies.extend([
                                {"name": "ct0", "value": ct0_val, "domain": ".x.com", "path": "/", "secure": True, "expires": exp},
                                {"name": "ct0", "value": ct0_val, "domain": ".twitter.com", "path": "/", "secure": True, "expires": exp},
                            ])
                    with open(state_file, "w") as sf:
                        json.dump({"cookies": raw_cookies, "origins": []}, sf, indent=2)
                    self.log(f"Saved authenticated browser state into {state_file}")
                except Exception as se:
                    self.log(f"State persistence note: {se}")

                # 10.5 Directly inject session cookies into Chromium storage on disk
                try:
                    from import_account import inject_auth_token_cookie
                    inject_auth_token_cookie(user_data_dir, auth_token_val)
                    self.log(f"Injected verified auth_token directly into Chromium persistent storage for [{self.account_id}].")
                except Exception as ie:
                    self.log(f"Chromium cookie storage note: {ie}")

                # 11. Register Profile in profiles.json IMMEDIATELY
                new_profile = {
                    "id": self.account_id,
                    "user_data_dir": user_data_dir,
                    "username": self.creds["username"],
                    "password": self.creds["password"],
                    "email": self.alias_email,
                    "base_email": self.base_email,
                    "phone": self.rented_phone or "",
                    "display_name": self.creds.get("name", ""),
                    "bio": self.bio or "",
                    "website": self.website or "",
                    "auth_token": auth_token_val,
                    "ct0": ct0_val or "",
                    "auth_token_added": True,
                    "status": "Active"
                }

                profiles = []
                if os.path.exists("profiles.json"):
                    try:
                        with open("profiles.json", "r") as pf:
                            profiles = json.load(pf)
                    except Exception: pass

                existing_idx = next((i for i, p in enumerate(profiles) if p["id"] == self.account_id), None)
                if existing_idx is not None:
                    profiles[existing_idx] = new_profile
                else:
                    profiles.append(new_profile)

                with open("profiles.json", "w") as pf:
                    json.dump(profiles, pf, indent=4)
                self.log(f"SUCCESS: Account [{self.account_id}] (@{self.creds['username']}) successfully registered in profiles.json!")

                try:
                    from activity_logger import log_activity
                    log_activity(
                        action=f"Created & Registered profile (@{self.creds['username']})",
                        account=self.account_id,
                        status="Success",
                        details=f"Email: {self.alias_email} | Phone: {self.rented_phone or 'N/A'}"
                    )
                except Exception: pass

                # 12. Optional Post-Registration Tasks (Customizations & Community Joins in isolated try/except)
                if self.creds.get("name") or self.bio or self.website or self.custom_avatar:
                    try:
                        self.log("Applying profile customization (Name, Bio, Website, Avatar)...")
                        update_twitter_profile(
                            page=x_page,
                            display_name=self.creds.get("name"),
                            bio=self.bio,
                            website=self.website,
                            avatar_path=self.custom_avatar,
                            log_fn=self.log
                        )
                    except Exception as pe:
                        self.log(f"Profile customization note: {pe}")
                    time.sleep(2.5)

                try:
                    self.log("Configuring Chat / Direct Messages to 'Everyone'...")
                    enable_chat_messages(page=x_page, log_fn=self.log)
                except Exception as dme:
                    self.log(f"Chat settings note: {dme}")
                time.sleep(2.0)

                if not getattr(self, "skip_chat_passcode", False):
                    try:
                        self.log("Setting up Chat Passcode (PIN 2004)...")
                        setup_chat_passcode(page=x_page, passcode="2004", log_fn=self.log)
                    except Exception as pce:
                        self.log(f"Chat passcode note: {pce}")
                    time.sleep(2.0)
                else:
                    self.log(f"[Discord Creation] Skipping Chat PIN / Passcode setup for [{self.account_id}] as requested.")
                time.sleep(1.0)

                joined_comms = {}
                try:
                    self.log("Joining target booster communities (Free Trade & Nude Trades) in browser...")
                    joined_comms = join_target_communities_in_browser(x_page, self.account_id, log_fn=self.log)
                except Exception as ce:
                    self.log(f"Community joining note: {ce}")

                screenshot_final = f"email_signup_{self.account_id}_final.png"
                try:
                    x_page.screenshot(path=screenshot_final, timeout=5000)
                    self.last_screenshot = screenshot_final
                except Exception:
                    pass

                existing_idx = next((i for i, p in enumerate(profiles) if p["id"] == self.account_id), None)
                if existing_idx is not None:
                    profiles[existing_idx] = new_profile
                else:
                    profiles.append(new_profile)

                with open("profiles.json", "w") as pf:
                    json.dump(profiles, pf, indent=4)
                    
                # 12. Seed Default Communities
                cache_file = "communities_cache.json"
                cache_data = {}
                if os.path.exists(cache_file):
                    try:
                        with open(cache_file, "r") as cf:
                            cache_data = json.load(cf)
                    except Exception: pass
                default_seeded = {
                    "Free Trade (18+)": {"url": "/i/communities/1944294809918685272", "members": 402000},
                    "Nude Trades (18+)": {"url": "/i/communities/1806977501140570599", "members": 343600}
                }
                cache_data[self.account_id] = joined_comms if joined_comms else default_seeded
                with open(cache_file, "w") as cf:
                    json.dump(cache_data, cf, indent=4)
                    
                # 13. Auto-sync new profile into any created scheduled jobs
                try:
                    import queue_syncer
                    synced_cnt = queue_syncer.sync_accounts_to_queued_jobs()
                    self.log(f"Auto-synced new profile [{self.account_id}] into scheduled queue jobs (Total synced accounts: {synced_cnt}).")
                except Exception as sync_e:
                    self.log(f"Note: Auto-syncing to queue encountered: {sync_e}")
                    
                if discord_client and d_page:
                    try:
                        discord_client.complete_and_wipe(d_page, log_fn=self.log)
                    except Exception: pass

                try:
                    import browser_cooldown_manager
                    browser_cooldown_manager.record_engine_used(resolved_browser, account_id=self.account_id)
                except Exception: pass

                self.result_profile = new_profile
                self.status = "success"
                if self.strategy in ("discord", "unify", "unify_x"):
                    self.log(f"SUCCESS: Account [{self.account_id}] (@{self.creds['username']}) successfully created via Discord Unify-X Outlook!")
                else:
                    self.log(f"SUCCESS: Account [{self.account_id}] (@{self.creds['username']}) successfully created via email alias & HeroSMS!")
                return new_profile
                
            except Exception as e:
                self.error_message = str(e)
                self.log(f"Registration Error ({mode_label} mode): {e}")
                raise e
            finally:
                self.log("Closing browser and releasing resources...")
                self.page = None
                self.context = None
                if x_context:
                    try:
                        for page in list(x_context.pages):
                            try: page.close()
                            except Exception: pass
                    except Exception: pass
                    try: x_context.close()
                    except Exception: pass

                if getattr(self, "browser", None):
                    try:
                        cdp_session = self.browser.new_browser_cdp_session()
                        cdp_session.send("Browser.close")
                    except Exception: pass
                    try: self.browser.close()
                    except Exception: pass
                    self.browser = None

                if hero_context:
                    try:
                        for page in list(hero_context.pages):
                            try: page.close()
                            except Exception: pass
                    except Exception: pass
                    try: hero_context.close()
                    except Exception: pass

                if self.use_cdp:
                    try:
                        stop_cdp_chrome(proc=getattr(self, "chrome_proc", None), port=9222, log_fn=self.log)
                    except Exception as ce:
                        self.log(f"Cleanup note (stop_cdp_chrome): {ce}")



                if discord_client:
                    try:
                        discord_client.close()
                    except Exception: pass
                elif d_ctx:
                    try:
                        d_ctx.close()
                    except Exception: pass

                terminate_chrome_processes(user_data_dir=user_data_dir, log_fn=self.log)
                terminate_chrome_processes(user_data_dir=os.path.expanduser('~/.config/google-chrome-cdp'), log_fn=self.log)
                terminate_chrome_processes(user_data_dir="./user_data/herosms_session", log_fn=self.log)
                terminate_chrome_processes(user_data_dir="./user_data/discord_session", log_fn=self.log)
                import browser_manager
                browser_manager.cleanup_profile_locks(user_data_dir)
                browser_manager.cleanup_profile_locks("./user_data/discord_session")

                # Auto-sync to Oracle VM if successfully created
                if getattr(self, "status", None) == "success" and getattr(self, "result_profile", None):
                    try:
                        import oracle_syncer
                        self.log(f"Triggering background sync to Oracle VM for [{self.account_id}]...")
                        oracle_syncer.sync_account_in_background(self.account_id, self.result_profile, log_fn=self.log)
                    except Exception as o_err:
                        self.log(f"Notice: Oracle VM sync: {o_err}")

def run_cli_interactive():
    """Runs interactive email alias registration from CLI."""
    print("=== X / Twitter Email Alias Provisioner ===")
    base_email = input("Enter base Gmail [default: your_email@gmail.com]: ").strip() or "your_email@gmail.com"
    strategy = input("Choose alias strategy (plus/dot) [default: plus]: ").strip().lower() or "plus"
    
    session = EmailRegistrationSession(base_email=base_email, strategy=strategy)
    session.start_background()
    
    while session.status in ["running", "completing"]:
        time.sleep(2)
        if session.status == "awaiting_code":
            print(f"\n>>> VERIFICATION REQUIRED <<<")
            print(f"Code dispatched to: {session.alias_email} (Inbox: {session.base_email})")
            code = input("Enter the 6-digit verification code: ").strip()
            session.provide_verification_code(code)
            break
            
    if session.thread:
        session.thread.join(timeout=180)
        
    print("\nSession finished with status:", session.status)
    if session.result_profile:
        print("Created Profile:", json.dumps(session.result_profile, indent=2))

if __name__ == "__main__":
    run_cli_interactive()
