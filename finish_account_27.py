import os
import sys
import time
import json
import re
from playwright.sync_api import sync_playwright

sys.path.insert(0, "/home/david/Desktop/playwright")
from account_creator import fill_birthday_if_present, human_click, human_type, handle_post_signup_onboarding
from account_login import update_twitter_profile
import female_profile_vault

def log(msg):
    print(f"[{time.strftime('%H:%M:%S')}] {msg}", flush=True)

account_id = "account 27"
alias_email = "da.vidosili93@gmail.com"
phone_number = "+1 860 436 1209"

creds = {
    "name": "Olivia Brooks",
    "username": "olivia_bro339",
    "password": "XPromo_Olivia339!8",
    "birth_month": "6",
    "birth_day": "14",
    "birth_year": "1999"
}

bio = female_profile_vault.get_random_female_bio() if hasattr(female_profile_vault, "get_random_female_bio") else "Digital creator & tech enthusiast ✨"
website = "https://instagram.com"

log(f"Connecting to CDP to finalize onboarding for [{account_id}]...")

with sync_playwright() as p:
    browser = p.chromium.connect_over_cdp("http://localhost:9222")
    x_page = None
    x_context = None
    for ctx in browser.contexts:
        for pg in ctx.pages:
            if "x.com" in pg.url and "devtools" not in pg.url:
                x_page = pg
                x_context = ctx
                break
        if x_page:
            break

    if not x_page:
        raise RuntimeError("Could not find active x.com page in CDP!")

    log(f"Active page URL: {x_page.url}")

    # 1. Fill birthday
    log("Handling Birthday Step...")
    fill_birthday_if_present(x_page, creds, log)
    time.sleep(3.0)

    # 2. Handle Unified Setup Screen (Name, Username, Password)
    for _ in range(10):
        name_inp = x_page.locator('input[name="name"], input[autocomplete="name"]').first
        user_inp = x_page.locator('input[name="username"], input[placeholder*="username" i]').first
        pwd_inp = x_page.locator('input[name="password"], input[type="password"]:visible').first

        if name_inp.is_visible(timeout=1000) or user_inp.is_visible(timeout=1000) or pwd_inp.is_visible(timeout=1000):
            if name_inp.is_visible():
                log(f"Filling display name: {creds['name']}")
                name_inp.click()
                name_inp.fill(creds["name"])
                time.sleep(0.5)

            if user_inp.is_visible():
                log(f"Filling username: @{creds['username']}")
                user_inp.click()
                user_inp.fill(creds["username"])
                time.sleep(0.5)

            if pwd_inp.is_visible():
                log("Filling password...")
                pwd_inp.click()
                pwd_inp.fill(creds["password"])
                time.sleep(0.5)

            unified_submit = x_page.locator('button[type="submit"]:has-text("Continue"), button[type="submit"]:has-text("Next"), button:has-text("Continue")').last
            if unified_submit.is_visible(timeout=2000):
                log("Submitting unified setup form...")
                unified_submit.click()
                time.sleep(4.0)
            break
        time.sleep(1.0)

    # 3. Handle Consent Flow / Terms of Service
    for _ in range(8):
        agree_btn = x_page.locator('button:has-text("Agree and continue")').first
        if agree_btn.is_visible(timeout=2000):
            log("Clicking 'Agree and continue'...")
            agree_btn.click()
            time.sleep(3.0)

        next_ocf = x_page.locator('[data-testid="ocfSettingsListNextButton"]').first
        if next_ocf.is_visible(timeout=2000):
            log("Reviewing settings list...")
            try:
                x_page.evaluate("window.scrollTo(0, document.body.scrollHeight)")
                for c in x_page.locator('div[role="dialog"], section').all():
                    try: c.evaluate("e => e.scrollTop = e.scrollHeight")
                    except: pass
            except: pass
            time.sleep(1.0)
            if next_ocf.is_visible():
                next_ocf.click()
                time.sleep(3.0)
                break
        time.sleep(1.0)

    # 4. Post-signup onboarding progression (Interests, Suggested, People you may know)
    handle_post_signup_onboarding(x_page, log_fn=log)

    # 5. Capture cookies
    auth_token_val = None
    ct0_val = None
    try:
        cdp = x_context.new_cdp_session(x_page)
        all_cookies = cdp.send("Network.getCookies", {"urls": ["https://x.com", "https://twitter.com"]})
        for c in all_cookies.get("cookies", []):
            if c["name"] == "auth_token":
                auth_token_val = c["value"]
            elif c["name"] == "ct0":
                ct0_val = c["value"]
    except Exception as e:
        log(f"CDP cookie extraction error: {e}")

    log(f"Extracted auth_token: {auth_token_val[:10] if auth_token_val else 'None'}...")
    log(f"Extracted ct0: {ct0_val[:10] if ct0_val else 'None'}...")

    x_page.screenshot(path="account_27_onboarding_result.png")
    log(f"Saved screenshot to account_27_onboarding_result.png")

    if auth_token_val and ct0_val:
        # Register in profiles.json
        with open("profiles.json", "r") as f:
            profiles = json.load(f)

        new_entry = {
            "id": account_id,
            "username": creds["username"],
            "password": creds["password"],
            "email": alias_email,
            "phone": phone_number,
            "auth_token": auth_token_val,
            "ct0": ct0_val,
            "created_at": time.strftime("%Y-%m-%d %H:%M:%S")
        }

        if isinstance(profiles, list):
            profiles.append(new_entry)
        elif isinstance(profiles, dict):
            profiles[account_id] = new_entry

        with open("profiles.json", "w") as f:
            json.dump(profiles, f, indent=4)
        log(f"Account 27 successfully registered into profiles.json!")

        # Create user_data directory state.json
        user_dir = f"./user_data/{account_id}"
        os.makedirs(user_dir, exist_ok=True)
        with open(f"{user_dir}/state.json", "w") as sf:
            json.dump({"cookies": all_cookies.get("cookies", []), "origins": []}, sf, indent=2)

        # Update communities cache
        cache_file = "communities_cache.json"
        if os.path.exists(cache_file):
            try:
                with open(cache_file, "r") as cf:
                    cache_data = json.load(cf)
                cache_data[account_id] = []
                with open(cache_file, "w") as cf:
                    json.dump(cache_data, cf, indent=2)
            except Exception: pass

        log("SUCCESS: Account 27 created and fully configured!")
    else:
        log(f"Current URL: {x_page.url}")
        log(f"Current page body text: {x_page.locator('body').inner_text()[:400]}")
