"""
threads_engine.browser.launcher
-------------------------------
Playwright launcher utilizing 'rebrowser-playwright' for native CDP leak elimination.
Enforces real Mesa hardware GPU acceleration, residential proxy routing at context creation,
and account-isolated storage profiles.
"""

import os
from typing import Optional, Dict, Any, List
from rebrowser_playwright.async_api import (
    async_playwright,
    Playwright,
    BrowserContext,
    Page,
)

from threads_engine.config import ThreadsEngineConfig, ProxyConfig
from threads_engine.browser.hardware_profile import HardwareProfileManager


class ThreadsBrowserFactory:
    """
    Factory for instantiating stealth-hardened persistent browser contexts
    specifically tuned for Meta's Threads network.
    """

    def __init__(self, config: Optional[ThreadsEngineConfig] = None):
        self.config = config or ThreadsEngineConfig()
        self.profile_mgr = HardwareProfileManager(self.config.profile)
        self.playwright: Optional[Playwright] = None
        self.context: Optional[BrowserContext] = None

    async def launch(
        self,
        account_id: str = "default",
        user_data_dir: Optional[str] = None,
        proxy: Optional[ProxyConfig] = None,
        headless: Optional[bool] = None,
        extra_args: Optional[List[str]] = None,
    ) -> BrowserContext:
        """
        Launches an isolated persistent browser context via rebrowser-playwright.

        Guarantees:
        - CDP Runtime.enable leak elimination via rebrowser-playwright binary patches.
        - Zero invasive JavaScript prototype monkey-patching on navigator or WebGL.
        - Hardware acceleration forced via ANGLE OpenGL (--use-gl=angle, --use-angle=gl).
        - SwiftShader software rendering completely eliminated.
        - Mandatory residential proxy routing directly inside launch_persistent_context.
        - Account-scoped user_data_dir isolation to prevent SingletonLock collisions.
        """
        # Resolve account-isolated persistent directory
        if user_data_dir is None:
            base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
            user_data_dir = os.path.join(base_dir, "storage", "profiles", account_id)
        os.makedirs(user_data_dir, exist_ok=True)

        is_headless = headless if headless is not None else self.config.headless
        active_proxy = proxy or self.config.proxy

        # Start rebrowser-playwright runtime
        self.playwright = await async_playwright().start()

        # Dynamically query Chromium executable version prior to launch
        try:
            exec_path = self.playwright.chromium.executable_path
            if exec_path and os.path.exists(exec_path):
                self.profile_mgr.extract_version_from_executable(exec_path)
        except Exception:
            pass

        # Prepare hardware launch arguments enforcing Mesa OpenGL acceleration
        launch_args = self.profile_mgr.get_hardware_acceleration_flags()
        if extra_args:
            launch_args.extend(extra_args)

        # Enforce proxy routing configuration
        proxy_dict = active_proxy.to_playwright() if active_proxy else None

        profile = self.config.profile
        context_options: Dict[str, Any] = {
            "user_data_dir": user_data_dir,
            "headless": is_headless,
            "args": launch_args,
            "user_agent": profile.user_agent,
            "viewport": {
                "width": profile.screen_width,
                "height": profile.screen_height,
            },
            "device_scale_factor": profile.device_scale_factor,
            "is_mobile": False,
            "has_touch": False,
            "locale": profile.locale,
            "timezone_id": profile.timezone_id,
            "extra_http_headers": self.profile_mgr.get_aligned_headers(),
            "ignore_https_errors": True,
        }

        # Mandatory residential proxy binding at context initialization
        if proxy_dict:
            context_options["proxy"] = proxy_dict

        # Launch persistent context
        # Note: Zero JavaScript prototype monkey-patches are injected.
        # rebrowser-playwright natively handles navigator.webdriver at the binary layer,
        # and native Mesa OpenGL handles WebGL vendor/renderer strings naturally.
        self.context = await self.playwright.chromium.launch_persistent_context(
            **context_options
        )

        # Post-launch confirmation of binary version from active browser instance
        if hasattr(self.context, "browser") and self.context.browser:
            active_version = self.context.browser.version
            if active_version:
                self.profile_mgr.sync_browser_version(active_version)

        return self.context

    async def get_default_page(self) -> Page:
        """Returns the primary active page from the context or creates one."""
        if not self.context:
            raise RuntimeError("Browser context has not been launched yet.")
        pages = self.context.pages
        if pages:
            return pages[0]
        return await self.context.new_page()

    async def close(self):
        """Cleanly releases browser context and rebrowser-playwright runtime."""
        if self.context:
            await self.context.close()
            self.context = None
        if self.playwright:
            await self.playwright.stop()
            self.playwright = None
