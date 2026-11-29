"""
threads_engine.client
---------------------
Production-grade orchestrator for Meta Threads stealth automation.
Coordinates rebrowser-playwright context launching, dynamic version alignment,
asymmetric biometric inputs, and Meta SSO token rotation.
"""

import logging
import asyncio
import os
from typing import Optional, Dict, Callable, List, Any
from rebrowser_playwright.async_api import BrowserContext, Page, Locator

logger = logging.getLogger("threads_engine.client")

from threads_engine.config import ThreadsEngineConfig, ProxyConfig, MetaTokens
from threads_engine.browser.launcher import ThreadsBrowserFactory
from threads_engine.input.input_manager import InputManager
from threads_engine.session.meta_auth import MetaAuthHandler
from threads_engine.session.storage import SessionStorageManager
from threads_engine.flows.composer import ComposerFlow
from threads_engine.flows.messages import MessagesFlow
from threads_engine.flows.profile import ProfileFlow
from threads_engine.flows.health import AccountHealthFlow, HealthStatus


class ThreadsClient:
    """
    High-level automation client for Meta Threads.
    Completely isolated from legacy Twitter/X components.
    """

    def __init__(self, config: Optional[ThreadsEngineConfig] = None):
        self.config = config or ThreadsEngineConfig()
        self.factory = ThreadsBrowserFactory(self.config)
        self.context: Optional[BrowserContext] = None
        self.page: Optional[Page] = None
        self.input: Optional[InputManager] = None
        self.auth: Optional[MetaAuthHandler] = None
        self.storage: Optional[SessionStorageManager] = None
        self.composer: Optional[ComposerFlow] = None
        self.messages: Optional[MessagesFlow] = None
        self.profile: Optional[ProfileFlow] = None
        self.health: Optional[AccountHealthFlow] = None

    async def start(
        self,
        account_id: str = "default",
        user_data_dir: Optional[str] = None,
        proxy: Optional[ProxyConfig] = None,
        tokens: Optional[MetaTokens] = None,
        headless: Optional[bool] = None,
        on_token_rotate: Optional[Callable[[Dict[str, str]], None]] = None,
    ) -> Page:
        """
        Initializes the stealth browser context, applies hardware acceleration,
        binds residential proxy, and injects Meta SSO credentials with rotation tracking.
        """
        # Launch persistent context with account isolation
        self.context = await self.factory.launch(
            account_id=account_id,
            user_data_dir=user_data_dir,
            proxy=proxy,
            headless=headless,
        )

        # Initialize session managers with rotation listener
        self.auth = MetaAuthHandler(self.context, on_token_rotate=on_token_rotate)
        self.storage = SessionStorageManager(self.context)

        # Inject SSO tokens before navigating if provided
        if tokens:
            await self.auth.inject_sso_tokens(tokens)

        # Acquire primary page
        self.page = await self.factory.get_default_page()

        # Seed IndexedDB scaffolding to eliminate empty database anomaly
        await self.storage.ensure_indexeddb_scaffolding(self.page)

        # Initialize biometric input controller
        self.input = InputManager(self.page, self.config.timing)
        self.composer = ComposerFlow(self.page, self.input)
        self.messages = MessagesFlow(self.page, self.input)
        self.profile = ProfileFlow(self.page, self.input)
        self.health = AccountHealthFlow(self.page, self.input)

        return self.page

    async def navigate_to_threads(self, wait_until: str = "commit"):
        """Navigates to Meta Threads base URL and stabilizes for SPA hydration."""
        if not self.page:
            raise RuntimeError("Client not started. Call await client.start() first.")
        await self.page.goto(self.config.threads_base_url, wait_until=wait_until)
        await asyncio.sleep(3.0)

    async def click(self, locator: Locator):
        """Dispatches an organic human click with Bezier curve trajectory and viewport validation."""
        if not self.input:
            raise RuntimeError("Input manager not initialized.")
        await self.input.click(locator)

    async def type(self, locator: Locator, text: str, clear_existing: bool = True):
        """Types text using organic flight times (50ms - 180ms), Shift handling, and emoji support."""
        if not self.input:
            raise RuntimeError("Input manager not initialized.")
        await self.input.type(locator, text, clear_existing=clear_existing)

    async def post(
        self,
        text: str,
        topic: Optional[str] = None,
        media_files: Optional[List[str]] = None,
    ) -> bool:
        """
        High-level wrapper to compose and publish a thread:
        Clicks 'New thread', types content via Lexical editor, attaches media, and submits.
        """
        if not self.composer:
            raise RuntimeError("Composer flow not initialized. Call await client.start() first.")
        return await self.composer.create_thread(
            text=text, topic=topic, media_files=media_files
        )

    async def get_message_requests(self) -> List[Dict]:
        """
        Navigates to Message Requests, dismisses any modal prompts, and returns
        a list of pending message requests.
        """
        if not self.messages:
            raise RuntimeError("Messages flow not initialized. Call await client.start() first.")
        await self.messages.navigate_to_requests()
        return await self.messages.get_pending_requests()

    async def reply_to_message_request(
        self,
        request,
        reply_text: str,
        accept_first: bool = True,
    ) -> bool:
        """
        Accepts and replies to an incoming message request using organic biometrics.
        """
        if not self.messages:
            raise RuntimeError("Messages flow not initialized. Call await client.start() first.")
        return await self.messages.reply_to_request(
            request=request,
            reply_text=reply_text,
            accept_first=accept_first,
        )

    async def auto_reply_message_requests(
        self,
        max_requests: int = 10,
        model: str = "qwen2.5:0.5b",
        custom_prompt: Optional[str] = None,
        links: Optional[List[str]] = None,
    ) -> List[Dict]:
        """
        Scans all pending message requests, uses Ollama to generate in-character replies
        with reshuffled promo links, accepts each request, and delivers replies.
        """
        if not self.messages:
            raise RuntimeError("Messages flow not initialized. Call await client.start() first.")
        return await self.messages.auto_reply_pending_requests(
            max_requests=max_requests,
            model=model,
            custom_prompt=custom_prompt,
            links=links,
        )

    async def send_direct_message(self, text: str) -> bool:
        """
        Types and sends a message into the currently open conversation thread.
        """
        if not self.messages:
            raise RuntimeError("Messages flow not initialized. Call await client.start() first.")
        return await self.messages.send_message(text)

    async def edit_profile(
        self,
        username: Optional[str] = None,
        bio: Optional[str] = None,
        profile_picture: Optional[str] = None,
    ) -> bool:
        """
        Updates the user profile (avatar and/or bio) using organic biometrics.
        """
        if not self.profile:
            raise RuntimeError("Profile flow not initialized. Call await client.start() first.")
        return await self.profile.edit_profile(
            username=username,
            bio=bio,
            profile_picture=profile_picture,
        )

    async def join_community(self, community_tag_or_url: str = "datingthreads") -> bool:
        """
        Navigates to the community page (e.g. datingthreads) and clicks 'Join' organically.
        Returns True if clicked or already a member.
        """
        if not self.page or not self.input:
            raise RuntimeError("Browser not started. Call await client.start() first.")

        if community_tag_or_url.startswith("http"):
            target_url = community_tag_or_url
        else:
            tag = community_tag_or_url.lstrip("#").strip()
            target_url = f"https://www.threads.com/search/?q={tag}&serp_type=tags&exact_match=false"

        logger.info("Navigating to community page: %s", target_url)
        await self.page.goto(target_url, timeout=45000, wait_until="commit")
        await asyncio.sleep(2.0)

        # Look for Join button directly or in header with wait_for
        join_btn = self.page.locator('div[id="barcelona-header"] div[role="button"]:has-text("Join"), div[role="button"]:has(div:text-is("Join")), div[role="button"]:text-is("Join"), button:has-text("Join")').first
        try:
            await join_btn.wait_for(state="visible", timeout=7000)
            logger.info("Found Join button, clicking with biometric input...")
            await self.input.click(join_btn)
            await asyncio.sleep(2.5)
            return True
        except Exception:
            pass

        # Fallback inspection across all role=button elements
        buttons = await self.page.locator('div[role="button"]').all()
        for b in buttons:
            try:
                t = (await b.text_content()).strip()
                if t == "Join":
                    logger.info("Found Join button in buttons pool, clicking with biometric input...")
                    await self.input.click(b)
                    await asyncio.sleep(2.5)
                    return True
            except Exception:
                pass

        logger.info("Join button not found; account may already be a community member.")
        return True

    async def check_account_health(self, username: Optional[str] = None) -> Dict[str, Any]:
        """
        Runs an organic health and flag verification on the active Threads account:
        Detects if account is Active, Suspended/Disabled, under Checkpoint, Action Blocked, or Expired.
        """
        if not self.health:
            raise RuntimeError("Health flow not initialized. Call await client.start() first.")
        return await self.health.check_health(username=username)

    async def save_session(self, filepath: str):
        """Saves current cookies and storage state to disk."""
        if not self.storage:
            raise RuntimeError("Storage manager not initialized.")
        await self.storage.export_storage_state(filepath)

    async def close(self):
        """Closes browser context and cleans up runtime."""
        await self.factory.close()
        self.context = None
        self.page = None
        self.input = None
        self.auth = None
        self.storage = None
        self.composer = None
        self.messages = None
        self.profile = None
        self.health = None
