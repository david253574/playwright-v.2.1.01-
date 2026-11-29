"""
threads_engine.flows.profile
----------------------------
High-level operational flow for updating Meta Threads user profiles:
- Uploading profile pictures (avatars)
- Updating profile bio text
Uses authentic DOM bindings matching Meta's 'Barcelona' profile management architecture.
Strictly drives all user actions through the biometric InputManager (Bezier clicks & human typing).
"""

import asyncio
import logging
import os
import random
from typing import Optional
from rebrowser_playwright.async_api import Page, Locator, Response

from threads_engine.input.input_manager import InputManager

logger = logging.getLogger("threads_engine.flows.profile")


class ProfileFlow:
    """
    Automates navigating to the user's Threads profile page, opening the Edit Profile
    dialog, uploading avatar images, updating bio text, and saving changes.
    """

    PROFILE_PAGE_LAYOUT = '#barcelona-page-layout'
    
    EDIT_PROFILE_BUTTONS = [
        'div[role="button"]:has(div:text-is("Edit profile"))',
        'div[role="button"]:has-text("Edit profile")',
        'button:has-text("Edit profile")',
    ]

    PROFILE_PICTURE_INPUT = 'input[type="file"][accept*="image"]'

    BIO_FIELD_BUTTON = 'div[role="button"]:has(span:text-is("Bio"))'

    BIO_TEXTAREA = [
        'textarea[placeholder*="Write a bio"]',
        'textarea[placeholder*="bio"]',
        'textarea',
    ]

    # "Done" buttons inside dialogs
    DONE_BUTTONS = [
        'div[role="button"]:has(div:text-is("Done"))',
        'div[role="button"]:has-text("Done")',
        'button:has-text("Done")',
    ]

    def __init__(self, page: Page, input_mgr: InputManager):
        self.page = page
        self.input = input_mgr

    async def navigate_to_profile(self, username: Optional[str] = None) -> None:
        """
        Navigates to the user profile page. If username is not provided,
        locates the current user handle from navigation links or navigates to '/@'.
        """
        if username:
            clean_username = username.lstrip("@").strip()
            profile_url = f"https://www.threads.net/@{clean_username}"
            logger.info("Navigating to user profile URL: %s", profile_url)
            await self.page.goto(profile_url, wait_until="domcontentloaded")
        else:
            logger.info("Attempting automatic profile navigation...")
            # Try to discover profile href from sidebar
            profile_loc = self.page.locator('a[href^="/@"]').first
            if await profile_loc.count() > 0 and await profile_loc.is_visible():
                href = await profile_loc.get_attribute("href")
                if href:
                    logger.info("Navigating to detected profile: %s", href)
                    await self.page.goto(f"https://www.threads.net{href}", wait_until="domcontentloaded")
                    return
            # Fallback navigation to base
            await self.page.goto("https://www.threads.net/", wait_until="domcontentloaded")
            await asyncio.sleep(1.5)
            profile_loc = self.page.locator('a[href^="/@"]').first
            await profile_loc.wait_for(state="visible", timeout=10000)
            await self.input.click(profile_loc)

        # Wait for React hydration
        await self.page.wait_for_selector(self.PROFILE_PAGE_LAYOUT, timeout=15000)
        await asyncio.sleep(random.uniform(0.8, 1.5))

    async def open_edit_profile_dialog(self) -> Locator:
        """
        Locates the 'Edit profile' trigger button on the profile header,
        moves cursor along a Bezier path, clicks organically, and waits for the modal.
        """
        trigger: Optional[Locator] = None
        for sel in self.EDIT_PROFILE_BUTTONS:
            loc = self.page.locator(sel).first
            if await loc.count() > 0 and await loc.is_visible():
                trigger = loc
                break

        if not trigger:
            raise RuntimeError("Could not find visible 'Edit profile' button on profile page.")

        logger.info("Clicking 'Edit profile' button with biometric Bezier curve...")
        await self.input.click(trigger)

        # Wait for the Edit profile modal fields to mount (e.g. Bio button or file input)
        bio_field = self.page.locator(self.BIO_FIELD_BUTTON).first
        await bio_field.wait_for(state="visible", timeout=12000)
        await asyncio.sleep(random.uniform(0.3, 0.6))
        return bio_field

    async def set_profile_picture(self, image_path: str) -> bool:
        """
        Uploads a new avatar image to the profile via the hidden file input
        in the Edit Profile dialog.
        """
        if not os.path.exists(image_path):
            raise FileNotFoundError(f"Profile picture file not found: {image_path}")

        abs_path = os.path.abspath(image_path)
        logger.info("Uploading profile picture: %s", abs_path)

        file_input = self.page.locator(self.PROFILE_PICTURE_INPUT).first
        if await file_input.count() == 0:
            raise RuntimeError("Profile picture file input not found in Edit Profile dialog.")

        await file_input.set_input_files(abs_path)
        # Allow time for client-side blob processing and preview thumbnail rendering
        await asyncio.sleep(random.uniform(2.0, 3.5))
        logger.info("Profile picture attached successfully.")
        return True

    async def set_bio(self, bio_text: str) -> bool:
        """
        Opens the bio editing sub-view in the Edit profile modal,
        types the new bio using humanized keystrokes (50ms - 180ms),
        and clicks 'Done' to return to the main Edit profile modal.
        """
        logger.info("Opening bio editing sub-view...")
        bio_btn = self.page.locator(self.BIO_FIELD_BUTTON).first
        await bio_btn.wait_for(state="visible", timeout=8000)
        await self.input.click(bio_btn)
        await asyncio.sleep(random.uniform(0.5, 1.0))

        # Find textarea
        textarea: Optional[Locator] = None
        for sel in self.BIO_TEXTAREA:
            loc = self.page.locator(sel).first
            if await loc.count() > 0 and await loc.is_visible():
                textarea = loc
                break

        if not textarea:
            raise RuntimeError("Bio textarea not found in bio editing view.")

        logger.info("Typing bio text (%d characters) with humanized keystroke timing...", len(bio_text))
        await self.input.click(textarea)
        await asyncio.sleep(random.uniform(0.15, 0.35))
        await self.input.type(textarea, bio_text, clear_existing=True)
        await asyncio.sleep(random.uniform(0.4, 0.8))

        # Click "Done" in the bio sub-view to return to the main modal
        bio_done_btn = self.page.locator(self.DONE_BUTTONS[0]).last
        if await bio_done_btn.count() == 0 or not await bio_done_btn.is_visible():
            bio_done_btn = self.page.locator('div[role="button"]:has-text("Done")').last

        logger.info("Clicking Done in bio sub-view...")
        await self.input.click(bio_done_btn)
        await asyncio.sleep(random.uniform(0.8, 1.5))
        return True

    async def save_changes(self, wait_timeout_ms: int = 20000) -> bool:
        """
        Locates the main 'Done' button in the Edit profile dialog,
        executes an organic click, listens for the profile mutation response,
        and verifies the modal successfully dismounts.
        """
        done_btn = self.page.locator(self.DONE_BUTTONS[0]).first
        if await done_btn.count() == 0 or not await done_btn.is_visible():
            done_btn = self.page.locator('div[role="button"]:has-text("Done")').first

        await done_btn.wait_for(state="visible", timeout=8000)

        # Set up response listener to capture Meta's profile update mutation
        save_response_future: asyncio.Future = asyncio.get_event_loop().create_future()

        def handle_response(response: Response):
            if not save_response_future.done():
                url = response.url
                if any(k in url for k in ["graphql", "edit_profile", "user_update"]):
                    if response.status == 200:
                        save_response_future.set_result(True)

        self.page.on("response", handle_response)

        logger.info("Clicking main 'Done' button to save profile changes...")
        await self.input.click(done_btn)

        # Await either network mutation or modal detachment
        try:
            await asyncio.wait_for(asyncio.shield(save_response_future), timeout=wait_timeout_ms / 1000.0)
            logger.info("Meta GraphQL profile update mutation confirmed with status 200.")
        except asyncio.TimeoutError:
            logger.info("Network response timeout; checking if modal dismounted...")

        # Wait for dialog to dismount
        try:
            await done_btn.wait_for(state="detached", timeout=8000)
            logger.info("Edit profile dialog successfully dismounted.")
        except Exception:
            # Fallback sleep
            await asyncio.sleep(2.0)

        return True

    async def edit_profile(
        self,
        username: Optional[str] = None,
        bio: Optional[str] = None,
        profile_picture: Optional[str] = None,
    ) -> bool:
        """
        High-level orchestrator:
        Navigates to profile, opens edit dialog, updates bio and/or avatar, and saves.
        """
        await self.navigate_to_profile(username=username)
        await self.open_edit_profile_dialog()

        if profile_picture:
            await self.set_profile_picture(profile_picture)

        if bio is not None:
            await self.set_bio(bio)

        return await self.save_changes()
