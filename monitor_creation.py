"""
monitor_creation.py - Monitored account creation runner with real-time log tracking and visual state capture.
"""
import os
import sys
import time
import json
from account_creator_email import EmailRegistrationSession

def log_event(msg):
    ts = time.strftime('%H:%M:%S')
    line = f"[{ts}] {msg}"
    print(line, flush=True)
    with open("/tmp/account_creation.log", "a") as f:
        f.write(line + "\n")

if os.path.exists("/tmp/account_creation.log"):
    os.remove("/tmp/account_creation.log")

log_event("Starting automated account creation and monitoring session for 'account 3'...")
session = EmailRegistrationSession(
    account_id="account 3",
    base_email=os.getenv("BASE_EMAIL", ""),
    strategy="dot",
    auto_vault=True,
    use_herosms_fallback=True,
    use_cdp=True,
    log_fn=log_event
)

session.start_background()

last_detail = ""
for loop in range(300): # monitor up to 10 minutes
    time.sleep(2)
    cur_detail = f"[{session.status}] {session.status_detail}"
    if cur_detail != last_detail:
        last_detail = cur_detail
        log_event(f"Progress Update: {cur_detail}")
        
    if session.status in ["success", "failed"]:
        log_event(f"Session finished with status: {session.status}")
        if session.error_message:
            log_event(f"Error details: {session.error_message}")
        if session.result_profile:
            log_event(f"Result Profile: {json.dumps(session.result_profile, indent=2)}")
        break
        
    if session.status == "awaiting_code":
        log_event(f"ACTION REQUIRED: Verification code dispatched to {session.alias_email}. Check inbox at {session.base_email}!")
