#!/usr/bin/env python3
import time
import sys
import os
import json
from batch_account_creator import BatchAccountRunner

def main():
    print("=" * 65)
    print("🚀 LAUNCHING TRI-BROWSER SEQUENCE (CHROME → FIREFOX → OPERA MINI)")
    print("All browsers running in strict incognito mode on display :0")
    print("=" * 65)

    runner = BatchAccountRunner.get_instance()
    
    # If previously stopped/stalled, clear stop signal
    if os.path.exists("batch_creator.stop"):
        try: os.remove("batch_creator.stop")
        except Exception: pass

    ok, msg = runner.start_batch(
        count=3,
        base_interval_mins=0,
        jitter_mins=0,
        method="email_alias",
        base_email="davidosili93@gmail.com",
        strategy="dot",
        use_female_vault=True,
        website_url="https://getmysocial.com/uwuscrettt",
        gmail_app_password="",
        rotate_vpn=False,
        max_retries=3,
        browser_engine="tri_sequence",
        incognito=True
    )

    if not ok:
        print(f"❌ Failed to start batch: {msg}")
        return

    print(f"✅ {msg}")
    print("Monitoring live progress...\n")

    last_log_idx = 0
    while True:
        status = runner.get_status()
        logs = status.get("logs", [])
        
        while last_log_idx < len(logs):
            print(logs[last_log_idx], flush=True)
            last_log_idx += 1

        if not status.get("is_running", False) and status.get("current_phase") in ["completed", "stopped", "error"]:
            print(f"\n🏁 Batch finished with phase: [{status.get('current_phase')}]")
            print(f"Status message: {status.get('status_message')}")
            print(f"Completed accounts: {status.get('completed_count')} / {status.get('target_count')}")
            break

        time.sleep(2)

if __name__ == "__main__":
    main()
