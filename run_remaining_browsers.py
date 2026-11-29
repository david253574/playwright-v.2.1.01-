#!/usr/bin/env python3
"""
run_remaining_browsers.py

Continues the multi-browser sequence with the other two browsers:
1. Mozilla Firefox (Private Window / Incognito Mode)
2. Opera Mini (Private Mobile Emulation Mode)
"""

import os
import sys
import time

from account_creator import get_next_account_id
import account_creator
import account_creator_email
import browser_manager
import female_profile_vault

REMAINING_SEQUENCE = [
    ("firefox", "Mozilla Firefox (Private Window)"),
    ("opera_mini", "Opera Mini (Private Mobile Emulation)")
]

def log(msg):
    ts = time.strftime("%H:%M:%S")
    print(f"[{ts}] {msg}", flush=True)

def main():
    log("=" * 65)
    log("🚀 LAUNCHING ACCOUNT CREATION: FIREFOX ➔ OPERA MINI (ALL INCOGNITO)")
    log("Display: :0 (Hardware GPU) | Method: EMAIL_ALIAS + HEROSMS")
    log("=" * 65)

    base_email = "davidosili93@gmail.com"
    strategy = "dot"
    results = []

    for idx, (engine, engine_label) in enumerate(REMAINING_SEQUENCE, 1):
        acc_id = get_next_account_id()
        log(f"\n{'#' * 65}")
        log(f"📌 STEP [{idx}/{len(REMAINING_SEQUENCE)}]: Provisioning Account [{acc_id}] using {engine_label}")
        log(f"{'#' * 65}")

        # Female vault blueprint
        disp_name = female_profile_vault.get_random_female_name()
        bio_text = female_profile_vault.get_random_female_bio()
        rand_p = account_creator.generate_random_profile()
        custom_user = rand_p["username"]
        target_website = female_profile_vault.get_random_amy_website(account_idx=idx + 1)
        avatar_file = female_profile_vault.get_random_amy_photo(account_idx=idx + 1)

        log(f"Blueprint: Name='{disp_name}', Handle='@{custom_user}'")
        log(f"Promo Website: {target_website}")
        if avatar_file:
            log(f"Avatar: {os.path.basename(avatar_file)}")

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
            incognito=True,
            log_fn=log
        )

        created_profile = None
        try:
            created_profile = session.run()
        except Exception as exc:
            log(f"❌ Error during {engine_label} registration: {exc}")

        if created_profile:
            log(f"✅ SUCCESS: Account [{acc_id}] (@{created_profile.get('username')}) successfully created on {engine_label}!")
            results.append({
                "account_id": acc_id,
                "engine": engine_label,
                "status": "Success",
                "handle": f"@{created_profile.get('username')}",
                "auth_token": "Captured" if created_profile.get("auth_token") else "Pending"
            })
        else:
            log(f"⚠️ INCOMPLETE: Account [{acc_id}] on {engine_label} did not finalize.")
            results.append({
                "account_id": acc_id,
                "engine": engine_label,
                "status": "Failed / Incomplete",
                "handle": f"@{custom_user}",
                "auth_token": "None"
            })

        # Brief 15s pause before opening the next browser
        if idx < len(REMAINING_SEQUENCE):
            log(f"Pausing 15 seconds before launching next browser ({REMAINING_SEQUENCE[idx][1]})...")
            time.sleep(15)

    log("\n" + "=" * 65)
    log("🏁 SEQUENCE COMPLETE! FINAL SUMMARY:")
    log("=" * 65)
    for res in results:
        log(f"- [{res['account_id']}] {res['engine']}: {res['status']} | Handle: {res['handle']} | Auth Token: {res['auth_token']}")
    log("=" * 65)

if __name__ == "__main__":
    main()
