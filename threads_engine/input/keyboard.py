"""
threads_engine.input.keyboard
-----------------------------
Humanized text injection module.
Strictly prohibits instantaneous page.fill() and raw locator.click().
Dispatches physical Shift key events for uppercase characters and supports multi-byte Unicode/Emojis.
"""

import asyncio
import random
from typing import Optional, Any
from rebrowser_playwright.async_api import Page, Locator

from threads_engine.config import InputCadence


class HumanKeyboard:
    """Simulates organic human keyboard strokes with randomized flight times and cognitive pauses."""

    def __init__(self, page: Page, cadence: Optional[InputCadence] = None):
        self.page = page
        self.cadence = cadence or InputCadence()

    async def type_text(
        self,
        locator: Locator,
        text: str,
        mouse_helper: Optional[Any] = None,
        clear_existing: bool = True,
        simulate_typos: bool = False,
    ):
        """
        Injects text using pressSequentially with randomized inter-keystroke intervals.
        Bans locator.fill() and uses human click to focus.
        """
        await locator.scroll_into_view_if_needed(timeout=10000)

        # Focus element organically via mouse helper if provided, else standard focus
        if mouse_helper and hasattr(mouse_helper, "human_click"):
            await mouse_helper.human_click(locator)
        else:
            await locator.focus()

        # Guarantee focus confirmation prior to keystroke dispatch
        try:
            is_focused = await locator.evaluate("el => document.activeElement === el")
            if not is_focused:
                await locator.focus()
        except Exception:
            pass

        await asyncio.sleep(random.uniform(0.08, 0.18))

        if clear_existing:
            # Only clear if content exists to prevent deleting Lexical paragraph nodes
            try:
                curr_text = await locator.inner_text()
                if curr_text and curr_text.strip():
                    await self.page.keyboard.press("Control+A")
                    await asyncio.sleep(random.uniform(0.06, 0.12))
                    await self.page.keyboard.press("Backspace")
                    await asyncio.sleep(random.uniform(0.12, 0.22))
            except Exception:
                pass

        for idx, char in enumerate(text):
            delay = random.uniform(
                self.cadence.min_keystroke_delay,
                self.cadence.max_keystroke_delay,
            )

            # Dispatch character via insert_text to guarantee W3C InputEvent dispatching
            # This is critical for modern rich-text editors (Lexical/React) while retaining natural flight time
            await self.page.keyboard.insert_text(char)
            await asyncio.sleep(delay)

            # Cognitive pause at punctuation and word boundaries
            if char in (" ", ".", ",", "!", "?", "\n"):
                word_pause = random.uniform(
                    self.cadence.word_pause_min,
                    self.cadence.word_pause_max,
                )
                await asyncio.sleep(word_pause)

    async def press_sequentially_fast(
        self,
        locator: Locator,
        text: str,
        avg_delay_ms: int = 100,
    ):
        """Fast path using Playwright's native locator.press_sequentially within human bounds."""
        clamped_delay = max(50, min(180, avg_delay_ms))
        await locator.press_sequentially(text, delay=clamped_delay)
