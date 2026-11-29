"""
threads_engine.test_profile_live
--------------------------------
Live verification test for updating Meta Threads user profile (avatar and bio).
Uses authentic session credentials to test the complete end-to-end flow.
"""

import asyncio
import os
import sys
import logging
from PIL import Image

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from threads_engine.client import ThreadsClient
from threads_engine.config import MetaTokens

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(name)s: %(message)s")
logger = logging.getLogger("test_profile_live")


def ensure_sample_avatar(path: str = "threads_engine/storage/test_avatar.png") -> str:
    """Ensures a clean 256x256 test avatar image exists."""
    os.makedirs(os.path.dirname(path), exist_ok=True)
    if not os.path.exists(path):
        img = Image.new("RGB", (256, 256), color=(41, 128, 185))
        img.save(path)
    return os.path.abspath(path)


async def main():
    logger.info("=== Starting Live Threads Profile Editing Verification ===")

    avatar_path = ensure_sample_avatar()
    test_bio = "Automation engineer & reliability specialist. Testing Threads API 🚀"

    tokens = MetaTokens(
        sessionid="74921575759%3AXHnvqmFhysbnzX%3A14%3AAYnoxkZQDcZ_Fs9rk1l3_PGcq4q3vb9TcKUVkaddYg",
        csrftoken="D4kCUpalWtfCX0NhGa6gR7eXb22zNlrR",
        ds_user_id="74921575759",
        ig_did="FEC8D6CE-A63F-4285-872F-87607DD513B6",
        mid="avB6MAAEAAExE8tRMzlSbII5cuXT",
        ps_l="1",
        ps_n="1",
    )

    client = ThreadsClient()
    try:
        page = await client.start(
            account_id="74921575759",
            tokens=tokens,
            headless=True,
        )

        logger.info("[Step 1] Navigating to user profile (@amy_ande001)...")
        await client.profile.navigate_to_profile(username="amy_ande001")

        logger.info("[Step 2] Opening 'Edit profile' dialog...")
        await client.profile.open_edit_profile_dialog()

        logger.info("[Step 3] Uploading profile picture...")
        await client.profile.set_profile_picture(avatar_path)

        logger.info("[Step 4] Updating profile bio...")
        await client.profile.set_bio(test_bio)

        logger.info("[Step 5] Saving profile changes...")
        await client.profile.save_changes()

        # Capture post-update state
        await asyncio.sleep(2.0)
        screenshot_path = "threads_engine/storage/profile_updated_live.png"
        await page.screenshot(path=screenshot_path)
        logger.info("Saved post-update profile screenshot: %s", screenshot_path)

        logger.info("=== Profile Update Verification Completed Successfully! ===")

    finally:
        await client.close()


if __name__ == "__main__":
    asyncio.run(main())
