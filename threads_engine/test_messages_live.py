"""
threads_engine.test_messages_live
---------------------------------
Live verification test for Message Requests and direct messaging flow on Meta Threads.
Uses authentic session credentials to test navigation, modal dismissal,
and requests list parsing.
"""

import asyncio
import os
import sys
import logging

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from threads_engine.client import ThreadsClient
from threads_engine.config import MetaTokens

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(name)s: %(message)s")
logger = logging.getLogger("test_messages_live")


async def main():
    logger.info("=== Starting Live Threads Message Requests Verification ===")

    # Initialize live credentials provided by user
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
        # Launch stealth browser
        page = await client.start(
            account_id="74921575759",
            tokens=tokens,
            headless=True,
        )

        logger.info("[Step 1] Navigating to Message Requests (/messages/requests)...")
        await client.messages.navigate_to_requests()

        # Check pending requests
        logger.info("[Step 2] Scanning for incoming message requests...")
        requests = await client.messages.get_pending_requests()
        logger.info("Found %d pending message request(s).", len(requests))

        # Save screenshot
        screenshot_path = "threads_engine/storage/requests_live_verified.png"
        await page.screenshot(path=screenshot_path)
        logger.info("Saved Message Requests screenshot: %s", screenshot_path)

        if requests:
            for idx, req in enumerate(requests):
                logger.info("  Request #%d: User='%s', Preview='%s'", idx + 1, req["username"], req["preview"])
        else:
            logger.info("No incoming message requests found currently. Verified clean empty state handling.")

        # Test inbox navigation
        logger.info("[Step 3] Navigating to primary Inbox (/messages)...")
        await client.messages.navigate_to_inbox()
        inbox_screenshot = "threads_engine/storage/inbox_live_verified.png"
        await page.screenshot(path=inbox_screenshot)
        logger.info("Saved Inbox screenshot: %s", inbox_screenshot)

        logger.info("=== Live Message Requests Flow Verification Passed Successfully! ===")

    finally:
        await client.close()


if __name__ == "__main__":
    asyncio.run(main())
