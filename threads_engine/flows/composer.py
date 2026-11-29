"""
threads_engine.flows.composer
-----------------------------
High-level operational flow for creating and publishing threads on Meta Threads.
Uses authentic DOM bindings matching Meta's 'Barcelona' Lexical editor architecture.
Strictly drives all user actions through the biometric InputManager (Bezier clicks & human typing).
"""

import asyncio
import os
import random
from typing import List, Optional, Dict
from rebrowser_playwright.async_api import Page, Locator, Response

from threads_engine.input.input_manager import InputManager


class ComposerFlow:
    """
    Automates opening the Threads composer, typing content into the Lexical editor,
    attaching media, and publishing posts using organic biometric kinetics.
    """

    # Precise selectors derived from Meta's live Barcelona web application DOM
    NEW_THREAD_BUTTONS = [
        'div[role="button"]:has(span:has-text("New thread"))',
        'div[role="button"]:has(svg[title="New thread"])',
        'div[role="button"]:has(svg:has(path[d^="M12 2a1 1 0 0 1 1 1v8h8"]))',
        'div[role="button"]:has-text("New thread")',
        'svg[viewBox="0 0 24 24"]:has(path[d^="M12 2a1 1 0 0 1 1 1v8h8"])',
        'svg path[d^="M12 2a1 1 0 0 1 1 1v8h8"]',
        'span:has-text("New thread")',
        'a[href="/"]:has(span:has-text("New thread"))',
    ]

    MODAL_DISMISS_SELECTORS = [
        'div[role="button"]:has(div:text-is("OK"))',
        'div[role="button"]:has-text("OK")',
        'button:has-text("OK")',
        'div[role="button"]:has(div:text-is("Continue"))',
        'div[role="button"]:has-text("Continue")',
        'button:has-text("Continue")',
        'div[role="button"]:has-text("Not now")',
        'button:has-text("Not now")',
        'div[role="button"]:has-text("Decline optional cookies")',
        'div[aria-label="Close"]',
    ]

    LEXICAL_TEXTBOX = (
        'div[data-barcelona-composer-body="true"] div[data-lexical-editor="true"][role="textbox"], '
        'div[data-lexical-editor="true"][role="textbox"], '
        'div[aria-placeholder="What’s new?"][role="textbox"], '
        'div[contenteditable="true"][role="textbox"]'
    )

    COMPOSER_CONTAINER = 'div[data-barcelona-composer-body="true"], h1:has-text("New thread")'

    POST_BUTTON = (
        'div[role="button"]:has(div:text-is("Post")), '
        'div[role="button"]:text-is("Post")'
    )

    TOPIC_INPUT = 'input[placeholder="Community or topic"]'

    ATTACH_MEDIA_INPUT = (
        'div[data-composer-attachment-toolbar="true"] input[type="file"], '
        'input[accept*="image/"][type="file"]'
    )

    def __init__(self, page: Page, input_mgr: InputManager):
        self.page = page
        self.input = input_mgr

    async def dismiss_modals(self, max_attempts: int = 2) -> bool:
        """Dismisses any overlays, educational prompts, or cookie dialogs."""
        dismissed = False
        for _ in range(max_attempts):
            for sel in self.MODAL_DISMISS_SELECTORS:
                btn = self.page.locator(sel).first
                try:
                    if await btn.count() > 0 and await btn.is_visible():
                        await btn.click(timeout=2000)
                        dismissed = True
                        await asyncio.sleep(0.5)
                        break
                except Exception:
                    pass
        return dismissed

    async def open_composer(self, timeout_ms: int = 15000) -> Locator:
        """
        Locates the 'New thread' trigger button on the navigation bar,
        waits for the Meta Threads SPA to hydrate, moves cursor along a Bezier path,
        clicks organically, and waits for the Lexical modal.
        """
        # 1. Dismiss any blocking dialogs
        await self.dismiss_modals()

        # 2. Check if the Lexical composer is ALREADY open
        existing_textbox = self.page.locator(self.LEXICAL_TEXTBOX).first
        try:
            if await existing_textbox.count() > 0 and await existing_textbox.is_visible():
                return existing_textbox
        except Exception:
            pass

        # 3. Wait for the 'New thread' trigger to appear and become visible
        start_time = asyncio.get_event_loop().time()
        trigger: Optional[Locator] = None

        while (asyncio.get_event_loop().time() - start_time) * 1000 < timeout_ms:
            for sel in self.NEW_THREAD_BUTTONS:
                loc = self.page.locator(sel).first
                try:
                    if await loc.count() > 0 and await loc.is_visible():
                        trigger = loc
                        break
                except Exception:
                    pass

            if trigger:
                break

            await asyncio.sleep(0.4)

        if not trigger:
            # Diagnostic screenshot before failing
            try:
                await self.page.screenshot(path="threads_engine/storage/composer_not_found_debug.png")
            except Exception:
                pass
            raise RuntimeError("Could not find visible 'New thread' button on the navigation bar within timeout.")

        # 4. Human approach and click
        try:
            await self.input.click(trigger)
        except Exception:
            # Fallback to direct click
            await trigger.click(timeout=4000)

        # 5. Wait for Barcelona Lexical composer container to mount
        textbox = self.page.locator(self.LEXICAL_TEXTBOX).first
        try:
            await textbox.wait_for(state="visible", timeout=12000)
        except Exception:
            # Fallback: if click on child failed to trigger modal, click ancestor [role="button"]
            parent_btn = trigger.locator('xpath=ancestor-or-self::div[@role="button"]').first
            if await parent_btn.count() > 0:
                await parent_btn.click(timeout=4000)
                await textbox.wait_for(state="visible", timeout=8000)
            else:
                raise

        await asyncio.sleep(random.uniform(0.15, 0.35))
        return textbox

    async def set_topic(self, topic: str):
        """Optionally sets a community or topic for the thread."""
        clean_topic = topic.lstrip("#").strip()
        topic_loc = self.page.locator(self.TOPIC_INPUT).first
        if await topic_loc.count() > 0 and await topic_loc.is_visible():
            await self.input.click(topic_loc)
            await self.input.type(topic_loc, clean_topic)
            await asyncio.sleep(random.uniform(0.6, 1.0))
            # Try clicking exact matching suggestion if visible, otherwise press Enter
            opt = self.page.locator(f'div[role="button"]:has-text("{clean_topic}"), div[role="option"]:has-text("{clean_topic}"), span:text-is("{clean_topic}")').first
            if await opt.count() > 0 and await opt.is_visible():
                await self.input.click(opt)
            else:
                await self.page.keyboard.press("Enter")
            await asyncio.sleep(random.uniform(0.3, 0.6))

    async def write_text(self, text: str, clear_existing: bool = True):
        """
        Focuses the Lexical contenteditable editor and types the message
        with randomized flight times (50ms - 180ms), Shift handling, and cognitive pauses.
        """
        textbox = self.page.locator(self.LEXICAL_TEXTBOX).first
        await textbox.wait_for(state="visible", timeout=8000)

        # Focus via human click directly inside editor boundary
        await self.input.click(textbox)
        await asyncio.sleep(random.uniform(0.12, 0.25))

        # Humanized typing into Lexical editor
        await self.input.type(textbox, text, clear_existing=clear_existing)
        await asyncio.sleep(random.uniform(0.25, 0.50))

    async def attach_media(self, file_paths: List[str]):
        """Attaches images or videos to the composer via the hidden file input."""
        for fp in file_paths:
            if not os.path.exists(fp):
                raise FileNotFoundError(f"Media file not found: {fp}")

        file_input = self.page.locator(self.ATTACH_MEDIA_INPUT).first
        if await file_input.count() == 0:
            raise RuntimeError("Attachment file input not found in composer toolbar.")

        await file_input.set_input_files(file_paths)
        # Allow time for client-side blob processing and preview thumbnail rendering
        await asyncio.sleep(random.uniform(1.2, 2.5))

    async def submit_post(self, wait_timeout_ms: int = 25000) -> bool:
        """
        Locates the exact 'Post' button inside the active composer dialog,
        waits for any media upload to finish, clicks organically, and confirms
        that Meta's publish mutation succeeds and the modal closes.
        """
        # 1. Scope strictly to the active composer dialog / modal container
        dialog = self.page.locator('div[role="dialog"], div[data-barcelona-composer-body="true"]').first
        await dialog.wait_for(state="visible", timeout=10000)

        # 2. Locate the exact 'Post' button (strictly NOT 'Post Options')
        post_btn = None
        for _ in range(25):  # Wait up to 10s for button to be available and enabled
            btns = await dialog.locator('div[role="button"], button').all()
            for b in btns:
                txt = (await b.inner_text()).strip()
                if txt == "Post":
                    post_btn = b
                    break
            if post_btn:
                # Check if it's currently disabled (e.g. while media is uploading)
                aria_disabled = await post_btn.get_attribute("aria-disabled")
                if aria_disabled != "true":
                    break
            await asyncio.sleep(0.4)

        if not post_btn:
            # Fallback to direct text-is selector inside dialog
            fallback_loc = dialog.locator('div[role="button"]:has(> div:text-is("Post")), div[role="button"]:text-is("Post")').first
            if await fallback_loc.count() > 0 and await fallback_loc.is_visible():
                post_btn = fallback_loc

        if not post_btn:
            raise RuntimeError("Could not find active 'Post' button inside composer dialog.")

        # 3. Set up publish response listener to track Meta publication endpoints
        post_response_future: asyncio.Future = asyncio.get_event_loop().create_future()

        def handle_response(response: Response):
            if not post_response_future.done():
                url = response.url
                if any(k in url for k in ["configure_text_post_app_feed", "configure_text_only_post", "media/configure", "graphql"]):
                    if response.status == 200:
                        post_response_future.set_result(True)

        self.page.on("response", handle_response)

        # 4. Human approach and click on 'Post'
        try:
            await self.input.click(post_btn)
        except Exception:
            await post_btn.click(timeout=5000)

        # 5. Wait for composer modal to close or response to confirm
        success = False
        start_time = asyncio.get_event_loop().time()
        while (asyncio.get_event_loop().time() - start_time) * 1000 < wait_timeout_ms:
            # Check if modal is gone or hidden
            try:
                is_vis = await dialog.is_visible()
                if not is_vis:
                    success = True
                    break
            except Exception:
                success = True
                break

            if post_response_future.done() and post_response_future.result():
                success = True
                break

            await asyncio.sleep(0.5)

        # Clean up response listener
        try:
            self.page.remove_listener("response", handle_response)
        except Exception:
            pass

        return success

    async def create_thread(
        self,
        text: str,
        topic: Optional[str] = None,
        media_files: Optional[List[str]] = None,
    ) -> bool:
        """
        Complete end-to-end flow:
        1. Click 'New thread' on navigation bar
        2. Set optional topic/community
        3. Type text organically into Lexical editor
        4. Attach optional media files
        5. Submit post and verify completion
        """
        await self.open_composer()

        if topic:
            await self.set_topic(topic)

        await self.write_text(text)

        if media_files:
            await self.attach_media(media_files)

        published = await self.submit_post()
        return published
