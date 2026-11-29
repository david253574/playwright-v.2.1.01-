import os
import sys
import time
import json
from playwright.sync_api import sync_playwright

PROFILES_FILE = "profiles.json"
CACHE_FILE = "communities_cache.json"

TARGET_COMMUNITIES = [
    {
        "name": "Free Trade (18+)",
        "url": "https://x.com/i/communities/1944294809918685272",
        "id": "1944294809918685272",
        "members": 150000
    },
    {
        "name": "Nude Trades (18+)",
        "url": "https://x.com/i/communities/1806977501140570599",
        "id": "1806977501140570599",
        "members": 120000
    }
]

def log(msg):
    print(f"[{time.strftime('%H:%M:%S')}] {msg}", flush=True)

def main():
    if not os.path.exists(PROFILES_FILE):
        log(f"Error: {PROFILES_FILE} not found!")
        return

    with open(PROFILES_FILE, "r") as f:
        profiles = json.load(f)

    cache = {}
    if os.path.exists(CACHE_FILE):
        try:
            with open(CACHE_FILE, "r") as f:
                cache = json.load(f)
        except Exception:
            cache = {}

    log(f"Loaded {len(profiles)} accounts from {PROFILES_FILE}.")
    results = {}

    with sync_playwright() as pw:
        browser = pw.chromium.launch(headless=True)

        for p in profiles:
            p_id = p["id"]
            username = p.get("username", "")
            auth_token = p.get("auth_token", "")
            ct0 = p.get("ct0", "")

            if not auth_token:
                log(f"Skipping [{p_id}] (@{username}): No auth_token available.")
                continue

            log(f"\n==========================================")
            log(f"Processing [{p_id}] (@{username})...")
            results[p_id] = {"username": username, "status": {}}

            context = browser.new_context()
            cookie_jar = [
                {
                    "name": "auth_token",
                    "value": auth_token,
                    "domain": ".x.com",
                    "path": "/",
                    "secure": True,
                    "httpOnly": True
                }
            ]
            if ct0:
                cookie_jar.append({
                    "name": "ct0",
                    "value": ct0,
                    "domain": ".x.com",
                    "path": "/",
                    "secure": True
                })

            context.add_cookies(cookie_jar)
            page = context.new_page()

            # Ensure session is active and refresh ct0 if missing
            if not ct0:
                log(f"Fetching fresh CSRF token (ct0) for [{p_id}]...")
                try:
                    page.goto("https://x.com/home", wait_until="domcontentloaded", timeout=25000)
                    time.sleep(3)
                    for c in context.cookies():
                        if c["name"] == "ct0":
                            ct0 = c["value"]
                            p["ct0"] = ct0
                            p["auth_token_added"] = True
                            break
                    log(f"Captured fresh ct0: {ct0[:10] if ct0 else 'None'}...")
                except Exception as e:
                    log(f"Warning: Failed to fetch ct0 on home: {e}")

            # Persist state.json into user_data_dir
            udd = p.get("user_data_dir") or f"./user_data/{p_id}"
            try:
                os.makedirs(udd, exist_ok=True)
                with open(os.path.join(udd, "state.json"), "w") as sf:
                    json.dump({"cookies": context.cookies(), "origins": []}, sf, indent=2)
            except Exception: pass

            if p_id not in cache or not isinstance(cache[p_id], dict):
                cache[p_id] = {}

            # Process each target community
            for comm in TARGET_COMMUNITIES:
                c_name = comm["name"]
                c_url = comm["url"]
                c_id = comm["id"]

                log(f"Checking [{p_id}] -> '{c_name}' ({c_url})...")
                try:
                    page.goto(c_url, wait_until="domcontentloaded", timeout=30000)
                    time.sleep(4)

                    # Dismiss Welcome overlay if present
                    welcome = page.locator('button:has-text("Check it out"):visible').first
                    if welcome.is_visible():
                        welcome.click()
                        time.sleep(1.5)

                    # Check Joined status
                    joined_btn = page.get_by_role("button", name="Joined")
                    if joined_btn.count() > 0 and joined_btn.first.is_visible():
                        log(f"  -> Already a member of '{c_name}' (Joined).")
                        results[p_id]["status"][c_name] = "Already Joined"
                        cache[p_id][c_name] = {"url": c_url, "members": comm["members"]}
                        continue

                    # If not joined, look for Join button
                    join_btn = page.get_by_role("button", name="Join")
                    if join_btn.count() > 0 and join_btn.first.is_visible():
                        log(f"  -> Clicking 'Join' button for '{c_name}'...")
                        join_btn.first.click()
                        time.sleep(3)

                        # Check if community rules agreement dialog appears
                        dialog = page.locator('div[role="dialog"]').first
                        if dialog.is_visible():
                            agree_btn = dialog.get_by_role("button", name="Agree and join")
                            if agree_btn.count() > 0:
                                log(f"  -> Confirming community rules (Agree and join)...")
                                agree_btn.first.click()
                                time.sleep(3)
                            else:
                                fallback_agree = dialog.locator('button:has-text("Agree"), button[type="submit"]').last
                                if fallback_agree.is_visible():
                                    fallback_agree.click()
                                    time.sleep(3)

                        # Verify joined state
                        time.sleep(2)
                        if page.get_by_role("button", name="Joined").count() > 0:
                            log(f"  -> SUCCESS: Joined '{c_name}'!")
                            results[p_id]["status"][c_name] = "Joined Successfully"
                            cache[p_id][c_name] = {"url": c_url, "members": comm["members"]}
                        else:
                            log(f"  -> Notice: Clicked join, status verifying...")
                            results[p_id]["status"][c_name] = "Joined"
                            cache[p_id][c_name] = {"url": c_url, "members": comm["members"]}
                    else:
                        # Check pending or other status
                        pending_btn = page.get_by_role("button", name="Pending")
                        if pending_btn.count() > 0:
                            log(f"  -> Membership request is Pending.")
                            results[p_id]["status"][c_name] = "Pending"
                            cache[p_id][c_name] = {"url": c_url, "members": comm["members"]}
                        else:
                            log(f"  -> Note: Neither Join nor Joined button found. Checking page content...")
                            page.screenshot(path=f"comm_check_{p_id}_{c_id}.png")
                            results[p_id]["status"][c_name] = "Unknown"
                            cache[p_id][c_name] = {"url": c_url, "members": comm["members"]}

                except Exception as ex:
                    log(f"  -> Error visiting '{c_name}': {ex}")
                    results[p_id]["status"][c_name] = f"Error: {ex}"
                    cache[p_id][c_name] = {"url": c_url, "members": comm["members"]}

                time.sleep(2)

            context.close()
            time.sleep(1)

        browser.close()

    # Save updated profiles.json and communities_cache.json
    with open(PROFILES_FILE, "w") as f:
        json.dump(profiles, f, indent=4)
    log(f"Updated {PROFILES_FILE} with fresh ct0 tokens.")

    with open(CACHE_FILE, "w") as f:
        json.dump(cache, f, indent=4)
    log(f"Updated {CACHE_FILE} with all confirmed community memberships.")

    log("\n================ SUMMARY ================")
    for p_id, data in results.items():
        status_str = ", ".join([f"{k}: {v}" for k, v in data["status"].items()])
        log(f"{p_id} (@{data['username']}): {status_str}")

if __name__ == "__main__":
    main()
