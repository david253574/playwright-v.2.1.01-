import json
import time
import os
from playwright.sync_api import sync_playwright

ACCOUNTS_TO_CHECK = [
    # Active profiles currently configured in profiles.json
    {"id": "account 20", "username": "judyyhrk", "in_profiles": True},
    {"id": "account 7", "username": "Miaynts", "in_profiles": True},
    {"id": "account 26", "username": "harper_d6443", "in_profiles": True},
    {"id": "account 27", "username": "olivia_bro339", "in_profiles": True},
    {"id": "account 5", "username": "yhgjh", "in_profiles": True},
    {"id": "account 5 (prev)", "username": "charlottemthe", "in_profiles": False},
    {"id": "account 29", "username": "emma_eva851", "in_profiles": True},
    {"id": "account 28", "username": "jessica_eva028", "in_profiles": True},
    {"id": "account 30", "username": "tslm0myt", "in_profiles": True},
    {"id": "account 31", "username": "bdjejdam", "in_profiles": True},
    {"id": "account 32", "username": "nfyxftpw", "in_profiles": True},
    {"id": "account 33", "username": "Maghaet0o", "in_profiles": True},
    {"id": "account 34", "username": "Mahinm5mt", "in_profiles": True},
    {"id": "account 35", "username": "Rahim7qd5", "in_profiles": True},
    {"id": "account 36", "username": "Rabbiyhf4", "in_profiles": True},
    {"id": "account 37", "username": "zayeshrafiq63", "in_profiles": True},
    {"id": "account 38", "username": "tahsinowais48", "in_profiles": True},
    {"id": "account 39", "username": "arhamnasir75", "in_profiles": True},
    {"id": "account 40", "username": "faizanmubeen29", "in_profiles": True},
    {"id": "account 41", "username": "shahrozazlan84", "in_profiles": True},
    {"id": "account 42", "username": "rameezjunaid37", "in_profiles": True},
    {"id": "account 43", "username": "maya_cla508", "in_profiles": True},
    {"id": "account 44", "username": "olivia_hay409", "in_profiles": True},
    
    # Historical / previous accounts from system
    {"id": "account 1", "username": "alicevgas", "in_profiles": False},
    {"id": "account 2", "username": "oliviaatyw", "in_profiles": False},
    {"id": "account 3", "username": "juddy8w5a", "in_profiles": False},
    {"id": "account 4", "username": "sophiarvpt", "in_profiles": False},
    {"id": "account 6", "username": "Amelia78mc", "in_profiles": False},
    {"id": "account 8", "username": "claraymea", "in_profiles": False},
    {"id": "account 9", "username": "eleanor9d8n", "in_profiles": False},
    {"id": "account 10", "username": "gracejnqn", "in_profiles": False},
    {"id": "account 11", "username": "jenny", "in_profiles": False},
    {"id": "account 21", "username": "preciouse2a", "in_profiles": False},
    {"id": "account 22", "username": "jennyxmzq", "in_profiles": False},
    {"id": "account 24", "username": "hgh", "in_profiles": False},
]

os.makedirs("suspension_screenshots", exist_ok=True)

results = []

print(f"Starting suspension check for {len(ACCOUNTS_TO_CHECK)} accounts...")

with sync_playwright() as p:
    browser = p.chromium.launch(
        channel="chrome",
        headless=True,
        args=["--no-sandbox", "--disable-dev-shm-usage"]
    )
    context = browser.new_context(
        viewport={"width": 1280, "height": 800},
        user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
    )
    page = context.new_page()

    for idx, item in enumerate(ACCOUNTS_TO_CHECK):
        acc_id = item["id"]
        username = item["username"]
        in_profiles = item["in_profiles"]
        url = f"https://x.com/{username}"
        
        status = "Unknown"
        details = ""
        screenshot_path = None
        
        try:
            print(f"[{idx+1}/{len(ACCOUNTS_TO_CHECK)}] Checking {acc_id} (@{username})...")
            page.goto(url, wait_until="domcontentloaded", timeout=20000)
            page.wait_for_timeout(3500)
            
            title = page.title()
            content = page.content().lower()
            
            # Detect status
            if "account suspended" in content or "this account is suspended" in content or "x suspends accounts that violate" in content:
                status = "Suspended"
                details = "Page shows 'Account suspended' banner"
                screenshot_path = f"suspension_screenshots/{acc_id.replace(' ', '_').replace('(', '').replace(')', '')}_suspended.png"
                page.screenshot(path=screenshot_path)
            elif "caution: this account is temporarily restricted" in content or "temporarily restricted" in content:
                status = "Restricted"
                details = "Page shows 'Caution: This account is temporarily restricted' warning"
                screenshot_path = f"suspension_screenshots/{acc_id.replace(' ', '_').replace('(', '').replace(')', '')}_restricted.png"
                page.screenshot(path=screenshot_path)
            elif "this account doesn’t exist" in content or "user profile not found" in content or "404 error" in title.lower() or "doesn’t exist" in content:
                status = "Not Found / Deleted"
                details = "Page indicates user does not exist or has been deleted"
            elif "sign in to x" in title.lower() and "profile" not in title.lower() and username.lower() not in title.lower():
                # X sometimes prompts login for empty/private sessions or active users
                status = "Active / Requires Auth"
                details = f"Loaded login wall, title: {title}"
            else:
                status = "Active"
                details = f"Profile accessible: {title}"
                
        except Exception as e:
            status = "Check Error"
            details = str(e)
            
        print(f"   -> Result: {status} ({details})")
        results.append({
            "id": acc_id,
            "username": username,
            "in_active_profiles_json": in_profiles,
            "status": status,
            "details": details,
            "url": url,
            "screenshot": screenshot_path
        })
        time.sleep(1.0)
        
    browser.close()

with open("current_suspension_status.json", "w") as f:
    json.dump(results, f, indent=4)

print("\nFinished checking all accounts! Results saved to current_suspension_status.json")

import sys
if "--delete" in sys.argv or "--delete-suspended" in sys.argv:
    suspended_ids = [r["id"] for r in results if r["status"] in ["Suspended", "Restricted", "Not Found / Deleted"] and r.get("in_active_profiles_json")]
    if suspended_ids:
        print(f"\n[--delete flag detected] Deleting and archiving {len(suspended_ids)} suspended profiles from profiles.json...")
        from app import delete_and_archive_suspended_profiles
        clean_res = delete_and_archive_suspended_profiles(suspended_ids, purge_user_data=True, log_fn=print)
        print(f"SUCCESS: Purged {clean_res['count']} profile(s), freed {clean_res['freed_mb']:.1f} MB disk storage.")
    else:
        print("\n[--delete flag] No active suspended profiles found to delete.")
