import json
import time
import os
import sys
from patchright.sync_api import sync_playwright

PROFILES_PATH = "profiles.json"
ARCHIVE_PATH = "suspended_profiles_archive.json"
RESULTS_FILE = "current_suspension_status.json"

if not os.path.exists(PROFILES_PATH):
    print("Error: profiles.json not found.")
    sys.exit(1)

with open(PROFILES_PATH, "r") as f:
    profiles = json.load(f)

print(f"=== Checking {len(profiles)} Active Profiles from profiles.json ===")

os.makedirs("suspension_screenshots", exist_ok=True)
results = []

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

    for idx, prof in enumerate(profiles, 1):
        acc_id = prof.get("id")
        username = prof.get("username", "").strip().lstrip("@")
        url = f"https://x.com/{username}"
        
        status = "Unknown"
        details = ""
        screenshot_path = None
        
        print(f"[{idx}/{len(profiles)}] Checking {acc_id} (@{username})...", flush=True)
        
        try:
            page.goto(url, wait_until="domcontentloaded", timeout=25000)
            page.wait_for_timeout(3500)
            
            title = page.title()
            content = page.content().lower()
            
            # Check for suspension indicators
            if "account suspended" in content or "this account is suspended" in content or "violates the x rules" in content or "suspends accounts that violate" in content:
                status = "Suspended"
                details = "Account suspended (violates X rules)"
                screenshot_path = f"suspension_screenshots/{acc_id.replace(' ', '_')}_suspended.png"
                try: page.screenshot(path=screenshot_path)
                except Exception: pass
            elif "caution: this account is temporarily restricted" in content or "temporarily restricted" in content:
                status = "Restricted"
                details = "Temporarily restricted by X"
                screenshot_path = f"suspension_screenshots/{acc_id.replace(' ', '_')}_restricted.png"
                try: page.screenshot(path=screenshot_path)
                except Exception: pass
            elif "this account doesn’t exist" in content or "this account doesn't exist" in content or "page doesn’t exist" in content or "404" in title.lower():
                status = "Not Found / Deleted"
                details = "Account does not exist or was deleted"
            elif f"@{username.lower()}" in title.lower() or f"({username.lower()})" in title.lower() or username.lower() in title.lower():
                status = "Active"
                details = f"Profile accessible: {title}"
            elif "sign in to x" in title.lower() or "log in" in title.lower():
                # Test with authenticated storage state if available
                state_file = os.path.join(prof.get("user_data_dir", f"./user_data/{acc_id}"), "state.json")
                if os.path.exists(state_file):
                    try:
                        auth_ctx = browser.new_context(storage_state=state_file)
                        auth_page = auth_ctx.new_page()
                        auth_page.goto(url, wait_until="domcontentloaded", timeout=20000)
                        auth_page.wait_for_timeout(3000)
                        auth_content = auth_page.content().lower()
                        auth_title = auth_page.title()
                        
                        if "account suspended" in auth_content or "this account is suspended" in auth_content:
                            status = "Suspended"
                            details = "Suspended (verified via auth session)"
                        elif "doesn’t exist" in auth_content or "not found" in auth_content:
                            status = "Not Found / Deleted"
                            details = "User does not exist"
                        else:
                            status = "Active"
                            details = f"Active session: {auth_title}"
                        auth_ctx.close()
                    except Exception as ae:
                        status = "Active"
                        details = f"Assumed Active (Login Wall encountered publicly): {title}"
                else:
                    status = "Active"
                    details = f"Active (Login Wall encountered publicly): {title}"
            else:
                status = "Active"
                details = f"Loaded page: {title}"
                
        except Exception as e:
            status = "Check Error"
            details = str(e)
            
        print(f"    -> Result: {status} ({details})", flush=True)
        results.append({
            "id": acc_id,
            "username": username,
            "status": status,
            "details": details,
            "url": url,
            "screenshot": screenshot_path
        })
        time.sleep(1.0)

    browser.close()

with open(RESULTS_FILE, "w") as f:
    json.dump(results, f, indent=4)

print("\n=== SUMMARY ===")
active_count = sum(1 for r in results if r["status"] == "Active")
suspended_count = sum(1 for r in results if r["status"] in ["Suspended", "Restricted", "Not Found / Deleted"])
error_count = sum(1 for r in results if r["status"] == "Check Error")
print(f"Total Checked: {len(results)}")
print(f"Active: {active_count}")
print(f"Suspended / Restricted / Not Found: {suspended_count}")
if error_count:
    print(f"Errors during check: {error_count}")
