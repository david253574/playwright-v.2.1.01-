"""
threads_engine.test_threads_live
--------------------------------
Live authentication test for Meta Threads using injected SSO tokens.
Navigates to threads.net, verifies authenticated state indicators (navigation bar,
composer, profile hooks), and saves a diagnostic screenshot.
"""

import asyncio
import os
import sys

# Ensure workspace root is in path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from threads_engine.config import ThreadsEngineConfig, MetaTokens
from threads_engine.client import ThreadsClient


async def run_live_test():
    print("=" * 65)
    print("  THREADS ENGINE - LIVE AUTHENTICATION TEST")
    print("=" * 65)

    if "DISPLAY" not in os.environ:
        os.environ["DISPLAY"] = ":0"

    # User provided token matrix
    tokens = MetaTokens(
        sessionid="74921575759%3AXHnvqmFhysbnzX%3A14%3AAYnoxkZQDcZ_Fs9rk1l3_PGcq4q3vb9TcKUVkaddYg",
        csrftoken="D4kCUpalWtfCX0NhGa6gR7eXb22zNlrR",
        ds_user_id="74921575759",
        ig_did="FEC8D6CE-A63F-4285-872F-87607DD513B6",
        mid="avB6MAAEAAExE8tRMzlSbII5cuXT",
        ps_l="1",
        ps_n="1",
    )

    config = ThreadsEngineConfig(headless=False)
    client = ThreadsClient(config)

    screenshot_path = os.path.join(
        os.path.dirname(os.path.abspath(__file__)), "storage", "threads_live_result.png"
    )

    print("\n[Step 1] Starting stealth client with account_id='user_74921575759'...")
    page = await client.start(
        account_id="user_74921575759",
        tokens=tokens,
        headless=False,
    )

    print("[Step 2] Navigating to https://www.threads.net/ ...")
    try:
        response = await page.goto(
            "https://www.threads.net/",
            wait_until="domcontentloaded",
            timeout=30000,
        )
        status_code = response.status if response else "Unknown"
        print(f"  HTTP Response Status: {status_code}")

        # Allow SPA hydration and WebSocket connection
        print("[Step 3] Waiting for Meta SPA hydration (5s)...")
        await asyncio.sleep(5)

        current_url = page.url
        title = await page.title()
        print(f"  Current URL: {current_url}")
        print(f"  Page Title : {title}")

        # Check for authentication markers vs login prompts vs checkpoints
        print("\n[Step 4] Checking Authentication Indicators in DOM...")

        # Markers for logged-in user
        composer_loc = page.locator('div[role="button"]:has-text("Start a thread"), div:has-text("What\'s new?")')
        composer_count = await composer_loc.count()

        nav_profile_loc = page.locator('a[href*="/@"]')
        profile_links = await nav_profile_loc.all_inner_texts() if await nav_profile_loc.count() > 0 else []

        nav_bar = page.locator('nav, div[role="navigation"]')
        has_nav = await nav_bar.count() > 0

        # Markers for unauthenticated state
        login_btn = page.locator('a:has-text("Log in"), button:has-text("Log in")')
        login_count = await login_btn.count()

        # Checkpoints / challenges
        is_challenge = "challenge" in current_url or "checkpoint" in current_url

        print(f"  - Navigation Bar Detected: {has_nav}")
        print(f"  - Composer Trigger Found : {composer_count > 0}")
        print(f"  - Profile Anchors Found  : {len(profile_links)} -> {profile_links[:3]}")
        print(f"  - 'Log In' Buttons Found : {login_count}")
        print(f"  - Challenge/Checkpoint   : {is_challenge}")

        # Capture diagnostic screenshot
        await page.screenshot(path=screenshot_path, full_page=False)
        print(f"\n[Step 5] Diagnostic Screenshot Saved: {screenshot_path}")

        # Inspect cookies currently stored
        current_cookies = await client.auth.extract_current_tokens()
        print("\n[Step 6] Current Context SSO Cookies:")
        for k, v in current_cookies.items():
            masked_val = v[:10] + "..." + v[-6:] if len(v) > 20 else v
            print(f"    {k:12}: {masked_val}")

        print("\n" + "=" * 65)
        if composer_count > 0 or len(profile_links) > 0:
            print("  STATUS: SUCCESS - Authenticated session confirmed!")
        elif is_challenge:
            print("  STATUS: CHECKPOINT - Meta requested account verification.")
        elif login_count > 0:
            print("  STATUS: UNBOUND - Meta did not bind sessionid; cookies may be expired or require matching datr/IP.")
        else:
            print("  STATUS: LOADED - Page loaded without explicit login barrier.")
        print("=" * 65)

    except Exception as e:
        print(f"  Error during live test: {e}")
        try:
            await page.screenshot(path=screenshot_path)
        except Exception:
            pass
    finally:
        await client.close()
        print("Browser context closed cleanly.")


if __name__ == "__main__":
    asyncio.run(run_live_test())
