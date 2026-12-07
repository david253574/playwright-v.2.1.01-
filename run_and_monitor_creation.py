"""
run_and_monitor_creation.py
---------------------------
Launches an automated X account creation session and monitors every stage in real-time.
"""

import os
import sys
import time
import json
from datetime import datetime

# Ensure working directory is in path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from account_creator import get_next_account_id
from account_creator_email import EmailRegistrationSession, stop_cdp_chrome

LOG_FILE = "account_creation_monitor.log"

def log(msg):
    ts = datetime.now().strftime("%H:%M:%S")
    entry = f"[{ts}] {msg}"
    print(entry, flush=True)
    with open(LOG_FILE, "a", encoding="utf-8") as f:
        f.write(entry + "\n")

if os.path.exists(LOG_FILE):
    try:
        os.remove(LOG_FILE)
    except Exception:
        pass

def main():
    target_account = get_next_account_id()
    log(f"==================================================")
    log(f"STARTING MONITORED X ACCOUNT CREATION FOR [{target_account}]")
    log(f"==================================================")

    # 1. Clean up any leftover CDP processes before starting
    log("Pre-flight: Ensuring port 9222 and CDP locks are clean...")
    stop_cdp_chrome(port=9222, log_fn=log)
    time.sleep(1.0)

    # 2. Initialize Registration Session
    session = EmailRegistrationSession(
        account_id=target_account,
        base_email=os.getenv("BASE_EMAIL", ""),
        strategy="dot",
        auto_vault=True,
        use_herosms_fallback=True,
        use_cdp=True,
        browser_engine="chrome",
        log_fn=log,
    )

    log(f"Assigned Profile Blueprint: Name='{session.creds.get('name')}', Handle='@{session.creds.get('username')}'")
    log(f"Target Email Alias: {session.alias_email} (Forwarding to: {session.base_email})")

    # 3. Start registration in background thread
    session.start_background()

    # 4. Monitor loop
    max_duration_secs = 600  # 10 minutes max
    start_t = time.time()
    last_status_detail = ""

    while time.time() - start_t < max_duration_secs:
        time.sleep(2.0)
        
        # Check current status
        cur_status = session.status
        cur_detail = session.status_detail

        if cur_detail and cur_detail != last_status_detail:
            last_status_detail = cur_detail
            # Status detail is already logged via session.log_fn(msg)

        if cur_status == "awaiting_code":
            code_type = getattr(session, "code_type", "email")
            recipient = getattr(session, "code_recipient", session.alias_email)
            log(f"--- [ACTION NEEDED] Verification code required ({code_type.upper()}) sent to: {recipient} ---")
            if session.last_screenshot and os.path.exists(session.last_screenshot):
                log(f"Code prompt screenshot saved: {session.last_screenshot}")

        if cur_status == "success":
            log("==================================================")
            log(f"SUCCESS: Account [{target_account}] created and verified!")
            if session.result_profile:
                log(f"Profile Data: {json.dumps(session.result_profile, indent=2)}")
            log("==================================================")
            break

        if cur_status in ["failed", "cancelled"]:
            log("==================================================")
            log(f"FAILED: Registration session ended with status='{cur_status}'.")
            if session.error_message:
                log(f"Error: {session.error_message}")
            if session.last_screenshot and os.path.exists(session.last_screenshot):
                log(f"Failure Screenshot: {session.last_screenshot}")
            log("==================================================")
            break

        if not session.thread or not session.thread.is_alive():
            log("Worker thread completed.")
            break

    # Final cleanup check
    if session.thread and session.thread.is_alive():
        log("Monitoring loop reached timeout limit (10 minutes). Sending cancel...")
        session.cancel()
        session.thread.join(timeout=5)

    log("Monitoring session finished.")

if __name__ == "__main__":
    main()
