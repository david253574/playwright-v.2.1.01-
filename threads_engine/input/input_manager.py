"""
threads_engine.input.input_manager
----------------------------------
Unified Input Manager coordinating asymmetric Bezier mouse kinematics
and humanized keystroke timing.
"""

from typing import Optional
from rebrowser_playwright.async_api import Page, Locator

from threads_engine.config import InputCadence
from threads_engine.input.mouse import BezierMouse
from threads_engine.input.keyboard import HumanKeyboard


class InputManager:
    """High-level biometric input controller for Page and Locator operations."""

    def __init__(self, page: Page, cadence: Optional[InputCadence] = None):
        self.page = page
        self.cadence = cadence or InputCadence()
        self.mouse = BezierMouse(page, self.cadence)
        self.keyboard = HumanKeyboard(page, self.cadence)

    async def click(self, locator: Locator):
        """Dispatches an organic human click with Bezier curve trajectory and viewport verification."""
        await self.mouse.human_click(locator)

    async def type(self, locator: Locator, text: str, clear_existing: bool = True):
        """Types text with Shift key lifecycle, emoji support, and human focus (banning fill())."""
        await self.keyboard.type_text(
            locator, text, mouse_helper=self.mouse, clear_existing=clear_existing
        )

    async def hover(self, locator: Locator):
        """Moves cursor to locator using smooth Bezier kinematics."""
        await locator.scroll_into_view_if_needed(timeout=10000)
        box = await locator.bounding_box()
        if not box:
            raise RuntimeError(f"Element {locator} not visible for hover.")
        target_x = box["x"] + box["width"] * 0.5
        target_y = box["y"] + box["height"] * 0.5
        await self.mouse.move_to(target_x, target_y)

    async def scroll_naturally(self, delta_y: int = 400, steps: int = 8):
        """Scrolls the page organically with variable step increments."""
        import asyncio
        import random

        step_delta = delta_y / steps
        for _ in range(steps):
            jittered_step = step_delta * random.uniform(0.8, 1.2)
            await self.page.mouse.wheel(0, jittered_step)
            await asyncio.sleep(random.uniform(0.04, 0.09))
