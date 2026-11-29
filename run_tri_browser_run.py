#!/usr/bin/env python3
"""
run_tri_browser_run.py

Executes a sequential 3-account creation run across:
1. Google Chrome (Incognito Mode)
2. Mozilla Firefox (Private Window / Incognito Mode)
3. Opera Mini (Private / Incognito Mobile Emulation Mode)

All three accounts are provisioned one after the other in a single run with strict incognito isolation.
"""

import os
import sys
import time
import argparse
import json

from account_creator import get_next_account_id
import account_creator
import account_creator_email
import browser_manager
import female_profile_vault

TRI_BROWSER_SEQUENCE = [
    ("chrome", "Google Chrome (Incognito)"),
    ("firefox", "Mozilla Firefox (Private Window)"),
    ("camoufox", "Camoufox (Stealth C++ Anti-Detect)"),
    ("brave", "Brave Browser (Incognito)"),
    ("msedge", "Microsoft Edge (InPrivate)"),
    ("opera_mini", "Opera Mini (Private Mobile Emulation)"),
    ("webkit", "WebKit Desktop (Safari Engine)"),
    ("safari_mobile", "Safari Mobile (Apple iPhone 15 Pro Max)"),
    ("chrome_mobile", "Google Chrome Mobile (Pixel 7)")
]

def log(msg):
    ts = time.strftime("%H:%M:%S")
    print(f"[{ts}] {msg}", flush=True)

def run_tri_browser_sequence(method="email_alias", base_email="davidosili93@gmail.com", strategy="dot", cooldown_secs=15, wave_interval_mins=60, incognito=True, cycles=1):
    total_accounts = cycles * len(TRI_BROWSER_SEQUENCE)
    log("=" * 65)
    log(f"🚀 LAUNCHING MULTI-BROWSER ACCOUNT CREATION RUN (ALL INCOGNITO)")
    log(f"Method: {method.upper()} | Base Email: {base_email} | Incognito: {incognito}")
    log(f"Total Cycles: {cycles} ({total_accounts} accounts total, {len(TRI_BROWSER_SEQUENCE)} per wave)")
    log(f"Wave Interval: {wave_interval_mins} mins between rounds | Browser Switch Buffer: {cooldown_secs}s")
    log("=" * 65)

    results = []

    for acc_num in range(1, total_accounts + 1):
        engine_idx = (acc_num - 1) % len(TRI_BROWSER_SEQUENCE)
        engine, engine_label = TRI_BROWSER_SEQUENCE[engine_idx]
        acc_id = get_next_account_id()
        log(f"\n{'#' * 65}")
        log(f"📌 STEP [{acc_num}/{total_accounts}]: Provisioning Account [{acc_id}] using {engine_label}")
        log(f"{'#' * 65}")

        # Blueprint generation
        is_amy = (acc_num % 3 == 1)
        disp_name = female_profile_vault.get_amy_name() if is_amy else female_profile_vault.get_random_female_name()
        bio_text = female_profile_vault.get_random_female_bio()
        rand_p = account_creator.generate_random_profile(first_name="Amy" if is_amy else None)
        custom_user = rand_p["username"]
        target_website = female_profile_vault.get_random_amy_website(account_idx=acc_num)
        avatar_file = female_profile_vault.get_random_amy_photo(account_idx=acc_num)

        log(f"Blueprint: Name='{disp_name}', Handle='@{custom_user}'")
        log(f"Bio: {bio_text}")
        log(f"Promo Website: {target_website}")
        if avatar_file:
            log(f"Avatar: {os.path.basename(avatar_file)}")

        created_profile = None

        if method == "email_alias":
            log(f"Launching Email Alias Session for {acc_id} on {engine.upper()}...")
            session = account_creator_email.EmailRegistrationSession(
                account_id=acc_id,
                base_email=base_email,
                strategy=strategy,
                custom_name=disp_name,
                custom_username=custom_user,
                custom_bio=bio_text,
                custom_website=target_website,
                custom_avatar=avatar_file,
                auto_vault=True,
                use_herosms_fallback=True,
                use_cdp=False,
                browser_engine=engine,
                incognito=incognito,
                log_fn=log
            )
            # Execute synchronously
            try:
                created_profile = session.run()
            except Exception as exc:
                log(f"❌ Error during {engine_label} registration: {exc}")
        else:
            log(f"Launching HeroSMS Automated Phone Session for {acc_id} on {engine.upper()}...")
            try:
                created_profile = account_creator.create_twitter_account(
                    custom_id=acc_id,
                    custom_name=disp_name,
                    custom_username=custom_user,
                    bio=bio_text,
                    website=target_website,
                    avatar_path=avatar_file,
                    log_fn=log,
                    browser_engine=engine,
                    incognito=incognito
                )
            except Exception as exc:
                log(f"❌ Error during {engine_label} registration: {exc}")

        if created_profile:
            log(f"✅ SUCCESS: Account [{acc_id}] created successfully via {engine_label}!")
            results.append({
                "account_id": acc_id,
                "engine": engine_label,
                "status": "Success",
                "handle": f"@{created_profile.get('username')}",
                "auth_token": "Captured" if created_profile.get("auth_token") else "Pending"
            })
        else:
            log(f"⚠️ Account [{acc_id}] did not complete successfully.")
            results.append({
                "account_id": acc_id,
                "engine": engine_label,
                "status": "Failed / Incomplete",
                "handle": f"@{custom_user}",
                "auth_token": "None"
            })

        # Pacing cooldown between browsers (or full wave cooldown)
        if acc_num < total_accounts:
            is_end_of_wave = (acc_num % len(TRI_BROWSER_SEQUENCE) == 0)
            if is_end_of_wave:
                wave_num = acc_num // len(TRI_BROWSER_SEQUENCE)
                log(f"\n🏁 Finished Full Browser Wave #{wave_num}! Resting {wave_interval_mins} minutes before next wave...")
                time.sleep(wave_interval_mins * 60)
            elif cooldown_secs > 0:
                log(f"Brief pause: waiting {cooldown_secs}s before launching next browser in wave...")
                time.sleep(cooldown_secs)

    log("\n" + "=" * 65)
    log("🏁 MULTI-BROWSER SEQUENTIAL RUN FINISHED! SUMMARY:")
    log("=" * 65)
    for res in results:
        log(f"- [{res['account_id']}] {res['engine']}: {res['status']} | Handle: {res['handle']} | Auth Token: {res['auth_token']}")
    log("=" * 65)
    return results

def main():
    parser = argparse.ArgumentParser(description="Multi-Browser Account Creator (Chrome, Firefox, Camoufox, Brave, Edge, Opera Mini in Incognito)")
    parser.add_argument("--method", choices=["email_alias", "herosms"], default="email_alias", help="Account provisioning method")
    parser.add_argument("--base_email", default="davidosili93@gmail.com", help="Base Gmail address for alias routing")
    parser.add_argument("--strategy", choices=["dot", "plus"], default="dot", help="Email alias strategy")
    parser.add_argument("--cooldown", type=int, default=15, help="Brief buffer seconds between browsers inside a wave")
    parser.add_argument("--wave-interval", type=int, default=60, help="Cooldown minutes between full browser waves")
    parser.add_argument("--cycles", type=int, default=1, help="Number of full browser rounds/cycles to run (e.g. 2 = 12 accounts total)")
    parser.add_argument("--no-incognito", action="store_true", help="Disable incognito mode (not recommended)")
    args = parser.parse_args()

    run_tri_browser_sequence(
        method=args.method,
        base_email=args.base_email,
        strategy=args.strategy,
        cooldown_secs=args.cooldown,
        wave_interval_mins=args.wave_interval,
        incognito=not args.no_incognito,
        cycles=args.cycles
    )

if __name__ == "__main__":
    main()
