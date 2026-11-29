#!/usr/bin/env python3
"""
Direct Email X/Twitter Account Creator with Manual Code Entry
-------------------------------------------------------------
Allows direct entry of an email address for Twitter / X account creation.
Uses the preconfigured password '07058478793David=.' and pauses at the
verification code step so you can enter the code from your inbox before
completing profile registration.

Usage:
    python3 direct_email_creator.py
    python3 direct_email_creator.py --email your_email@example.com
    python3 direct_email_creator.py --email your_email@example.com --engine chrome
"""

import os
import sys
import time
import json
import argparse
from account_creator_email import EmailRegistrationSession
import account_creator

DEFAULT_PASSWORD = "07058478793David=."

def main():
    parser = argparse.ArgumentParser(description="Direct Email X/Twitter Account Creator with Manual Code Entry")
    parser.add_argument("--email", "-e", type=str, help="Email address to register on Twitter / X")
    parser.add_argument("--password", "-p", type=str, default=DEFAULT_PASSWORD, help=f"Account password (default: {DEFAULT_PASSWORD})")
    parser.add_argument("--engine", "-b", type=str, default="chrome", help="Browser engine (chrome, firefox, camoufox, msedge, brave, etc.)")
    parser.add_argument("--account-id", "-a", type=str, default=None, help="Profile ID (e.g. account 102)")
    parser.add_argument("--name", "-n", type=str, default=None, help="Display Name (defaults to Female Vault)")
    parser.add_argument("--username", "-u", type=str, default=None, help="Desired Handle / Username")
    parser.add_argument("--website", "-w", type=str, default="https://getmysocial.com/uwuscrettt", help="Website link")
    parser.add_argument("--no-incognito", action="store_true", help="Disable incognito mode")
    args = parser.parse_args()

    email = args.email
    if not email:
        print("\n" + "="*65)
        print("   Direct Email X / Twitter Account Provisioner")
        print("   Password preset: " + DEFAULT_PASSWORD)
        print("="*65)
        try:
            email = input("\nEnter Email Address: ").strip()
        except (KeyboardInterrupt, EOFError):
            print("\nAborted.")
            sys.exit(0)

    if not email or "@" not in email:
        print("[!] Error: A valid email address containing '@' is required.")
        sys.exit(1)

    password = args.password or DEFAULT_PASSWORD
    account_id = args.account_id or account_creator.get_next_account_id()

    print("\n" + "-"*65)
    print(f"[*] Account ID     : {account_id}")
    print(f"[*] Target Email   : {email}")
    print(f"[*] Password       : {password}")
    print(f"[*] Browser Engine : {args.engine}")
    print(f"[*] Incognito Mode : {not args.no_incognito}")
    print(f"[*] Display        : {os.environ.get('DISPLAY', ':0')}")
    print("-"*65)
    print("[*] Launching browser engine and navigating to Twitter JoinFlow...\n")

    session = EmailRegistrationSession(
        account_id=account_id,
        base_email=email,
        direct_email=email,
        strategy="direct",
        custom_name=args.name,
        custom_username=args.username,
        custom_password=password,
        custom_website=args.website,
        browser_engine=args.engine,
        incognito=not args.no_incognito,
        use_cdp=False,
        log_fn=lambda msg: print(f"[{time.strftime('%H:%M:%S')}] {msg}")
    )

    session.start_background()

    code_entered = False
    try:
        while session.status in ["idle", "running", "completing", "awaiting_code"]:
            time.sleep(1.5)

            if session.status == "awaiting_code" and not code_entered:
                print("\n" + "="*65)
                print(">>> TWITTER VERIFICATION CODE REQUIRED <<<")
                print(f"Twitter / X has dispatched a verification code to: {email}")
                print(f"Account will be configured with password: {password}")
                print("="*65)
                try:
                    user_code = input("Enter the 6-digit verification code (or Enter if typed in browser): ").strip()
                    if user_code:
                        session.provide_verification_code(user_code)
                        code_entered = True
                    else:
                        print("[*] Waiting for browser direct input...")
                except (KeyboardInterrupt, EOFError):
                    print("\nCancelling session...")
                    session.cancel()
                    break

            if session.status in ["success", "failed", "cancelled"]:
                break

    except KeyboardInterrupt:
        print("\nInterrupt detected. Halting session...")
        session.cancel()

    if session.thread:
        session.thread.join(timeout=300)

    print("\n" + "="*65)
    print(f"Registration Status: [{session.status.upper()}]")
    if session.status == "success" and session.result_profile:
        print(f"[✓] Profile ID   : {session.result_profile.get('id')}")
        print(f"[✓] Username     : @{session.result_profile.get('username')}")
        print(f"[✓] Email        : {session.result_profile.get('email')}")
        print(f"[✓] Password     : {session.result_profile.get('password')}")
        print(f"[✓] Session Token: {'Captured' if session.result_profile.get('auth_token') else 'Pending'}")
        print("[✓] Profile successfully recorded in profiles.json!")
    elif session.status == "failed":
        print(f"[X] Error Message: {session.error_message}")
    print("="*65 + "\n")

if __name__ == "__main__":
    main()
