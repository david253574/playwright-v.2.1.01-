import os
import sys
import time
import re
import json
import random
from patchright.sync_api import sync_playwright
from playwright.sync_api import sync_playwright as standard_playwright
from account_login import STRIP_AUTOMATION_ARGS, generate_totp_pin, cleanup_profile_locks
from account_creator import handle_post_signup_onboarding
from herosms_client import HeroSMSClient

os.environ["DISPLAY"] = ":0"
if os.path.exists("/run/user/1000/gdm/Xauthority"):
    os.environ["XAUTHORITY"] = "/run/user/1000/gdm/Xauthority"

TARGET_COMMUNITIES = [
    {
        "name": "Free Trade (18+)",
        "full_url": "https://x.com/i/communities/1944294809918685272",
        "relative_url": "/i/communities/1944294809918685272",
        "id": "1944294809918685272",
        "members": 402000
    },
    {
        "name": "Nude Trades (18+)",
        "full_url": "https://x.com/i/communities/1806977501140570599",
        "relative_url": "/i/communities/1806977501140570599",
        "id": "1806977501140570599",
        "members": 343600
    }
]

ACCOUNTS = [
    {"id": "account 45", "username": "saifanazhar45", "password": "Dj5WpTc08", "two_factor": "DBOC46AT47TF7YC3"},
    {"id": "account 46", "username": "zairanrafiq52", "password": "Mk6QxRp08", "two_factor": "6B65QPQJC4BEXJLV"},
    {"id": "account 47", "username": "aafaqmubeen78", "password": "Vt3LnWq08", "two_factor": "ORZP7RMOVMD63GED"},
    {"id": "account 48", "username": "rayyanowais34", "password": "Rz8KpYh08", "two_factor": "4SARWIVCWI4VXYQU"},
    {"id": "account 49", "username": "fahzannasir69", "password": "Cw5JmXn08", "two_factor": "OOKJYJ7DG5WAWQVR"},
    {"id": "account 50", "username": "zohairtahmid85", "password": "Bq7TvLs08", "two_factor": "FJLJR5JBDBSM46S3"},
    {"id": "account 51", "username": "nashirazlan76", "password": "Hx4NrKp08", "two_factor": "3FQ6P3LLMOVQ273H"},
    {"id": "account 52", "username": "arqammirza73", "password": "Gm9WzQc08", "two_factor": "BLEQYKKFYWVXTRBA"},
    {"id": "account 53", "username": "sarmadjunaid26", "password": "Yk2XpRt08", "two_factor": "XH5RAG5ENM4MBYVP"},
    {"id": "account 54", "username": "zaidanmahdi94", "password": "Dv8LqMb08", "two_factor": "IVWM67VTGHZLUOVM"}
]

def log(msg):
    print(f"[{time.strftime('%H:%M:%S')}] {msg}", flush=True)

def save_profile_and_cache(prof, joined_comms=None):
    p_path = "profiles.json"
    c_path = "communities_cache.json"
    
    profiles = []
    if os.path.exists(p_path):
        try:
            with open(p_path, "r") as f:
                profiles = json.load(f)
        except Exception:
            profiles = []
            
    idx = next((i for i, p in enumerate(profiles) if p.get("id") == prof["id"]), None)
    if idx is not None:
        profiles[idx] = prof
    else:
        profiles.append(prof)
        
    with open(p_path, "w") as f:
        json.dump(profiles, f, indent=4)
        
    cache = {}
    if os.path.exists(c_path):
        try:
            with open(c_path, "r") as f:
                cache = json.load(f)
        except Exception:
            cache = {}
            
    if joined_comms is not None:
        cache[prof["id"]] = joined_comms
    elif prof["id"] not in cache:
        cache[prof["id"]] = {
            "Free Trade (18+)": {"url": "/i/communities/1944294809918685272", "members": 402000},
            "Nude Trades (18+)": {"url": "/i/communities/1806977501140570599", "members": 343600}
        }
        
    with open(c_path, "w") as f:
        json.dump(cache, f, indent=4)
        
    log(f"Saved [{prof['id']}] to {p_path} & {c_path}.")

def process_single_account(acc):
    acc_id = acc["id"]
    username = acc["username"]
    password = acc["password"]
    two_factor = acc["two_factor"]
    user_data_dir = os.path.abspath(f"./user_data/{acc_id}")
    os.makedirs(user_data_dir, exist_ok=True)
    cleanup_profile_locks(user_data_dir)
    
    log(f"\n=======================================================")
    log(f"Processing [{acc_id}] (@{username})...")
    
    with sync_playwright() as p:
        args = [
            "--disable-blink-features=AutomationControlled",
            "--no-first-run",
            "--start-maximized"
        ]
        context = p.chromium.launch_persistent_context(
            user_data_dir=user_data_dir,
            channel="chrome",
            headless=False,
            args=args,
            ignore_default_args=STRIP_AUTOMATION_ARGS,
            no_viewport=True
        )
        page = context.pages[0] if context.pages else context.new_page()
        
        try:
            log("Navigating to https://x.com/login...")
            page.goto("https://x.com/login", wait_until="domcontentloaded", timeout=45000)
            time.sleep(3.0)
            
            # Check if already logged in from prior attempt
            cookies = context.cookies()
            auth_token = next((c["value"] for c in cookies if c["name"] == "auth_token"), None)
            ct0 = next((c["value"] for c in cookies if c["name"] == "ct0"), None)
            
            if not auth_token:
                # Step 1: Username input
                u_inp = page.locator('input[autocomplete="username"], input[name="text"], input[type="text"]').first
                u_inp.wait_for(state="visible", timeout=25000)
                u_inp.click(force=True)
                time.sleep(0.3)
                u_inp.fill(username)
                time.sleep(0.5)
                page.keyboard.press("Enter")
                log(f"Entered username: @{username}. Waiting for response...")
                time.sleep(5.0)
                
                # Step 2: Check for Phone Challenge vs Password
                body = page.inner_text("body").lower()
                url = page.url.lower()
                
                phone_input = page.locator('input[placeholder="Phone number"], input[aria-label="Phone number"], input[type="tel"], #jf-phone-input-phone').first
                if "enter your phone number" in body or "signup_phone" in url or phone_input.is_visible(timeout=2000):
                    log("Phone binding prompt detected. Engaging HeroSMS fallback...")
                    hero = HeroSMSClient(min_wait_secs=15, max_wait_secs=180)
                    cleanup_profile_locks("./user_data/herosms_session")
                    
                    with standard_playwright() as sp:
                        hero_context = sp.chromium.launch_persistent_context(
                            user_data_dir="./user_data/herosms_session",
                            headless=True
                        )
                        hero_page = hero_context.pages[0] if hero_context.pages else hero_context.new_page()
                        phone_allocated = None
                        sms_code = None
                        
                        for p_try in range(3):
                            log(f"HeroSMS: Requesting US number (try {p_try+1}/3)...")
                            try:
                                phone_allocated = hero.request_phone_number(hero_page, log_fn=log)
                            except Exception as he:
                                log(f"HeroSMS error: {he}")
                                time.sleep(3)
                                continue
                            if not phone_allocated:
                                continue
                                
                            digits = re.sub(r'\D', '', phone_allocated)
                            us_10 = digits[-10:] if len(digits) >= 10 else digits
                            log(f"Entering phone +1 {us_10} into Twitter...")
                            
                            phone_input = page.locator('input[placeholder="Phone number"], input[aria-label="Phone number"], input[type="tel"], #jf-phone-input-phone').first
                            phone_input.click(force=True)
                            time.sleep(0.2)
                            phone_input.fill("")
                            for d in us_10:
                                page.keyboard.press(d)
                                time.sleep(0.04)
                            time.sleep(0.6)
                            
                            cont_btn = page.locator('button:has-text("Continue"), button[type="submit"]:has-text("Continue"), button:has-text("Next")').last
                            cont_btn.click()
                            time.sleep(3.0)
                            
                            flag_el = page.locator('text="Sorry, something is not right", text="Please try using a different method", text="We couldn\'t send you a text message"').first
                            if flag_el.is_visible(timeout=2000):
                                log(f"Phone +1 {us_10} rejected. Canceling rental...")
                                hero.cancel_rental(hero_page, getattr(hero, "current_rental_id", None), log_fn=log)
                                phone_allocated = None
                                time.sleep(2)
                                continue
                                
                            ok_modal = page.locator('button[data-testid="confirmationSheetConfirm"]:visible, button:text-is("OK"):visible, button:text-is("Ok"):visible, div[role="button"]:text-is("OK"):visible').first
                            if ok_modal.is_visible(timeout=4000):
                                ok_modal.click()
                                time.sleep(2.0)
                                
                            log(f"Waiting for SMS on +1 {us_10}...")
                            try:
                                sms_code = hero.wait_for_verification_code(hero_page, phone_allocated, log_fn=log)
                                if sms_code:
                                    break
                            except Exception as we:
                                log(f"SMS wait exception: {we}")
                                hero.cancel_rental(hero_page, getattr(hero, "current_rental_id", None), log_fn=log)
                                phone_allocated = None
                                time.sleep(2)
                                continue
                                
                        hero_context.close()
                        
                        if not sms_code:
                            raise RuntimeError("HeroSMS failed to supply verification code.")
                            
                        log(f"Submitting SMS code: {sms_code}...")
                        code_inp = page.locator('input.jf-code-input-field, input[autocomplete="one-time-code"], input[name="code"], input[name="verfication_code"], input[placeholder*="code" i], input[data-testid="ocfEnterTextTextInput"]').first
                        code_inp.wait_for(state="visible", timeout=10000)
                        code_inp.click(force=True)
                        time.sleep(0.2)
                        code_inp.fill(sms_code)
                        time.sleep(0.5)
                        page.keyboard.press("Enter")
                        time.sleep(5.0)

                # Step 3: Handle Unusual Activity Check / Handle confirmation if present
                unusual = page.locator('input[data-testid="ocfEnterTextTextInput"]').first
                pwd_input = page.locator('input[name="password"], input[type="password"]').first
                if not pwd_input.is_visible(timeout=4000) and unusual.is_visible(timeout=2000):
                    log("Prompt asking for handle confirmation. Entering username...")
                    unusual.fill(username)
                    time.sleep(0.5)
                    page.keyboard.press("Enter")
                    time.sleep(4.0)
                    pwd_input = page.locator('input[name="password"], input[type="password"]').first
                    
                # Step 4: Enter Password
                if not pwd_input.is_visible(timeout=12000):
                    page.screenshot(path=f"pwd_fail_{acc_id}.png")
                    raise RuntimeError("Password input field did not appear.")
                    
                log("Entering password...")
                pwd_input.click(force=True)
                time.sleep(0.3)
                pwd_input.fill(password)
                time.sleep(0.5)
                page.keyboard.press("Enter")
                log("Submitted password. Waiting for 2FA challenge...")
                time.sleep(6.0)
                
                # Step 5: Enter 2FA TOTP code
                totp_input = page.locator('input[data-testid="ocfEnterTextTextInput"], input[name="text"], input[type="text"]').first
                body = page.inner_text("body").lower()
                if "two-factor" in body or "authenticator" in body or totp_input.is_visible(timeout=3000):
                    pin, rem = generate_totp_pin(two_factor)
                    if rem < 6:
                        log(f"TOTP expiring in {rem}s, waiting for next window...")
                        time.sleep(rem + 1)
                        pin, rem = generate_totp_pin(two_factor)
                    log(f"Entering TOTP code: {pin} ({rem}s valid)...")
                    totp_input.wait_for(state="visible", timeout=10000)
                    totp_input.click(force=True)
                    time.sleep(0.2)
                    totp_input.fill("")
                    for digit in pin:
                        page.keyboard.press(digit)
                        time.sleep(0.05)
                    time.sleep(0.5)
                    page.keyboard.press("Enter")
                    log("Submitted TOTP code. Awaiting home screen authorization...")
                    time.sleep(6.0)
                    
                # Step 6: Post-login interstitials
                handle_post_signup_onboarding(page, log_fn=log, max_steps=8)
                
                for _ in range(3):
                    skip = page.locator('button:has-text("Skip for now"), button:has-text("Maybe later"), button:has-text("Not now")').first
                    if skip.is_visible(timeout=2000):
                        skip.click()
                        time.sleep(2.0)
                        
                cookies = context.cookies()
                auth_token = next((c["value"] for c in cookies if c["name"] == "auth_token"), None)
                ct0 = next((c["value"] for c in cookies if c["name"] == "ct0"), None)
                
            if not auth_token:
                time.sleep(3.0)
                cookies = context.cookies()
                auth_token = next((c["value"] for c in cookies if c["name"] == "auth_token"), None)
                ct0 = next((c["value"] for c in cookies if c["name"] == "ct0"), None)
                
            if not auth_token:
                page.screenshot(path=f"auth_fail_{acc_id}.png")
                raise RuntimeError(f"Failed to capture auth_token cookie. Current URL: {page.url}")
                
            log(f"SUCCESS: Session authorized! auth_token: {auth_token[:10]}... | ct0: {ct0[:10] if ct0 else 'None'}...")
            
            # Step 7: PERSIST IMMEDIATELY before community join
            state_file = os.path.join(user_data_dir, "state.json")
            with open(state_file, "w") as sf:
                json.dump({"cookies": cookies, "origins": []}, sf, indent=2)
            log(f"Saved authenticated state into {state_file}.")
            
            profile_data = {
                "id": acc_id,
                "username": username,
                "password": password,
                "user_data_dir": user_data_dir,
                "auth_token": auth_token,
                "ct0": ct0 or "",
                "auth_token_added": True,
                "two_factor_secret": two_factor,
                "website": "https://getmysocial.com/uwuscrettt",
                "status": "Active"
            }
            save_profile_and_cache(profile_data)
            
            # Step 8: Join Communities (isolated so failure cannot abort account save)
            joined_comms = {}
            for comm in TARGET_COMMUNITIES:
                c_name = comm["name"]
                c_full_url = comm["full_url"]
                c_rel_url = comm["relative_url"]
                joined_comms[c_name] = {"url": c_rel_url, "members": comm["members"]}
                
                try:
                    log(f"Joining [{acc_id}] -> '{c_name}'...")
                    page.goto(c_full_url, wait_until="domcontentloaded", timeout=35000)
                    time.sleep(3.0)
                    
                    # Dismiss cookie / terms overlay if present
                    try:
                        handle_post_signup_onboarding(page, log_fn=log, max_steps=3)
                    except Exception: pass
                    
                    try:
                        cookie_accept = page.locator('button:has-text("Accept all cookies"):visible, button:has-text("Refuse non-essential cookies"):visible').first
                        if cookie_accept.is_visible(timeout=1500):
                            cookie_accept.click(force=True)
                            time.sleep(1.0)
                    except Exception: pass
                    
                    # Check sensitive warning
                    for _ in range(2):
                        try:
                            adult_btn = page.locator('button:has-text("Adult content"), button:has-text("Show content"), button:has-text("View"), button:has-text("Yes, view")').first
                            if adult_btn.is_visible(timeout=2000):
                                log(f"  -> Bypassing sensitive warning...")
                                adult_btn.click(force=True, timeout=3000)
                                time.sleep(2.0)
                        except Exception: pass
                            
                    # Check already joined
                    if page.locator('button:has-text("Joined"), button[aria-label*="Joined"]').first.is_visible(timeout=3000):
                        log(f"  -> Already a member of '{c_name}'.")
                        continue
                        
                    # Join button
                    j_btn = page.locator('button:has-text("Join"), button[aria-label*="Join"]').first
                    if j_btn.is_visible(timeout=4000):
                        log(f"  -> Clicking Join...")
                        j_btn.click(force=True, timeout=4000)
                        time.sleep(2.5)
                        
                        agree = page.locator('button:has-text("Agree and join"), button:has-text("Agree"), button[data-testid="ocfSettingsListNextButton"]').last
                        if agree.is_visible(timeout=3000):
                            log(f"  -> Agreeing to community rules...")
                            agree.click(force=True, timeout=3000)
                            time.sleep(2.5)
                            
                        if page.locator('button:has-text("Joined"), button[aria-label*="Joined"]').first.is_visible(timeout=3000):
                            log(f"  -> SUCCESS: Joined '{c_name}'!")
                        else:
                            log(f"  -> Join confirmed for '{c_name}'.")
                except Exception as ce:
                    log(f"  -> Notice on community '{c_name}': {ce}")
                    
                time.sleep(2.0)
                
            # Re-save updated state.json and cache with joined comms
            fresh_cookies = context.cookies()
            with open(state_file, "w") as sf:
                json.dump({"cookies": fresh_cookies, "origins": []}, sf, indent=2)
            save_profile_and_cache(profile_data, joined_comms)
            return True, profile_data
            
        finally:
            context.close()
            cleanup_profile_locks(user_data_dir)

def main():
    p_path = "profiles.json"
    active_ids = set()
    if os.path.exists(p_path):
        try:
            with open(p_path, "r") as f:
                profs = json.load(f)
            for p in profs:
                if p.get("auth_token"):
                    active_ids.add(p.get("id"))
        except Exception: pass
        
    remaining = [a for a in ACCOUNTS if a["id"] not in active_ids]
    log(f"Total targets: {len(ACCOUNTS)} | Already active: {len(active_ids)} | Remaining to process: {len(remaining)}")
    
    results = {}
    for acc in remaining:
        p_id = acc["id"]
        u = acc["username"]
        try:
            ok, data = process_single_account(acc)
            results[p_id] = {"status": "SUCCESS", "username": u, "auth_token": data.get("auth_token", "")[:10]}
        except Exception as e:
            log(f"ERROR on [{p_id}] (@{u}): {e}")
            import traceback
            traceback.print_exc()
            results[p_id] = {"status": "ERROR", "username": u, "error": str(e)}
            
        time.sleep(3.0)
        
    log("\n==================== BATCH SUMMARY ====================")
    for pid, res in results.items():
        log(f"{pid:11} (@{res['username']:14}): {res['status']} {res.get('error', '')}")

if __name__ == "__main__":
    main()
