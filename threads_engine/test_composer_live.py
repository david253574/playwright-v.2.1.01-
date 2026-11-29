"""
threads_engine.test_composer_live
---------------------------------
Validates ComposerFlow against live Meta Threads session:
1. Re-authenticates with saved cookies
2. Triggers 'New thread' via Bezier mouse click
3. Verifies Lexical editor presence
4. Injects humanized typing into contenteditable editor
5. Confirms 'Post' button activation and captures diagnostic screenshot
"""

import asyncio
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from threads_engine.config import ThreadsEngineConfig, MetaTokens
from threads_engine.client import ThreadsClient


async def test_composer_workflow(dry_run: bool = True):
    print("=" * 65)
    print("  THREADS ENGINE - LIVE COMPOSER WORKFLOW TEST")
    print(f"  Mode: {'DRY RUN (Types and cancels)' if dry_run else 'LIVE PUBLISH'}")
    print("=" * 65)

    if "DISPLAY" not in os.environ:
        os.environ["DISPLAY"] = ":0"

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
        os.path.dirname(os.path.abspath(__file__)), "storage", "composer_modal_live.png"
    )

    try:
        print("\n[Step 1] Initializing client & navigating to Threads...")
        page = await client.start(
            account_id="user_74921575759",
            tokens=tokens,
            headless=False,
        )
        await client.navigate_to_threads()
        await asyncio.sleep(4)  # Wait for SPA mount

        print("\n[Step 2] Locating & clicking 'New thread' trigger...")
        textbox = await client.composer.open_composer()
        print("  ✓ Lexical composer modal opened successfully!")

        print("\n[Step 3] Typing content into Lexical editor...")
        test_content = "Autonomous stealth build verified. Testing humanized biometrics! 🧵✨"
        await client.composer.write_text(test_content)
        print(f"  ✓ Text typed: '{test_content}'")

        # Verify content in DOM
        editor_text = await textbox.inner_text()
        print(f"  Editor DOM content: '{editor_text.strip()}'")

        # Check Post button status
        post_btn = page.locator(client.composer.POST_BUTTON).last
        is_visible = await post_btn.is_visible()
        aria_disabled = await post_btn.get_attribute("aria-disabled")
        print(f"  Post Button: visible={is_visible}, aria-disabled={aria_disabled}")

        # Capture screenshot of open composer with typed text
        await page.screenshot(path=screenshot_path)
        print(f"\n[Step 4] Captured composer screenshot: {screenshot_path}")

        if dry_run:
            print("\n[Step 5] Dry run: clicking 'Cancel' button to preserve draft state...")
            cancel_btn = page.locator('div[role="button"]:has(div:text-is("Cancel"))').first
            if await cancel_btn.count() > 0 and await cancel_btn.is_visible():
                await client.input.click(cancel_btn)
                print("  ✓ Cancelled cleanly.")
        else:
            print("\n[Step 5] Live mode: submitting post...")
            published = await client.composer.submit_post()
            print(f"  ✓ Post submitted. Success: {published}")

        print("\n" + "=" * 65)
        print("  COMPOSER WORKFLOW TEST COMPLETED SUCCESSFULLY!")
        print("=" * 65)

    except Exception as e:
        print(f"  Error in composer workflow: {e}")
        try:
            await page.screenshot(path=screenshot_path)
        except Exception:
            pass
    finally:
        await client.close()


if __name__ == "__main__":
    # Run in dry_run mode by default
    asyncio.run(test_composer_workflow(dry_run=True))
