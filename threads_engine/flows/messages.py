"""
threads_engine.flows.messages
-----------------------------
High-level operational flow for inspecting, accepting, and replying to
Message Requests and direct messages on Meta Threads.
Uses authentic DOM bindings matching Meta's 'Barcelona' messaging architecture.
Strictly drives all user actions through the biometric InputManager (Bezier clicks & human typing).
"""

import asyncio
import logging
import random
from typing import List, Optional, Dict, Union
from rebrowser_playwright.async_api import Page, Locator

from threads_engine.input.input_manager import InputManager

logger = logging.getLogger("threads_engine.flows.messages")


class MessagesFlow:
    """
    Automates navigating to Message Requests, dismissing onboarding/educational dialogs,
    inspecting incoming requests, accepting them, and sending humanized replies.
    """

    MESSAGES_BASE_URL = "https://www.threads.net/messages"
    REQUESTS_URL = "https://www.threads.net/messages/requests"
    HIDDEN_REQUESTS_URL = "https://www.threads.net/messages/hidden"

    # Selectors for onboarding and informational prompts
    MODAL_DISMISS_SELECTORS = [
        # Educational modal: "How message requests work" -> OK
        'div[role="button"]:has(div:text-is("OK"))',
        'div[role="button"]:has-text("OK")',
        'button:has-text("OK")',
        # Web DM announcement: "Direct messages have arrived on web" -> Continue
        'div[role="button"]:has(div:text-is("Continue"))',
        'div[role="button"]:has-text("Continue")',
        'button:has-text("Continue")',
    ]

    # Requests container & items
    REQUESTS_CONTAINER = 'div[data-pagelet="threads_messages_0"], div[aria-label="Column body"]'
    EMPTY_REQUESTS_MARKER = 'span:has-text("Messages from people you don\'t follow will appear here")'

    REQUEST_ITEM_SELECTORS = [
        'div[data-pagelet="threads_messages_0"] a[href*="/messages/t/"]',
        'div[data-pagelet="threads_messages_0"] div[role="listitem"]',
        'div[data-pagelet="threads_messages_0"] div[role="button"]:has(img)',
        'div[aria-label="Column body"] a[href*="/messages/t/"]',
    ]

    # Conversation action buttons when viewing a request
    ACCEPT_BUTTON_SELECTORS = [
        'div[role="button"]:has(div:text-is("Accept"))',
        'div[role="button"]:has-text("Accept")',
        'button:has-text("Accept")',
    ]

    DELETE_BUTTON_SELECTORS = [
        'div[role="button"]:has(div:text-is("Delete"))',
        'div[role="button"]:has-text("Delete")',
        'button:has-text("Delete")',
    ]

    BLOCK_BUTTON_SELECTORS = [
        'div[role="button"]:has(div:text-is("Block"))',
        'div[role="button"]:has-text("Block")',
        'button:has-text("Block")',
    ]

    # DM text input selectors (Lexical contenteditable editor or textarea/input)
    MESSAGE_INPUT_SELECTORS = [
        'div[data-lexical-editor="true"][role="textbox"]',
        'div[contenteditable="true"][role="textbox"]',
        'div[aria-placeholder*="Message"][role="textbox"]',
        'div[aria-label*="Message"][role="textbox"]',
        'textarea[placeholder*="Message"]',
        'input[placeholder*="Message"]',
    ]

    # Send button selectors (if not using Enter key)
    SEND_BUTTON_SELECTORS = [
        'div[role="button"]:has(div:text-is("Send"))',
        'div[role="button"]:has-text("Send")',
        'button:has-text("Send")',
        'div[role="button"]:has(svg[aria-label="Send"])',
    ]

    def __init__(self, page: Page, input_mgr: InputManager):
        self.page = page
        self.input = input_mgr

    async def dismiss_modals(self, max_attempts: int = 3) -> bool:
        """
        Detects and organically dismisses Meta's educational modals and web DM announcements
        such as 'How message requests work' or 'Direct messages have arrived on web'.
        """
        dismissed_any = False
        for _ in range(max_attempts):
            found_modal = False
            for selector in self.MODAL_DISMISS_SELECTORS:
                btn = self.page.locator(selector).first
                if await btn.count() > 0 and await btn.is_visible():
                    logger.info("Found informational modal button: %s. Clicking organically...", selector)
                    try:
                        await self.input.click(btn)
                        dismissed_any = True
                        found_modal = True
                        await asyncio.sleep(random.uniform(0.6, 1.2))
                    except Exception as e:
                        logger.warning("Failed to click modal button via Bezier mouse: %s. Attempting fallback click.", e)
                        try:
                            await btn.click(timeout=3000)
                            dismissed_any = True
                            found_modal = True
                        except Exception:
                            pass
                    break  # Check again in next iteration
            if not found_modal:
                break
        return dismissed_any

    async def navigate_to_requests(self, wait_until: str = "networkidle") -> None:
        """
        Navigates to Meta Threads Message Requests tab (/messages/requests),
        dismisses any introductory modals, and confirms the column body is loaded.
        """
        logger.info("Navigating to Message Requests: %s", self.REQUESTS_URL)
        await self.page.goto(self.REQUESTS_URL, wait_until=wait_until)
        await asyncio.sleep(random.uniform(0.8, 1.5))
        await self.dismiss_modals()

    async def navigate_to_inbox(self, wait_until: str = "networkidle") -> None:
        """
        Navigates to Meta Threads primary Inbox (/messages)
        and dismisses any introductory modals.
        """
        logger.info("Navigating to Inbox: %s", self.MESSAGES_BASE_URL)
        await self.page.goto(self.MESSAGES_BASE_URL, wait_until=wait_until)
        await asyncio.sleep(random.uniform(0.8, 1.5))
        await self.dismiss_modals()

    async def get_pending_requests(self) -> List[Dict]:
        """
        Inspects the Message Requests list and extracts metadata for all pending requests.
        Returns a list of dicts with keys: 'username', 'preview', 'href', 'locator'.
        Returns an empty list if there are no pending requests.
        """
        await self.dismiss_modals()

        # Check for empty state banner
        empty_loc = self.page.locator(self.EMPTY_REQUESTS_MARKER).first
        if await empty_loc.count() > 0 and await empty_loc.is_visible():
            logger.info("Message Requests inbox is currently empty (0 pending requests).")
            return []

        # Find items
        items = []
        for sel in self.REQUEST_ITEM_SELECTORS:
            locators = self.page.locator(sel)
            count = await locators.count()
            if count > 0:
                for i in range(count):
                    item = locators.nth(i)
                    if await item.is_visible():
                        # Extract inner text preview and link
                        href = await item.get_attribute("href") or ""
                        raw_text = (await item.inner_text()).strip()
                        lines = [l.strip() for l in raw_text.split("\n") if l.strip()]
                        username = lines[0] if lines else "unknown"
                        preview = lines[1] if len(lines) > 1 else ""
                        items.append({
                            "username": username,
                            "preview": preview,
                            "href": href,
                            "locator": item,
                        })
                if items:
                    break

        logger.info("Discovered %d pending message request(s).", len(items))
        return items

    async def open_request(self, request: Union[int, Dict, Locator]) -> bool:
        """
        Organic Bezier click to open a message request conversation.
        Accepts:
        - integer index (e.g. 0 for the first request)
        - dict returned by get_pending_requests()
        - direct Locator to the request item
        """
        target_locator: Optional[Locator] = None

        if isinstance(request, int):
            requests = await self.get_pending_requests()
            if not requests:
                logger.warning("No pending requests to open.")
                return False
            if request >= len(requests):
                raise IndexError(f"Request index {request} out of range (found {len(requests)}).")
            target_locator = requests[request]["locator"]
        elif isinstance(request, dict) and "locator" in request:
            target_locator = request["locator"]
        elif isinstance(request, Locator):
            target_locator = request
        else:
            raise ValueError(f"Invalid request identifier: {type(request)}")

        logger.info("Opening message request via organic Bezier click...")
        await self.input.click(target_locator)
        await asyncio.sleep(random.uniform(1.0, 2.0))
        await self.dismiss_modals()
        return True

    async def accept_request(self) -> bool:
        """
        Finds and clicks the 'Accept' button for a message request.
        Moves the conversation into the primary inbox and unlocks the reply composer.
        """
        for sel in self.ACCEPT_BUTTON_SELECTORS:
            btn = self.page.locator(sel).first
            if await btn.count() > 0 and await btn.is_visible():
                logger.info("Accepting message request using button: %s", sel)
                await self.input.click(btn)
                await asyncio.sleep(random.uniform(1.2, 2.2))
                return True

        logger.info("No visible 'Accept' button found. Request may already be accepted or active.")
        return False

    async def delete_request(self) -> bool:
        """
        Finds and clicks the 'Delete' button to decline and discard a message request.
        """
        for sel in self.DELETE_BUTTON_SELECTORS:
            btn = self.page.locator(sel).first
            if await btn.count() > 0 and await btn.is_visible():
                logger.info("Deleting message request using button: %s", sel)
                await self.input.click(btn)
                await asyncio.sleep(random.uniform(0.8, 1.5))
                # Confirm if a confirmation modal appears
                confirm_btn = self.page.locator('div[role="button"]:has-text("Delete"), button:has-text("Delete")').last
                if await confirm_btn.count() > 0 and await confirm_btn.is_visible():
                    await self.input.click(confirm_btn)
                    await asyncio.sleep(random.uniform(0.8, 1.5))
                return True

        logger.warning("No visible 'Delete' button found.")
        return False

    async def block_sender(self) -> bool:
        """
        Finds and clicks the 'Block' button to block the sender of a message request.
        """
        for sel in self.BLOCK_BUTTON_SELECTORS:
            btn = self.page.locator(sel).first
            if await btn.count() > 0 and await btn.is_visible():
                logger.info("Blocking sender using button: %s", sel)
                await self.input.click(btn)
                await asyncio.sleep(random.uniform(0.8, 1.5))
                confirm_btn = self.page.locator('div[role="button"]:has-text("Block"), button:has-text("Block")').last
                if await confirm_btn.count() > 0 and await confirm_btn.is_visible():
                    await self.input.click(confirm_btn)
                    await asyncio.sleep(random.uniform(0.8, 1.5))
                return True

        logger.warning("No visible 'Block' button found.")
        return False

    async def send_message(self, text: str, wait_timeout_ms: int = 15000) -> bool:
        """
        Focuses the conversation message composer, types the reply text using
        organic flight times (insert_text character-by-character to prevent Lexical caret jumps),
        and submits via Enter key or Send button.
        """
        # Locate active message input
        input_loc: Optional[Locator] = None
        for sel in self.MESSAGE_INPUT_SELECTORS:
            loc = self.page.locator(sel).first
            if await loc.count() > 0 and await loc.is_visible():
                input_loc = loc
                break

        if not input_loc:
            # Fallback search inside role="main" or conversation container
            fallback = self.page.locator('div[role="main"] div[contenteditable="true"]').first
            if await fallback.count() > 0 and await fallback.is_visible():
                input_loc = fallback

        if not input_loc:
            raise RuntimeError("Could not find visible message composition input in the active conversation.")

        logger.info("Focusing message input and typing reply text (%d characters)...", len(text))
        # Organic click to establish focus
        await self.input.click(input_loc)
        await asyncio.sleep(random.uniform(0.15, 0.35))

        # Humanized typing
        await self.input.type(input_loc, text, clear_existing=False)
        await asyncio.sleep(random.uniform(0.3, 0.6))

        # Check for visible Send button
        send_btn: Optional[Locator] = None
        for sel in self.SEND_BUTTON_SELECTORS:
            btn = self.page.locator(sel).first
            if await btn.count() > 0 and await btn.is_visible():
                send_btn = btn
                break

        if send_btn:
            logger.info("Clicking Send button organically...")
            await self.input.click(send_btn)
        else:
            logger.info("Dispatching message via Enter key...")
            await self.page.keyboard.press("Enter")

        # Allow network dispatch time
        await asyncio.sleep(random.uniform(1.0, 2.0))
        return True

    async def reply_to_request(
        self,
        request: Union[int, Dict, Locator],
        reply_text: str,
        accept_first: bool = True,
    ) -> bool:
        """
        Complete end-to-end automation routine:
        1. Opens the message request.
        2. Accepts the request if requested and button is present.
        3. Types and sends the reply using biometric humanization.
        """
        opened = await self.open_request(request)
        if not opened:
            return False

        if accept_first:
            await self.accept_request()
            await asyncio.sleep(random.uniform(0.5, 1.0))

        return await self.send_message(reply_text)

    async def auto_reply_pending_requests(
        self,
        max_requests: int = 10,
        model: str = "qwen2.5:0.5b",
        custom_prompt: Optional[str] = None,
        links: Optional[List[str]] = None,
    ) -> List[Dict]:
        """
        Scans all pending message requests, uses Ollama to generate an in-character flirty reply
        with a reshuffled promotional link, accepts the request, and dispatches the reply organically.
        Returns a list of result dicts: [{'username': ..., 'incoming': ..., 'reply': ..., 'link': ..., 'success': bool}]
        """
        from threads_engine.flows.ai_responder import OllamaThreadsResponder
        responder = OllamaThreadsResponder(model=model, system_prompt=custom_prompt, links=links)

        await self.navigate_to_requests()
        requests = await self.get_pending_requests()
        if not requests:
            logger.info("No message requests to auto-reply.")
            return []

        results = []
        target_requests = requests[:max_requests]
        for idx, req in enumerate(target_requests):
            username = req.get("username", "unknown")
            preview = req.get("preview", "")
            logger.info("Processing request #%d from @%s: '%s'", idx + 1, username, preview)

            ai_res = responder.generate_reply(incoming_message=preview)
            reply_text = ai_res["reply"]
            used_link = ai_res["link"]

            try:
                success = await self.reply_to_request(req, reply_text, accept_first=True)
                results.append({
                    "username": username,
                    "incoming": preview,
                    "reply": reply_text,
                    "link": used_link,
                    "source": ai_res.get("source"),
                    "success": success,
                })
                # Natural cognitive pause between processing requests
                await asyncio.sleep(random.uniform(2.5, 5.0))
                # Navigate back to requests for the next item if more remain
                if idx < len(target_requests) - 1:
                    await self.navigate_to_requests()
            except Exception as e:
                logger.error("Failed to auto-reply to @%s: %s", username, e)
                results.append({
                    "username": username,
                    "incoming": preview,
                    "reply": reply_text,
                    "link": used_link,
                    "success": False,
                    "error": str(e),
                })

        return results
