"""
threads_engine.input.mouse
--------------------------
Kinematic mouse translation engine implementing asymmetric ballistic acceleration,
prolonged human deceleration, terminal overshoot correction, and viewport bounds validation.
Strictly bans instantaneous jumps and force=True clicks.
"""

import asyncio
import math
import random
from typing import Tuple, Optional
from rebrowser_playwright.async_api import Page, Locator

from threads_engine.config import InputCadence


class BezierMouse:
    """Simulates organic human hand movement and clicking mechanics."""

    def __init__(self, page: Page, cadence: Optional[InputCadence] = None):
        self.page = page
        self.cadence = cadence or InputCadence()
        self.current_pos: Tuple[float, float] = (100.0, 100.0)

    @staticmethod
    def _cubic_bezier(
        p0: Tuple[float, float],
        p1: Tuple[float, float],
        p2: Tuple[float, float],
        p3: Tuple[float, float],
        t: float,
    ) -> Tuple[float, float]:
        """Calculates coordinate along a cubic Bezier path for t in [0, 1]."""
        u = 1.0 - t
        return (
            (u**3) * p0[0] + 3 * (u**2) * t * p1[0] + 3 * u * (t**2) * p2[0] + (t**3) * p3[0],
            (u**3) * p0[1] + 3 * (u**2) * t * p1[1] + 3 * u * (t**2) * p2[1] + (t**3) * p3[1],
        )

    @staticmethod
    def _asymmetric_easing(tau: float) -> float:
        """
        Asymmetric Fitts's Law curve: peak velocity occurs early at tau ≈ 0.35,
        providing a natural, prolonged human deceleration and correction phase.
        """
        if tau < 0.35:
            # Accelerated initial launch
            return 0.5 * (1.0 - math.cos(math.pi * (tau / 0.35) * 0.5))
        else:
            # Prolonged deceleration
            progress = (tau - 0.35) / 0.65
            return 0.5 + 0.5 * math.sin(math.pi * 0.5 + math.pi * 0.5 * progress)

    def _generate_control_points(
        self, start: Tuple[float, float], target: Tuple[float, float]
    ) -> Tuple[Tuple[float, float], Tuple[float, float]]:
        """Generates asymmetric control points offset perpendicularly from the chord vector."""
        dx = target[0] - start[0]
        dy = target[1] - start[1]
        distance = math.hypot(dx, dy)

        perp_len = max(distance, 1.0)
        nx = -dy / perp_len
        ny = dx / perp_len

        # Natural asymmetric curvature
        curve = random.uniform(-0.25, 0.25) * distance
        p1 = (
            start[0] + dx * random.uniform(0.18, 0.32) + nx * curve,
            start[1] + dy * random.uniform(0.18, 0.32) + ny * curve,
        )
        p2 = (
            start[0] + dx * random.uniform(0.65, 0.82) + nx * (curve * 0.45),
            start[1] + dy * random.uniform(0.65, 0.82) + ny * (curve * 0.45),
        )
        return p1, p2

    async def move_to(
        self,
        target_x: float,
        target_y: float,
        min_steps: Optional[int] = None,
        max_steps: Optional[int] = None,
    ):
        """Translates cursor using asymmetric Bezier kinematics with sub-movement corrections."""
        start = self.current_pos
        target = (target_x, target_y)
        distance = math.hypot(target[0] - start[0], target[1] - start[1])

        if distance < 2.0:
            self.current_pos = target
            await self.page.mouse.move(target[0], target[1])
            return

        # Terminal overshoot emulation on long ballistic motions (> 220px)
        has_overshoot = distance > 220 and random.random() < 0.65
        actual_target = target
        if has_overshoot:
            overshoot_dist = random.uniform(3.0, 7.0)
            angle = math.atan2(target[1] - start[1], target[0] - start[0])
            actual_target = (
                target[0] + math.cos(angle) * overshoot_dist,
                target[1] + math.sin(angle) * overshoot_dist,
            )

        p1, p2 = self._generate_control_points(start, actual_target)

        lo_steps = min_steps or self.cadence.mouse_min_steps
        hi_steps = max_steps or self.cadence.mouse_max_steps
        base_steps = int(distance / 12.0)
        steps = max(lo_steps, min(hi_steps, base_steps))

        for i in range(1, steps + 1):
            tau = i / steps
            eased_t = self._asymmetric_easing(tau)
            x, y = self._cubic_bezier(start, p1, p2, actual_target, eased_t)

            # Gaussian sub-pixel tremor with terminal dampening
            damping = 1.0 - (tau * 0.88)
            jitter_x = random.gauss(0, self.cadence.mouse_jitter_sigma) * damping
            jitter_y = random.gauss(0, self.cadence.mouse_jitter_sigma) * damping

            step_x, step_y = x + jitter_x, y + jitter_y
            await self.page.mouse.move(step_x, step_y)
            self.current_pos = (step_x, step_y)
            await asyncio.sleep(random.uniform(0.005, 0.012))

        # Terminal micro-correction: ensure cursor lands squarely on target
        if has_overshoot:
            await asyncio.sleep(random.uniform(0.04, 0.08))
        await self.page.mouse.move(target[0], target[1])
        self.current_pos = target

    async def human_click(
        self,
        locator: Locator,
        button: str = "left",
        click_count: int = 1,
    ):
        """
        Executes an organic click on a locator:
        1. Scrolls element into viewport to prevent off-screen pointer violations.
        2. Calculates randomized target within bounding box.
        3. Moves along asymmetric Bezier curve.
        4. Applies human hover dwell, switch compression hold, and release.
        """
        await locator.scroll_into_view_if_needed(timeout=12000)
        await asyncio.sleep(random.uniform(0.06, 0.12))

        box = await locator.bounding_box()
        if not box:
            raise RuntimeError(f"Element {locator} not visible for click.")

        # Randomized target offset away from exact center
        target_x = box["x"] + box["width"] * random.uniform(0.28, 0.72)
        target_y = box["y"] + box["height"] * random.uniform(0.28, 0.72)

        await self.move_to(target_x, target_y)

        # Pre-click hover dwell
        await asyncio.sleep(
            random.uniform(
                self.cadence.pre_click_dwell_min, self.cadence.pre_click_dwell_max
            )
        )

        for c in range(click_count):
            await self.page.mouse.down(button=button)
            await asyncio.sleep(
                random.uniform(self.cadence.click_hold_min, self.cadence.click_hold_max)
            )
            await self.page.mouse.up(button=button)

            if c < click_count - 1:
                await asyncio.sleep(random.uniform(0.08, 0.14))

        # Post-click observation dwell
        await asyncio.sleep(
            random.uniform(
                self.cadence.post_click_dwell_min, self.cadence.post_click_dwell_max
            )
        )
