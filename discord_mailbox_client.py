import os
import re
import time
import subprocess
from typing import Optional, Tuple
from playwright.sync_api import sync_playwright

DISCORD_CHANNEL_URL = os.getenv("DISCORD_CHANNEL_URL", "https://discord.com/channels/1500506251103043796/1569084494093361322")
DEFAULT_DISCORD_USER_DATA = "./user_data/discord_session"

class DiscordMailboxClient:
    """
    Automates fetching temporary Outlook verification mailboxes and 6-digit codes
    from the 'Unify - X' bot in Discord via a persistent browser session.
    """
    def __init__(self, channel_url=DISCORD_CHANNEL_URL, user_data_dir=DEFAULT_DISCORD_USER_DATA):
        self.channel_url = channel_url
        self.user_data_dir = os.path.abspath(user_data_dir)
        self.context = None
        self.page = None
        self.current_email = None
        self.last_check_now_t = 0

    def terminate_lingering_processes(self):
        """Terminates any orphaned Chrome/Edge processes holding this profile on Windows or Linux."""
        abs_dir = os.path.abspath(self.user_data_dir).lower()
        if os.name == "nt":
            try:
                import csv
                out = subprocess.check_output(
                    ['wmic', 'process', 'get', 'ProcessId,CommandLine', '/format:csv'],
                    text=True, timeout=5, stderr=subprocess.DEVNULL
                )
                reader = csv.reader([l for l in out.splitlines() if l.strip()])
                next(reader, None)
                for row in reader:
                    if len(row) >= 3:
                        cmd = row[1].lower()
                        pid_str = row[2].strip()
                        if abs_dir in cmd and pid_str.isdigit():
                            subprocess.run(['taskkill', '/F', '/T', '/PID', pid_str], capture_output=True, timeout=3)
            except Exception:
                pass
        else:
            try:
                subprocess.run(f"pkill -9 -f 'user-data-dir={abs_dir}'", shell=True, capture_output=True, timeout=5)
            except Exception:
                pass

    def cleanup_profile_locks(self):
        """Removes stale Chromium lock and singleton files that cause 'Opening in existing browser session'."""
        if not os.path.isdir(self.user_data_dir):
            return
        for root, dirs, files in os.walk(self.user_data_dir):
            for f in files:
                if f.lower() in ("lock", "lockfile", "singletonlock", "singletoncookie", "singletonsocket"):
                    try:
                        os.remove(os.path.join(root, f))
                    except Exception:
                        pass

    def launch_session(self, playwright_instance, headless=False, log_fn=print):
        """Launches persistent Chromium context for the Discord session with resilient anti-lock fallback."""
        os.makedirs(self.user_data_dir, exist_ok=True)
        self.terminate_lingering_processes()
        self.cleanup_profile_locks()
        log_fn(f"[DiscordClient] Launching Discord session (profile: {self.user_data_dir}, headless: {headless})...")
        
        args = [
            "--disable-blink-features=AutomationControlled",
            "--no-first-run",
            "--disable-infobars"
        ]

        launch_candidates = []
        if os.name == "nt":
            # On Windows: Bundled Chromium is completely isolated from running desktop Google Chrome
            launch_candidates.append({"desc": "Bundled Chromium (Isolated)", "kw": {"headless": headless, "args": args, "viewport": {"width": 1280, "height": 800}}})
            launch_candidates.append({"desc": "Chrome Channel", "kw": {"channel": "chrome", "headless": headless, "args": args, "viewport": {"width": 1280, "height": 800}}})
            launch_candidates.append({"desc": "Edge Channel", "kw": {"channel": "msedge", "headless": headless, "args": args, "viewport": {"width": 1280, "height": 800}}})
        else:
            linux_chrome = next((c for c in ["/usr/bin/google-chrome-stable", "/usr/bin/google-chrome"] if os.path.exists(c)), None)
            if linux_chrome:
                launch_candidates.append({"desc": "System Chrome", "kw": {"executable_path": linux_chrome, "headless": headless, "args": args, "viewport": {"width": 1280, "height": 800}}})
            launch_candidates.append({"desc": "Bundled Chromium", "kw": {"headless": headless, "args": args, "viewport": {"width": 1280, "height": 800}}})

        context = None
        last_error = None
        for cand in launch_candidates:
            for retry in range(2):
                try:
                    self.cleanup_profile_locks()
                    context = playwright_instance.chromium.launch_persistent_context(
                        user_data_dir=self.user_data_dir,
                        **cand["kw"]
                    )
                    if context:
                        break
                except Exception as le:
                    last_error = le
                    err_str = str(le)
                    self.terminate_lingering_processes()
                    self.cleanup_profile_locks()
                    if any(k in err_str for k in ["Opening in existing browser session", "already in use", "ProcessSingleton"]):
                        log_fn(f"[DiscordClient] {cand['desc']} busy/locked. Terminating lingering handles and retrying (attempt {retry+1})...")
                        time.sleep(1.5)
                        continue
                    else:
                        log_fn(f"[DiscordClient] {cand['desc']} launch notice: {le}")
                        break
            if context:
                break

        if not context:
            raise RuntimeError(f"Could not launch Discord session: {last_error}")

        page = context.pages[0] if context.pages else context.new_page()
        self.context = context
        self.page = page

        try:
            import browser_manager
            browser_manager.raise_browser_window("discord")
        except Exception:
            pass

        return context, page

    def ensure_logged_in(self, page=None, timeout_sec=300, log_fn=print) -> bool:
        """
        Navigates to Discord and verifies if the user is authenticated.
        If not logged in, pauses and prompts the user to log in once in the browser window.
        """
        target_page = page or self.page
        if not (self.channel_url or "").strip():
            raise RuntimeError("Discord Channel URL is not set. Enter your Unify - X channel URL (https://discord.com/channels/...) in the UI or set DISCORD_CHANNEL_URL.")
        log_fn(f"[DiscordClient] Checking Discord login state at {self.channel_url}...")
        target_page.goto(self.channel_url, wait_until="domcontentloaded", timeout=60000)
        time.sleep(3.0)

        # Check for login form or QR code
        start_t = time.time()
        last_log_t = start_t
        while time.time() - start_t < timeout_sec:
            cur_url = target_page.url.lower()
            
            # If on login or register screen
            is_login_page = ("login" in cur_url or "register" in cur_url or 
                             target_page.locator('input[name="email"], input[type="password"], div[class*="qrCode"]').first.is_visible(timeout=500))
            
            if not is_login_page and ("/channels/" in cur_url or "@me" in cur_url):
                log_fn("[DiscordClient] Authenticated Discord session confirmed!")
                return True

            if is_login_page:
                try:
                    target_page.bring_to_front()
                    subprocess.run(["wmctrl", "-a", "Chrome"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=1.0)
                except Exception: pass

                if time.time() - last_log_t >= 15:
                    last_log_t = time.time()
                    elapsed = int(time.time() - start_t)
                    log_fn(f"[DiscordClient] Please log in to your Discord account in the open browser window ({elapsed}s)...")

            time.sleep(2.0)

        log_fn("[DiscordClient] Timed out waiting for manual Discord login.")
        return False

    def request_outlook_email(self, page=None, max_wait_sec=60, log_fn=print) -> Optional[str]:
        """
        Navigates to the Unify - X channel, clicks the 'Get an email' button on the panel,
        and extracts the ephemeral Outlook email address.
        """
        target_page = page or self.page
        log_fn(f"[DiscordClient] Navigating to target channel: {self.channel_url}...")
        if self.channel_url not in target_page.url:
            target_page.goto(self.channel_url, wait_until="domcontentloaded", timeout=60000)
            time.sleep(3.0)

        # 1. Clear any prior active mailbox session by clicking 'Done' first if visible
        try:
            done_btn = target_page.locator('button:has-text("Done"), div[role="button"]:has-text("Done")').last
            if done_btn.is_visible(timeout=1200):
                log_fn("[DiscordClient] Prior active mailbox detected. Clicking 'Done' first to wipe it...")
                done_btn.click()
                time.sleep(2.0)
        except Exception: pass

        # Locate the button to request an email under the Unify - X panel
        log_fn("[DiscordClient] Searching for 'Get an email' button on the Unify - X panel...")
        btn_locators = [
            'button:has-text("Get an email")',
            'button:has-text("Get email")',
            'button:has-text("Get an email on the panel")',
            'button:has-text("Outlook")',
            'div[role="button"]:has-text("Get an email")'
        ]
        
        get_email_btn = None
        for loc in btn_locators:
            btn = target_page.locator(loc).last
            if btn.is_visible(timeout=1500):
                get_email_btn = btn
                break

        if not get_email_btn:
            # Fallback: look for button inside messages authored by Unify - X or containing verification
            btn = target_page.locator('main button:visible, [data-list-id="chat-messages"] button:visible').last
            if btn.is_visible(timeout=1500):
                get_email_btn = btn

        if not get_email_btn:
            log_fn("[DiscordClient] Error: Could not locate 'Get an email' button in the channel.")
            return None

        log_fn("[DiscordClient] Clicking 'Get an email' button...")
        get_email_btn.click()
        time.sleep(2.0)

        # Wait for the ephemeral message containing the Outlook email address
        log_fn("[DiscordClient] Waiting for Unify - X ephemeral response with Outlook email...")
        
        start_t = time.time()
        while time.time() - start_t < max_wait_sec:
            time.sleep(1.0)
            
            # Method A: Direct code block check (as rendered in Discord DOM)
            try:
                code_loc = target_page.locator('code:has-text("@outlook.com"), code:has-text("@hotmail.com"), code:has-text("@live.com")')
                cnt = code_loc.count()
                if cnt > 0:
                    found_email = code_loc.nth(cnt - 1).inner_text().strip()
                    if "@" in found_email:
                        self.current_email = found_email
                        log_fn(f"[DiscordClient] Successfully acquired Outlook mailbox (via code block): {found_email}")
                        return found_email
            except Exception: pass

            # Method B: Full page JS evaluate to scan text across all ephemeral layers safely
            try:
                emails = target_page.evaluate("""() => {
                    const text = document.body ? document.body.innerText : '';
                    const matches = text.match(/[a-zA-Z0-9_.+-]+@(?:outlook|hotmail|live)\\.com/gi);
                    return matches || [];
                }""")
                if emails:
                    chosen_email = emails[-1].strip()
                    self.current_email = chosen_email
                    log_fn(f"[DiscordClient] Successfully acquired Outlook mailbox: {chosen_email}")
                    return chosen_email
            except Exception: pass

        log_fn(f"[DiscordClient] Timed out waiting for Outlook email from Unify - X ({max_wait_sec}s).")
        return None

    def wait_for_verification_code(self, page=None, target_email=None, timeout_sec=240, log_fn=print) -> Optional[str]:
        """
        Monitors Discord chat for the verification code dispatched by X to the acquired Outlook mailbox.
        Extracts and returns the 6-digit code.
        """
        target_page = page or self.page
        email_to_watch = (target_email or self.current_email or "").strip().lower()
        log_fn(f"[DiscordClient] Monitoring Discord channel for 6-digit X verification code (target: {email_to_watch})...")

        start_t = time.time()
        last_log_t = start_t
        while time.time() - start_t < timeout_sec:
            time.sleep(2.0)
            elapsed = int(time.time() - start_t)

            # 1. Extract code via JS evaluate over full document body text
            try:
                extracted_code = target_page.evaluate("""(targetMail) => {
                    const text = document.body ? document.body.innerText : '';
                    if (!text) return null;

                    // A. Prioritize matching the exact code block tied to the target mailbox
                    if (targetMail) {
                        const targetPattern = new RegExp('(\\\\d{6})[\\\\s\\\\S]{0,100}' + targetMail.replace(/[-/\\\\^$*+?.()|[\\]{}]/g, '\\\\$&'), 'i');
                        const mTarget = text.match(targetPattern);
                        if (mTarget) return mTarget[1];

                        const postTargetPattern = new RegExp(targetMail.replace(/[-/\\\\^$*+?.()|[\\]{}]/g, '\\\\$&') + '[\\\\s\\\\S]{0,100}(\\\\d{6})', 'i');
                        const mPostTarget = text.match(postTargetPattern);
                        if (mPostTarget) return mPostTarget[1];
                    }

                    // B. Look for all "Your code arrived" or verification code context and take the newest (last)
                    const matches1 = [...text.matchAll(/(?:Your code arrived|verification code.*?|[«"']\\s*)(\\d{6})/gi)];
                    if (matches1.length > 0) {
                        return matches1[matches1.length - 1][1];
                    }

                    // C. Look for 6 digits near "Type it on X" and take the newest (last)
                    const matches2 = [...text.matchAll(/(\\d{6})[\\s\\S]{0,40}Type it on X/gi)];
                    if (matches2.length > 0) {
                        return matches2[matches2.length - 1][1];
                    }

                    return null;
                }""", email_to_watch)
                if extracted_code:
                    log_fn(f"[DiscordClient] Intercepted X verification code: {extracted_code}!")
                    return extracted_code
            except Exception: pass

            # 2. Every 20 seconds, click "Check now" button to prompt Unify - X to refresh the mailbox
            if time.time() - self.last_check_now_t >= 20:
                self.last_check_now_t = time.time()
                try:
                    check_now_btn = target_page.locator('button:has-text("Check now"), div:text-is("Check now")').last
                    if check_now_btn.is_visible(timeout=1000):
                        log_fn(f"[DiscordClient] Clicking 'Check now' button to prompt Unify - X for incoming email ({elapsed}s)...")
                        check_now_btn.click()
                        time.sleep(1.5)
                except Exception: pass

            if time.time() - last_log_t >= 15:
                last_log_t = time.time()
                log_fn(f"[DiscordClient] Still awaiting verification code from Unify - X ({elapsed}/{timeout_sec}s)...")

        log_fn(f"[DiscordClient] Timed out waiting for verification code ({timeout_sec}s).")
        return None

    def give_it_back(self, page=None, log_fn=print) -> bool:
        """
        Clicks the 'Give it back' button if X refuses the address or email is rejected.
        """
        target_page = page or self.page
        log_fn("[DiscordClient] Clicking 'Give it back' to return unusable mailbox...")
        try:
            back_btn = target_page.locator('button:has-text("Give it back"), div:text-is("Give it back")').last
            if back_btn.is_visible(timeout=2000):
                back_btn.click()
                time.sleep(1.5)
                log_fn("[DiscordClient] Mailbox returned successfully.")
                return True
        except Exception as e:
            log_fn(f"[DiscordClient] Notice clicking Give it back: {e}")
        return False

    def complete_and_wipe(self, page=None, log_fn=print) -> bool:
        """
        Clicks the 'Done' button on the Unify - X panel to wipe the used mailbox cleanly.
        """
        target_page = page or self.page
        log_fn("[DiscordClient] Clicking 'Done' button to wipe mailbox on Unify - X...")
        try:
            done_btn = target_page.locator('button:has-text("Done"), div:text-is("Done"), button.colorGreen_9OQtot').last
            if done_btn.is_visible(timeout=3000):
                done_btn.click()
                time.sleep(1.0)
                log_fn("[DiscordClient] Mailbox wiped and session finalized successfully.")
                return True
        except Exception as e:
            log_fn(f"[DiscordClient] Notice clicking Done: {e}")
        return False

    def close(self):
        """Closes the client context cleanly."""
        if self.context:
            try:
                self.context.close()
            except Exception:
                pass
            self.context = None
            self.page = None
