#!/usr/bin/env python3
"""
run_edge_account.py

Executes single account provisioning using Microsoft Edge in Incognito/InPrivate Mode on Display :0.
Pipeline:
- Microsoft Edge native browser engine via Patchright with hardware GPU on display :0
- Email alias forwarding to davidosili93@gmail.com
- HeroSMS autonomous US phone rental and OTP capture
- Female profile blueprint & promo website attachment
- Strict adult compliance (18+)
- Verified auth_token extraction & profiles.json persistence
- Oracle VM live synchronization
"""

import os
import sys
import time
import json

from account_creator import get_next_account_id
import account_creator
import account_creator_email
import browser_manager
import female_profile_vault

def log(msg):
    ts = time.strftime("%H:%M:%S")
    print(f"[{ts}] {msg}", flush=True)

def main():
    log("=" * 65)
    log("🚀 LAUNCHING ACCOUNT CREATION ON MICROSOFT EDGE (INPRIVATE)")
    log("Display: :0 (Hardware GPU) | Engine: MICROSOFT EDGE")
    log("=" * 65)

    base_email = "davidosili93@gmail.com"
    strategy = "dot"
    acc_id = get_next_account_id()

    log(f"\n📌 Initiating Provisioning for [{acc_id}] using Microsoft Edge...")

    # Pull female vault blueprint
    disp_name = female_profile_vault.get_random_female_name()
    bio_text = female_profile_vault.get_random_female_bio()
    rand_p = account_creator.generate_random_profile()
    custom_user = rand_p["username"]
    target_website = female_profile_vault.get_random_amy_website()
    avatar_file = female_profile_vault.get_random_amy_photo()

    log(f"Blueprint: Name='{disp_name}', Handle='@{custom_user}'")
    log(f"Promo Website: {target_website}")
    if avatar_file:
        log(f"Avatar: {os.path.basename(avatar_file)}")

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
        browser_engine="msedge",
        incognito=True,
        log_fn=log
    )

    created_profile = None
    try:
        created_profile = session.run()
    except Exception as exc:
        log(f"❌ Error during Microsoft Edge registration: {exc}")

    if created_profile and session.status == "success":
        log("\n" + "=" * 65)
        log(f"🎉 SUCCESS! Account [{acc_id}] (@{created_profile.get('username')}) created successfully on Microsoft Edge!")
        log(f"Auth Token: {created_profile.get('auth_token', 'None')[:10]}...")
        log(f"Stored in: profiles.json & user_data/{acc_id}/state.json")
        log("=" * 65)
    else:
        log(f"\n⚠️ Creation did not complete for [{acc_id}] on Microsoft Edge.")

if __name__ == "__main__":
    main()
