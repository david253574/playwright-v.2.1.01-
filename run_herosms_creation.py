import os
import sys
import time
import json

from account_creator import create_twitter_account, get_next_account_id

def log(msg):
    print(f"[{time.strftime('%H:%M:%S')}] {msg}", flush=True)

def main():
    engine = sys.argv[1] if len(sys.argv) > 1 else "msedge"
    target_id = get_next_account_id()
    log(f"==================================================")
    log(f"LAUNCHING AUTONOMOUS ACCOUNT CREATION VIA HEROSMS FOR [{target_id}] (ENGINE: {engine.upper()})")
    log(f"==================================================")
    
    try:
        profile = create_twitter_account(
            custom_id=target_id,
            log_fn=log,
            browser_engine=engine
        )
        log(f"\n==================================================")
        log(f"ACCOUNT CREATION SUCCESSFUL!")
        log(f"Account ID: {profile.get('id')}")
        log(f"Username: @{profile.get('username')}")
        log(f"Password: {profile.get('password')}")
        log(f"Phone: {profile.get('phone')}")
        log(f"Auth Token: {profile.get('auth_token', '')[:10]}...")
        log(f"CSRF (ct0): {profile.get('ct0', '')[:10]}...")
        log(f"==================================================")
    except Exception as e:
        log(f"\n==================================================")
        log(f"ACCOUNT CREATION FAILED: {e}")
        import traceback
        traceback.print_exc()
        log(f"==================================================")

if __name__ == "__main__":
    main()
