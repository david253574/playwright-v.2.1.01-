import os
import re
import json
import time
import random
import threading
from datetime import datetime, timedelta

STATUS_FILE = "batch_creator_status.json"

def poll_gmail_for_twitter_code(base_email, app_password, timeout_seconds=120, log_fn=print):
    """
    Connects to Gmail via IMAP SSL to autonomously retrieve the 6-digit Twitter verification code.
    Only runs if an App Password is provided.
    """
    import imaplib
    import email
    start_t = time.time()
    log_fn("IMAP: Polling Gmail for incoming Twitter verification email...")
    
    while time.time() - start_t < timeout_seconds:
        try:
            mail = imaplib.IMAP4_SSL("imap.gmail.com")
            mail.login(base_email.strip(), app_password.strip())
            mail.select("INBOX")
            
            # Search for unread emails from x.com or twitter.com
            status, messages = mail.search(None, '(UNSEEN)')
            if messages and messages[0]:
                for num in reversed(messages[0].split()):
                    status, data = mail.fetch(num, "(RFC822)")
                    msg = email.message_from_bytes(data[0][1])
                    sender = str(msg.get("From", "")).lower()
                    subject = str(msg.get("Subject", "")).lower()
                    
                    if "x.com" in sender or "twitter" in sender or "code" in subject or "confirmation" in subject:
                        body = ""
                        if msg.is_multipart():
                            for part in msg.walk():
                                if part.get_content_type() == "text/plain":
                                    body += part.get_payload(decode=True).decode(errors="ignore")
                        else:
                            body = msg.get_payload(decode=True).decode(errors="ignore")
                            
                        match = re.search(r'\b(\d{6})\b', body)
                        if match:
                            code = match.group(1)
                            log_fn(f"IMAP: Auto-extracted 6-digit confirmation code: {code}!")
                            try: mail.logout()
                            except Exception: pass
                            return code
            try: mail.logout()
            except Exception: pass
        except Exception as e:
            # Silent retry
            pass
        time.sleep(4)
    log_fn("IMAP: Timeout reached without detecting verification code.")
    return None

class BatchAccountRunner:
    _lock = threading.Lock()

    @classmethod
    def get_instance(cls):
        import sys
        with cls._lock:
            old_inst = getattr(sys, "_global_batch_account_runner", None)
            if old_inst is None or getattr(old_inst, "__class__", None) is not cls:
                new_inst = cls()
                if old_inst and hasattr(old_inst, "state"):
                    try:
                        with old_inst.state_lock:
                            new_inst.state = dict(old_inst.state)
                    except Exception:
                        pass
                sys._global_batch_account_runner = new_inst
            return sys._global_batch_account_runner

    def __init__(self):
        self.thread = None
        self.stop_requested = threading.Event()
        self.skip_cooldown_event = threading.Event()
        self.state_lock = threading.RLock()
        self.active_session = None
        self.state = self._load_persisted_state()
        self._save_state()

    def _default_state(self):
        return {
            "is_running": False,
            "method": "herosms",  # "herosms" or "email_alias"
            "base_email": "davidosili93@gmail.com",
            "strategy": "dot",
            "target_count": 0,
            "completed_count": 0,
            "failed_count": 0,
            "current_index": 0,
            "current_account_id": None,
            "current_alias": None,
            "current_phase": "idle",  # "idle", "creating", "awaiting_code", "cooldown", "completed", "stopped", "error"
            "status_message": "Ready to launch batch creation.",
            "code_type": "email",
            "code_recipient": "",
            "current_screenshot": None,
            "next_run_timestamp": None,
            "cooldown_seconds_total": 0,
            "created_accounts": [],
            "logs": [],
            "start_time": None,
            "end_time": None
        }

    def _load_persisted_state(self):
        if os.path.exists(STATUS_FILE):
            try:
                with open(STATUS_FILE, "r") as f:
                    data = json.load(f)
                    if data.get("is_running"):
                        data["is_running"] = False
                        data["current_phase"] = "stopped"
                        data["status_message"] = "Previous batch was interrupted."
                    return data
            except Exception:
                pass
        return self._default_state()

    def _save_state(self):
        try:
            with open(STATUS_FILE, "w") as f:
                json.dump(self.state, f, indent=4)
        except Exception:
            pass

    def log(self, msg):
        ts = time.strftime("%H:%M:%S")
        entry = f"[{ts}] {msg}"
        print(entry, flush=True)
        with self.state_lock:
            self.state["logs"].append(entry)
            if len(self.state["logs"]) > 250:
                self.state["logs"] = self.state["logs"][-250:]
            self._save_state()

    def get_status(self):
        with self.state_lock:
            now = time.time()
            next_t = self.state.get("next_run_timestamp")
            if next_t and self.state.get("current_phase") == "cooldown":
                rem = max(0, int(next_t - now))
                self.state["cooldown_seconds_remaining"] = rem
            else:
                self.state["cooldown_seconds_remaining"] = 0
                
            # If an active email registration session is waiting for a code, reflect it
            if self.active_session and self.state.get("current_phase") == "creating":
                if getattr(self.active_session, "status", None) == "awaiting_code":
                    self.state["current_phase"] = "awaiting_code"
                    self.state["code_type"] = getattr(self.active_session, "code_type", "email")
                    self.state["code_recipient"] = getattr(self.active_session, "code_recipient", self.state.get("current_alias"))
                    self.state["status_message"] = f"Verification code sent to {self.state['code_recipient']}! Enter code to finalize."
                    self._save_state()

            return dict(self.state)

    def is_active(self):
        thread_alive = self.thread is not None and self.thread.is_alive()
        return thread_alive or self.state.get("is_running", False)

    def submit_verification_code(self, code):
        """Passes the user-entered 6-digit code into the running session."""
        cleaned = str(code).strip()
        if not cleaned:
            return False, "Code cannot be empty."
            
        with self.state_lock:
            sess = self.active_session
            
        if sess and getattr(sess, "status", None) == "awaiting_code":
            self.log(f"Submitting interactive verification code: {cleaned}")
            sess.provide_verification_code(cleaned)
            with self.state_lock:
                self.state["current_phase"] = "creating"
                self.state["status_message"] = f"Code submitted! Finalizing registration for [{sess.account_id}]..."
                self._save_state()
            return True, "Verification code sent to browser engine."
        return False, "No active session is currently awaiting a verification code."

    def stop(self):
        self.log("Cancellation signal received. Halting batch runner...")
        self.stop_requested.set()
        try:
            with open("batch_creator.stop", "w") as f:
                f.write("stop")
        except Exception:
            pass
        if self.active_session:
            try: self.active_session.cancel()
            except Exception: pass

        curr_acc = self.state.get("current_account_id")
        if curr_acc:
            try:
                import subprocess
                abs_dir = os.path.abspath(f"./user_data/{curr_acc}")
                subprocess.run(f"pkill -9 -f '.*--user-data-dir={abs_dir}'", shell=True, capture_output=True, timeout=2)
            except Exception:
                pass
            
        with self.state_lock:
            self.state["is_running"] = False
            self.state["current_phase"] = "stopped"
            self.state["status_message"] = "Batch creation stopped by user."
            self.state["next_run_timestamp"] = None
            self._save_state()

    def reset_cooldown(self):
        """Immediately skips any active cooldown timer and resets all master mailboxes to READY."""
        self.skip_cooldown_event.set()
        with self.state_lock:
            self.state["next_run_timestamp"] = None
            self.state["cooldown_seconds_total"] = 0
            if self.state.get("current_phase") == "cooldown":
                if self.state.get("is_running"):
                    self.state["current_phase"] = "starting"
                    self.state["status_message"] = "Cooldown reset by user. Resuming creation immediately..."
                else:
                    self.state["current_phase"] = "idle"
                    self.state["status_message"] = "Cooldown reset by user. Ready to start."
            self._save_state()

        try:
            import multi_email_manager
            multi_email_manager.reset_all_master_cooldowns()
        except Exception:
            pass
        return True, "Cooldown successfully reset."

    def start_batch(self, count=3, base_interval_mins=60, jitter_mins=10,
                    method="herosms", base_email="davidosili93@gmail.com",
                    strategy="dot", use_female_vault=True,
                    website_url="https://t.me/rosykatekissx",
                    gmail_app_password="", rotate_vpn=False, max_retries=3, browser_engine="chrome",
                    incognito=True, **kwargs):
        if self.is_active():
            return False, "A batch creation run is already in progress."

        if method == "multi_alias_file":
            try:
                import multi_email_manager
                multi_sched = multi_email_manager.MultiMasterScheduler()
                summ = multi_sched.get_summary()
                if summ.get("total_pending", 0) == 0:
                    return False, "Cannot start batch: The Multi-Master Alias Queue has 0 pending aliases. Please upload or import your aliases file first."
            except Exception as e:
                return False, f"Scheduler validation error: {e}"

        if os.path.exists("batch_creator.stop"):
            try: os.remove("batch_creator.stop")
            except Exception: pass
        self.stop_requested.clear()
        self.active_session = None

        with self.state_lock:
            self.state = {
                "is_running": True,
                "method": method,
                "base_email": base_email.strip(),
                "strategy": strategy,
                "browser_engine": browser_engine,
                "incognito": bool(kwargs.get("incognito", incognito)),
                "target_count": int(count),
                "max_retries": int(max_retries),
                "completed_count": 0,
                "failed_count": 0,
                "current_index": 0,
                "current_account_id": None,
                "current_alias": None,
                "current_phase": "starting",
                "status_message": f"Starting batch creation of {count} account(s) via {method} at ~{base_interval_mins}m interval (engine: {browser_engine}, max {max_retries} retries on failure)...",
                "code_type": "email",
                "code_recipient": "",
                "next_run_timestamp": None,
                "cooldown_seconds_total": 0,
                "created_accounts": [],
                "logs": [],
                "start_time": datetime.now().isoformat(),
                "end_time": None
            }
            self._save_state()

        self.thread = threading.Thread(
            target=self._run_loop,
            args=(count, base_interval_mins, jitter_mins, method, base_email, strategy,
                  use_female_vault, website_url, gmail_app_password, rotate_vpn, max_retries, browser_engine, incognito),
            kwargs=kwargs,
            daemon=True
        )
        self.thread.start()
        return True, "Batch account creator started."

    def _acquire_next_multi_alias(self, multi_sched, tried_aliases):
        """Acquires the next eligible alias not yet tried in this retry cycle, waiting out master cooldowns if needed."""
        while not self.stop_requested.is_set() and not os.path.exists("batch_creator.stop"):
            chosen_alias, chosen_master, m_info, wait_sec = multi_sched.get_next_eligible_alias(
                shuffle=True, exclude_aliases=tried_aliases
            )
            if chosen_alias:
                return chosen_alias, chosen_master, m_info
            if wait_sec:
                wait_m = wait_sec // 60
                wait_s = wait_sec % 60
                self.log(f"[Multi-Master Cooldown] All master mailboxes on 1-hour cooldown. Next slot ({chosen_master}) unlocks in {wait_m}m {wait_s}s...")
                with self.state_lock:
                    self.state["current_phase"] = "cooldown"
                    self.state["status_message"] = f"All master mailboxes on cooldown. Next slot ({chosen_master}) unlocks in {wait_m}m {wait_s}s..."
                    self.state["next_run_timestamp"] = time.time() + wait_sec
                    self.state["cooldown_seconds_total"] = wait_sec
                    self._save_state()
                for _ in range(min(wait_sec, 15)):
                    if self.stop_requested.is_set() or os.path.exists("batch_creator.stop"):
                        return None, None, None
                    if self.skip_cooldown_event.is_set():
                        self.skip_cooldown_event.clear()
                        self.log("Cooldown skipped by user. Re-checking master mailboxes immediately...")
                        break
                    time.sleep(1)
            else:
                self.log("[Multi-Master Queue] All pending aliases across all master mailboxes have been exhausted.")
                return None, None, None
        return None, None, None

    def _run_loop(self, total_count, base_interval, jitter, method, base_email, strategy,
                  use_vault, website, gmail_app_password, rotate_vpn, max_retries=3, browser_engine="chrome", incognito=True, **kwargs):
        max_retries = max(1, int(max_retries))
        self.log(f"=== Starting Paced Batch Account Creator ===")
        self.log(f"Method: {method.upper()} | Target: {total_count} account(s) | Browser Engine: {browser_engine.upper()} (Incognito: {incognito}) | Retries on Failure: {max_retries}")
        self.log(f"Base Email: {base_email} (Strategy: {strategy}) | Interval: {base_interval}m (±{jitter}m)")

        import importlib
        import browser_manager
        importlib.reload(browser_manager)
        import account_creator
        importlib.reload(account_creator)
        import account_creator_email
        importlib.reload(account_creator_email)
        import email_alias_manager
        importlib.reload(email_alias_manager)
        import female_profile_vault

        multi_sched = None
        if method == "multi_alias_file":
            try:
                import multi_email_manager
                importlib.reload(multi_email_manager)
                import imap_code_extractor
                importlib.reload(imap_code_extractor)
                cooldown_sec_param = int(kwargs.get("multi_email_cooldown", 3600))
                multi_sched = multi_email_manager.MultiMasterScheduler(cooldown_seconds=cooldown_sec_param)
                self.log(f"[Multi-Master Scheduler] Initialized with {len(multi_sched.masters)} master mailboxes (cooldown: {cooldown_sec_param // 60}m).")
            except Exception as me_err:
                self.log(f"[Multi-Master Scheduler] Error loading scheduler: {me_err}")

        try:
            for idx in range(1, total_count + 1):
                if self.stop_requested.is_set() or os.path.exists("batch_creator.stop"):
                    self.log("Batch loop stopped early.")
                    break

                acc_id = account_creator.get_next_account_id()

                target_alias = None
                chosen_master = None
                prev_master_ts = 0
                active_base_email = base_email
                active_app_pass = gmail_app_password
                active_imap_server = "imap.gmail.com"
                active_imap_port = 993

                with self.state_lock:
                    self.state["current_index"] = idx
                    self.state["current_account_id"] = acc_id
                    self.state["current_alias"] = target_alias
                    self.state["current_phase"] = "creating"
                    self.state["status_message"] = f"Provisioning account {idx} of {total_count} [{acc_id}]..."
                    self._save_state()

                created_profile = None
                ever_reached_code = False
                tried_aliases = set()
                exhausted_before_first_attempt = False
                exhausted_all_aliases = False
                alias_finalized = True
                last_err = None
                disp_name = None

                for attempt in range(1, max_retries + 1):
                    if self.stop_requested.is_set() or os.path.exists("batch_creator.stop"):
                        break

                    prev_alias = target_alias
                    alias_finalized = True
                    target_alias = None
                    chosen_master = None
                    prev_master_ts = 0
                    attempt_reached_code = False

                    if method == "multi_alias_file" and multi_sched:
                        chosen_alias, chosen_master, m_info = self._acquire_next_multi_alias(multi_sched, tried_aliases)
                        if not chosen_alias:
                            if self.stop_requested.is_set() or os.path.exists("batch_creator.stop"):
                                break
                            exhausted_all_aliases = True
                            if attempt == 1:
                                exhausted_before_first_attempt = True
                                self.log("No further eligible aliases to provision. Stopping batch run.")
                            else:
                                self.log(f"No alternative email alias available for {acc_id}. Stopping retries so the same failed alias is not reused.")
                            break

                        prev_master_ts = multi_sched.masters.get(chosen_master, {}).get("last_used_timestamp", 0)
                        multi_sched.reserve_alias_for_creation(chosen_alias, chosen_master)
                        alias_finalized = False
                        target_alias = chosen_alias
                        tried_aliases.add(target_alias.strip().lower())
                        active_base_email = chosen_master
                        vault_live = multi_email_manager.load_master_vault()
                        active_app_pass = m_info.get("password", "") or vault_live.get(active_base_email, {}).get("password", "")
                        active_imap_server = m_info.get("imap_server") or vault_live.get(active_base_email, {}).get("imap_server", "imap.gmail.com")
                        active_imap_port = m_info.get("imap_port") or vault_live.get(active_base_email, {}).get("imap_port", 993)
                        if attempt > 1:
                            self.log(f"[Retry Email Rotation] Switched to new alias '{target_alias}' under master '{active_base_email}' (attempt {attempt}/{max_retries})")
                        elif not active_app_pass:
                            self.log(f"[Multi-Master Warning] Master '{active_base_email}' has no IMAP App Password saved in vault. Auto-OTP extraction will be unavailable until saved.")
                        else:
                            self.log(f"[Multi-Master Scheduler] Assigned alias: '{target_alias}' under master '{active_base_email}' (IMAP auto-extraction ready, 1-hr cooldown active)")

                    elif method == "email_alias":
                        if attempt == 1:
                            target_alias = email_alias_manager.get_or_create_alias_for_account(
                                acc_id, base_email=base_email, strategy=strategy, exclude_aliases=tried_aliases
                            )
                        elif strategy in ("direct", "exact", "raw"):
                            target_alias = prev_alias or email_alias_manager.get_or_create_alias_for_account(
                                acc_id, base_email=base_email, strategy=strategy
                            )
                            self.log(f"Direct email strategy uses single address '{target_alias}'; no alternate alias to rotate.")
                        else:
                            new_alias = email_alias_manager.rotate_alias_for_account(
                                acc_id,
                                base_email=base_email,
                                strategy=strategy,
                                failed_alias=prev_alias,
                                exclude_aliases=tried_aliases,
                            )
                            if not new_alias or new_alias.strip().lower() in tried_aliases:
                                self.log(f"No alternative email alias available for {acc_id}. Stopping retries.")
                                break
                            target_alias = new_alias
                            self.log(f"[Retry Email Rotation] Switched to new alias '{target_alias}' for {acc_id} (attempt {attempt}/{max_retries})")
                        if target_alias:
                            tried_aliases.add(target_alias.strip().lower())

                    if attempt == 1:
                        self.log(f"--- [Account {idx}/{total_count}] Initiating provisioning for {acc_id} ---")
                    else:
                        self.log(f"--- [Account {idx}/{total_count}] Retry Attempt {attempt}/{max_retries} for {acc_id} ---")

                    with self.state_lock:
                        self.state["current_alias"] = target_alias
                        self.state["current_phase"] = "creating"
                        if attempt == 1:
                            self.state["status_message"] = f"Provisioning account {idx} of {total_count} [{acc_id}]..."
                        else:
                            self.state["status_message"] = f"Retrying account {idx} of {total_count} [{acc_id}] (attempt {attempt}/{max_retries})..."
                        self._save_state()

                    if target_alias:
                        self.log(f"Target Email Alias: {target_alias} (Forwarding to: {active_base_email})")

                    # First-half Amy naming logic (e.g. 10 accounts -> first 5 get Amy as first name)
                    is_amy_half = idx <= ((total_count + 1) // 2)

                    if is_amy_half:
                        disp_name = female_profile_vault.get_amy_name()
                        if use_vault:
                            bio_text = female_profile_vault.get_random_female_bio()
                        else:
                            bio_text = None
                        rand_p = account_creator.generate_random_profile(first_name="Amy")
                        custom_user = rand_p["username"]
                        self.log(f"First-half Amy allocation active [{idx}/{total_count}]: Name='{disp_name}', Handle='@{custom_user}'")
                    else:
                        if use_vault:
                            disp_name = female_profile_vault.get_random_female_name()
                            bio_text = female_profile_vault.get_random_female_bio()
                        else:
                            rand_p = account_creator.generate_random_profile()
                            disp_name = rand_p["name"]
                            bio_text = None
                        rand_p = account_creator.generate_random_profile()
                        custom_user = None

                    # Pick avatar photo from /home/david/Desktop/amyphotos
                    avatar_file = female_profile_vault.get_random_amy_photo(account_idx=idx)
                    if avatar_file:
                        self.log(f"Assigned Profile Photo for {acc_id}: {os.path.basename(avatar_file)}")

                    # Determine Promo Website (rotate/reshuffle Amy links for Amy accounts)
                    parsed_urls = female_profile_vault.parse_urls(website) if website else []
                    if is_amy_half:
                        # If user passed custom URLs that are not the generic fallback, prioritize them; else use Amy promo links pool
                        is_generic = (parsed_urls == ["https://t.me/rosykatekissx"])
                        custom_pool = parsed_urls if (parsed_urls and not is_generic) else None
                        target_website = female_profile_vault.get_random_amy_website(account_idx=idx, custom_urls=custom_pool)
                        self.log(f"Assigned Amy Promo Website for {acc_id} [{idx}/{total_count}]: {target_website}")
                    else:
                        if parsed_urls:
                            target_website = parsed_urls[(idx - 1) % len(parsed_urls)]
                        else:
                            target_website = website or ""

                    # Optional VPN rotate
                    if rotate_vpn:
                        try:
                            self.log("Rotating VPN location via Windscribe CLI...")
                            import subprocess
                            subprocess.run(["windscribe-cli", "connect"], capture_output=True, text=True, timeout=20)
                            time.sleep(5)
                        except Exception as ve:
                            self.log(f"VPN rotation note: {ve}")

                    # Determine browser engine (direct, rotation, or multi/tri-browser sequence)
                    import browser_manager
                    available_engines = browser_manager.get_available_engines()
                    if browser_engine in ["multi_sequence", "full_sequence", "all_sequence"]:
                        multi_list = ["chrome", "firefox", "camoufox", "brave", "msedge", "opera_mini", "webkit", "safari_mobile", "chrome_mobile"]
                        current_engine = multi_list[(idx - 1) % len(multi_list)]
                    elif browser_engine in ["tri_sequence", "tri_rotate"]:
                        multi_list = ["chrome", "firefox", "opera_mini"]
                        current_engine = multi_list[(idx - 1) % len(multi_list)]
                    elif browser_engine in ["auto", "rotate"]:
                        current_engine = available_engines[(idx - 1) % len(available_engines)]
                    else:
                        current_engine = browser_engine
                    self.log(f"Assigned Browser Engine for {acc_id} [{idx}/{total_count}]: {current_engine.upper()} (Incognito: {incognito})")

                    # --- EXECUTION: EMAIL ALIAS STRATEGY ---
                    if method in ["email_alias", "multi_alias_file"]:
                        session = account_creator_email.EmailRegistrationSession(
                            account_id=acc_id,
                            base_email=active_base_email,
                            alias_email=target_alias,
                            strategy=strategy,
                            custom_name=disp_name,
                            custom_username=custom_user,
                            custom_bio=bio_text,
                            custom_website=target_website,
                            custom_avatar=avatar_file,
                            auto_vault=use_vault,
                            use_herosms_fallback=False,
                            use_cdp=(current_engine in ["chrome", "google-chrome"]),
                            browser_engine=current_engine,
                            incognito=incognito,
                            log_fn=self.log
                        )
                        self.active_session = session

                        # Launch session in background thread so runner can orchestrate IMAP or code waits
                        session.start_background()

                        # Ensure background thread has started
                        for _ in range(20):
                            if (session.thread and session.thread.is_alive()) or session.status != "idle":
                                break
                            time.sleep(0.1)

                        # Monitor session
                        imap_attempted = False
                        while (session.thread and session.thread.is_alive()) and session.status not in ["success", "failed", "cancelled"]:
                            if self.stop_requested.is_set() or os.path.exists("batch_creator.stop"):
                                session.cancel()
                                break

                            # If waiting for verification code
                            if session.status == "awaiting_code" or getattr(session, "reached_code_screen", False):
                                ever_reached_code = True
                            if session.status == "awaiting_code":
                                with self.state_lock:
                                    self.state["current_phase"] = "awaiting_code"
                                    self.state["code_type"] = session.code_type
                                    recipient = getattr(session, "code_recipient", target_alias)
                                    self.state["code_recipient"] = recipient
                                    if session.code_type == "sms":
                                        self.state["status_message"] = f"HeroSMS is actively polling for incoming SMS code on +1 {recipient} (or enter manually)..."
                                    else:
                                        self.state["status_message"] = f"Code sent to {recipient}! Waiting for auto-retrieval (or enter manually)..."
                                    if hasattr(session, "last_screenshot") and session.last_screenshot:
                                        self.state["current_screenshot"] = session.last_screenshot
                                    self._save_state()

                                # Check IMAP auto-extraction if app password provided
                                effective_pass = active_app_pass or gmail_app_password
                                if effective_pass and not imap_attempted and session.code_type == "email":
                                    imap_attempted = True
                                    if method == "multi_alias_file":
                                        import imap_code_extractor
                                        self.log(f"IMAP: Checking master inbox '{active_base_email}' for code sent to '{target_alias}'...")
                                        extracted_code = imap_code_extractor.fetch_twitter_verification_code(
                                            master_email=active_base_email,
                                            app_password=active_app_pass,
                                            target_alias=target_alias,
                                            imap_server=active_imap_server,
                                            imap_port=active_imap_port,
                                            timeout_seconds=90,
                                            log_fn=self.log
                                        )
                                    else:
                                        self.log("IMAP: Attempting automatic verification code extraction from Gmail...")
                                        extracted_code = poll_gmail_for_twitter_code(
                                            base_email, gmail_app_password, timeout_seconds=60, log_fn=self.log
                                        )
                                    if extracted_code:
                                        session.provide_verification_code(extracted_code)
                            elif session.status_detail:
                                with self.state_lock:
                                    self.state["current_phase"] = "creating"
                                    self.state["status_message"] = session.status_detail
                                    if hasattr(session, "last_screenshot") and session.last_screenshot:
                                        self.state["current_screenshot"] = session.last_screenshot
                                    self._save_state()

                            time.sleep(1.5)

                        # Wait for background thread to cleanly exit before evaluating outcome or retrying
                        if session.thread and session.thread.is_alive():
                            session.thread.join(timeout=15)
                            if session.thread.is_alive():
                                session.cancel()
                                session.thread.join(timeout=5)

                        attempt_reached_code = bool(getattr(session, "reached_code_screen", False) or session.status == "awaiting_code")
                        if attempt_reached_code:
                            ever_reached_code = True

                        if session.status == "success":
                            created_profile = session.result_profile
                            if multi_sched and chosen_master and target_alias:
                                multi_sched.record_alias_outcome(target_alias, chosen_master, success=True)
                                alias_finalized = True
                            elif method == "email_alias" and target_alias:
                                email_alias_manager.mark_alias_outcome(acc_id, alias=target_alias, success=True)
                            break
                        elif session.status == "cancelled" or self.stop_requested.is_set() or os.path.exists("batch_creator.stop") or account_creator_email.is_browser_closed_error(session.error_message):
                            self.log(f"[Batch Runner] Registration for {acc_id} was cancelled or browser was closed by user. Halting retry attempts.")
                            if multi_sched and chosen_master and target_alias:
                                multi_sched.release_alias(
                                    target_alias,
                                    chosen_master,
                                    prev_master_ts=prev_master_ts,
                                    mark_failed=False,
                                    reached_code=attempt_reached_code,
                                    requeue_front=True,
                                )
                                alias_finalized = True
                            break
                        else:
                            last_err = session.error_message or session.status
                            is_email_rejected = bool(getattr(session, "last_joinflow_error", None)) or ("rejected email" in str(last_err).lower())
                            self.log(f"[Attempt {attempt}/{max_retries}] Session failed for {acc_id} ({target_alias}): {last_err}")
                            if multi_sched and chosen_master and target_alias:
                                multi_sched.release_alias(
                                    target_alias,
                                    chosen_master,
                                    prev_master_ts=prev_master_ts,
                                    mark_failed=is_email_rejected,
                                    reached_code=attempt_reached_code,
                                    error_msg=str(last_err),
                                    requeue_front=False,
                                )
                                alias_finalized = True
                                if is_email_rejected:
                                    self.log(f"[Multi-Master Queue] Marked rejected alias '{target_alias}' as failed so it will not be reused.")
                                elif not attempt_reached_code:
                                    self.log(f"[Multi-Master Queue] Returned '{target_alias}' to back of queue and restored cooldown for '{chosen_master}' (no verification email was dispatched).")
                            elif method == "email_alias" and target_alias:
                                email_alias_manager.mark_alias_outcome(acc_id, alias=target_alias, success=False)
                            if attempt < max_retries and not self.stop_requested.is_set() and not os.path.exists("batch_creator.stop"):
                                self.log(f"Cooling down 15 seconds before retry attempt {attempt + 1}/{max_retries} for {acc_id} (with new email alias)...")
                                for _ in range(15):
                                    if self.stop_requested.is_set() or os.path.exists("batch_creator.stop"):
                                        break
                                    time.sleep(1)

                    # --- EXECUTION: HEROSMS STRATEGY ---
                    else:
                        try:
                            created_profile = account_creator.create_twitter_account(
                                custom_id=acc_id,
                                custom_name=disp_name,
                                custom_username=custom_user,
                                bio=bio_text,
                                website=target_website,
                                avatar_path=avatar_file,
                                log_fn=self.log,
                                browser_engine=current_engine,
                                incognito=incognito
                            )
                            if created_profile:
                                break
                            elif self.stop_requested.is_set() or os.path.exists("batch_creator.stop"):
                                self.log(f"[Batch Runner] Registration for {acc_id} was cancelled by user.")
                                break
                            else:
                                if attempt < max_retries and not self.stop_requested.is_set() and not os.path.exists("batch_creator.stop"):
                                    self.log(f"[Attempt {attempt}/{max_retries}] Registration incomplete. Retrying {acc_id} in 15 seconds (attempt {attempt + 1}/{max_retries})...")
                                    for _ in range(15):
                                        if self.stop_requested.is_set() or os.path.exists("batch_creator.stop"):
                                            break
                                        time.sleep(1)
                        except Exception as exc:
                            if self.stop_requested.is_set() or os.path.exists("batch_creator.stop") or account_creator_email.is_browser_closed_error(exc):
                                self.log(f"[Batch Runner] Registration for {acc_id} was cancelled or browser was closed by user.")
                                break
                            self.log(f"[Attempt {attempt}/{max_retries}] ERROR creating {acc_id}: {exc}")
                            import traceback
                            self.log(traceback.format_exc())
                            if attempt < max_retries and not self.stop_requested.is_set() and not os.path.exists("batch_creator.stop"):
                                self.log(f"Cooling down 15 seconds before retry attempt {attempt + 1}/{max_retries} for {acc_id}...")
                                for _ in range(15):
                                    if self.stop_requested.is_set() or os.path.exists("batch_creator.stop"):
                                        break
                                    time.sleep(1)

                if self.stop_requested.is_set() or os.path.exists("batch_creator.stop"):
                    self.log(f"[Batch Runner] Operation stopped by user. Cleaning up and exiting batch loop.")
                    # Return reserved alias back to pending queue if not already finalized
                    if not alias_finalized and multi_sched and chosen_master and target_alias:
                        try:
                            multi_sched.release_alias(
                                target_alias,
                                chosen_master,
                                prev_master_ts=prev_master_ts,
                                mark_failed=False,
                                reached_code=attempt_reached_code,
                                requeue_front=True,
                            )
                            self.log(f"[Multi-Master Queue] Returned unprovisioned alias '{target_alias}' back to pending queue for '{chosen_master}'.")
                        except Exception: pass
                    with self.state_lock:
                        self.state["is_running"] = False
                        self.state["current_phase"] = "stopped"
                        self.state["status_message"] = "Batch creation stopped by user."
                        self.state["next_run_timestamp"] = None
                        self._save_state()
                    break

                if exhausted_before_first_attempt:
                    break

                # Outcome handling
                with self.state_lock:
                    if created_profile:
                        self.state["completed_count"] += 1
                        self.state["created_accounts"].append({
                            "id": acc_id,
                            "username": created_profile.get("username"),
                            "email": created_profile.get("email") or target_alias or "",
                            "display_name": created_profile.get("display_name") or disp_name,
                            "phone": created_profile.get("phone"),
                            "status": "Success",
                            "timestamp": datetime.now().isoformat()
                        })
                    else:
                        self.state["failed_count"] += 1
                        self.state["created_accounts"].append({
                            "id": acc_id,
                            "status": "Failed",
                            "timestamp": datetime.now().isoformat()
                        })
                    self._save_state()

                try:
                    from activity_logger import log_activity
                    if created_profile:
                        log_activity(
                            action=f"Created & Registered profile (@{created_profile.get('username')})",
                            account=acc_id,
                            status="Success",
                            details=f"Method: {method} | Phone: {created_profile.get('phone', 'N/A')}"
                        )
                    else:
                        last_err_text = last_err or (session.error_message if ('session' in locals() and hasattr(session, 'error_message')) else "Creation error")
                        log_activity(
                            action=f"Batch Provisioning Failed ({max_retries} attempts)",
                            account=acc_id,
                            status="Failed",
                            details=f"{last_err_text}"
                        )
                except Exception: pass

                if created_profile:
                    self.log(f"SUCCESS: Account {acc_id} (@{created_profile.get('username')}) successfully registered!")
                    try:
                        import queue_syncer
                        synced_c = queue_syncer.sync_accounts_to_queued_jobs()
                        self.log(f"Auto-synced account {acc_id} across {synced_c} active scheduled queue jobs.")
                    except Exception as se:
                        self.log(f"Note: Queue sync note: {se}")
                else:
                    self.log(f"FAILED: Account {acc_id} could not be completed after {max_retries} attempts.")

                if not alias_finalized and multi_sched and chosen_master and target_alias:
                    if created_profile:
                        multi_sched.record_alias_outcome(target_alias, chosen_master, success=True)
                    else:
                        err_summary = last_err or "Batch creation attempt failed"
                        multi_sched.release_alias(
                            target_alias,
                            chosen_master,
                            prev_master_ts=prev_master_ts,
                            mark_failed=ever_reached_code,
                            reached_code=ever_reached_code,
                            error_msg=str(err_summary),
                            requeue_front=False,
                        )

                self.active_session = None

                if exhausted_all_aliases:
                    self.log("[Multi-Master Queue] Stopping batch run because no more eligible aliases remain.")
                    break

                # Cooldown interval before next account
                if idx < total_count and not self.stop_requested.is_set():
                    is_sequence_mode = browser_engine in ["multi_sequence", "full_sequence", "all_sequence", "tri_sequence", "tri_rotate"]
                    if browser_engine in ["multi_sequence", "full_sequence", "all_sequence"]:
                        cycle_size = 9
                    elif browser_engine in ["tri_sequence", "tri_rotate"]:
                        cycle_size = 3
                    else:
                        cycle_size = 1
                    is_end_of_cycle = (idx % cycle_size == 0)

                    if is_sequence_mode and not is_end_of_cycle:
                        # Rapid sequential execution between browsers in the current wave
                        cooldown_sec = 15
                        chosen_mins = 0.25
                        self.log(f"Brief sequential pause: 15 seconds before launching next browser in wave [{idx + 1}/{total_count}]...")
                    elif base_interval <= 1:
                        # Rapid sequential execution
                        cooldown_sec = 15
                        chosen_mins = 0.25
                        self.log(f"Brief sequential pause: 15 seconds before launching next account [{idx + 1}/{total_count}]...")
                    else:
                        min_mins = max(1, base_interval - jitter)
                        max_mins = base_interval + jitter
                        chosen_mins = random.uniform(min_mins, max_mins)
                        cooldown_sec = int(chosen_mins * 60)
                        if is_sequence_mode:
                            cycle_num = idx // cycle_size
                            self.log(f"🏁 Completed Full Browser Wave #{cycle_num}! Resting for {int(chosen_mins)} minutes (~{chosen_mins:.1f}m) before triggering next browser wave...")
                        else:
                            self.log(f"Resting for {int(chosen_mins)} minutes (~{chosen_mins:.1f}m) to maintain natural IP pacing.")
                    
                    next_time = time.time() + cooldown_sec
                    next_dt = datetime.fromtimestamp(next_time)
                    next_dt_str = next_dt.strftime("%H:%M:%S")
                    status_desc = f"Account {acc_id} created" if created_profile else f"Account {acc_id} failed"
                    if is_sequence_mode and not is_end_of_cycle:
                        self.log(f"Next browser in wave will trigger at {next_dt_str}.")
                    else:
                        self.log(f"Next account creation will trigger at {next_dt_str}.")

                    with self.state_lock:
                        self.state["current_phase"] = "cooldown"
                        if is_sequence_mode and not is_end_of_cycle:
                            self.state["status_message"] = f"{status_desc}. Switching to next browser in wave (at {next_dt_str})..."
                        elif is_sequence_mode and is_end_of_cycle:
                            self.state["status_message"] = f"Wave #{idx // cycle_size} complete! Resting {int(chosen_mins)}m before next browser wave (at {next_dt_str})."
                        else:
                            self.state["status_message"] = f"{status_desc}. Cooling down for {int(chosen_mins)}m before next creation (at {next_dt_str})."
                        self.state["next_run_timestamp"] = next_time
                        self.state["cooldown_seconds_total"] = cooldown_sec
                        self._save_state()

                    elapsed = 0
                    while elapsed < cooldown_sec:
                        if self.stop_requested.is_set() or os.path.exists("batch_creator.stop"):
                            self.log("Cooldown interrupted by cancellation.")
                            break
                        if self.skip_cooldown_event.is_set():
                            self.skip_cooldown_event.clear()
                            self.log("Cooldown skipped by user. Triggering next account immediately...")
                            break
                        time.sleep(1)
                        elapsed += 1
        except Exception as e:
            self.log(f"FATAL ERROR in batch loop: {e}")
            import traceback
            self.log(traceback.format_exc())
            with self.state_lock:
                self.state["current_phase"] = "error"
                self.state["status_message"] = f"Fatal error: {e}"
        finally:
            with self.state_lock:
                self.state["is_running"] = False
                self.state["next_run_timestamp"] = None
                self.state["end_time"] = datetime.now().isoformat()
                if self.state.get("current_phase") not in ["error", "stopped"]:
                    if self.stop_requested.is_set():
                        self.state["current_phase"] = "stopped"
                        self.state["status_message"] = f"Batch stopped. Completed: {self.state['completed_count']}, Failed: {self.state['failed_count']}."
                    else:
                        self.state["current_phase"] = "completed"
                        self.state["status_message"] = f"Batch finished! Successfully created {self.state['completed_count']} of {total_count} accounts."
                self._save_state()
            self.log(f"=== Batch Account Provisioning Finished [{self.state.get('current_phase', '').upper()}] ===")
