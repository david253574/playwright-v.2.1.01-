"""
threads_engine.example_usage
----------------------------
Demonstration script showing how to use the Threads stealth engine:
1. Initialize configuration with residential proxy & hardware alignment
2. Inject Meta SSO tokens (sessionid, datr, csrftoken, mid, ig_did)
3. Launch via rebrowser-playwright context
4. Perform humanized interaction (Bezier curve mouse movements, natural keystrokes)
"""

import asyncio
import os
import sys

# Ensure workspace root is in path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from threads_engine.config import ThreadsEngineConfig, ProxyConfig, MetaTokens
from threads_engine.client import ThreadsClient


async def main():
    # 1. Setup residential proxy (replace with real credentials)
    proxy = ProxyConfig(
        server="http://127.0.0.1:8888",  # Or your residential gateway
        username=None,
        password=None
    )

    # 2. Meta SSO credentials
    tokens = MetaTokens(
        sessionid="YOUR_SESSION_ID",
        datr="YOUR_DATR_COOKIE",
        csrftoken="YOUR_CSRF_TOKEN",
        mid="YOUR_MACHINE_ID",
        ig_did="YOUR_IG_DEVICE_ID"
    )

    config = ThreadsEngineConfig(
        proxy=None,  # Set to proxy when available
        headless=False  # Run visible or in XVFB
    )

    client = ThreadsClient(config)

    print("Launching Threads stealth engine via rebrowser-playwright...")
    page = await client.start(
        tokens=tokens if tokens.sessionid != "YOUR_SESSION_ID" else None
    )

    print("Navigating to Meta Threads...")
    await client.navigate_to_threads()

    # Example: Humanized interaction
    # search_input = page.locator('input[placeholder="Search"]')
    # if await search_input.is_visible():
    #     print("Interacting via humanized input...")
    #     await client.type(search_input, "technology")
    
    print("Session ready. Closing engine...")
    await client.close()
    print("Engine closed cleanly.")


if __name__ == "__main__":
    # Run example
    # asyncio.run(main())
    print("Run with: python -m threads_engine.example_usage")
