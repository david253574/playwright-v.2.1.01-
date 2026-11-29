"""
threads_engine.session.meta_auth
--------------------------------
Standalone authentication handler for Meta SSO contexts.
Injects cross-domain tokens across .threads.net and .instagram.com,
with real-time cookie rotation listeners for csrftoken and sessionid.
"""

from typing import Dict, List, Optional, Callable, Any
from rebrowser_playwright.async_api import BrowserContext, Response

from threads_engine.config import MetaTokens


class MetaAuthHandler:
    """Manages injection, rotation tracking, and extraction of Meta SSO tokens."""

    SSO_DOMAINS = [".threads.net", ".threads.com", ".instagram.com"]

    def __init__(
        self,
        context: BrowserContext,
        on_token_rotate: Optional[Callable[[Dict[str, str]], Any]] = None,
    ):
        self.context = context
        self.current_tokens: Dict[str, str] = {}
        self.on_token_rotate = on_token_rotate
        self._attach_rotation_listener()

    def _attach_rotation_listener(self):
        """Monitors network responses for rotated csrftoken and session tokens."""
        async def handle_response(response: Response):
            try:
                headers = response.headers
                set_cookie = headers.get("set-cookie", "")
                if "csrftoken=" in set_cookie or "sessionid=" in set_cookie:
                    updated = await self.extract_current_tokens()
                    if updated and updated != self.current_tokens:
                        self.current_tokens.update(updated)
                        if self.on_token_rotate:
                            await self.on_token_rotate(self.current_tokens)
            except Exception:
                pass

        self.context.on("response", handle_response)

    async def inject_sso_tokens(
        self,
        tokens: MetaTokens,
        additional_cookies: Optional[List[Dict]] = None,
    ):
        """
        Injects Meta SSO authentication matrix into browser context
        across Threads and Instagram shared domains.
        """
        self.current_tokens = tokens.as_dict()
        cookie_matrix: List[Dict] = []

        for domain in self.SSO_DOMAINS:
            for name, val in self.current_tokens.items():
                if not val:
                    continue

                is_http_only = name in ("sessionid", "datr", "rur")
                same_site = "Lax" if name in ("sessionid", "rur") else "None"

                cookie_matrix.append({
                    "name": name,
                    "value": str(val),
                    "domain": domain,
                    "path": "/",
                    "httpOnly": is_http_only,
                    "secure": True,
                    "sameSite": same_site,
                })

        if additional_cookies:
            cookie_matrix.extend(additional_cookies)

        # Inject into browser context before any navigation occurs
        await self.context.add_cookies(cookie_matrix)

    async def extract_current_tokens(self) -> Dict[str, str]:
        """Reads current authentication tokens from context for storage / refreshing."""
        cookies = await self.context.cookies(
            ["https://www.threads.net", "https://www.threads.com", "https://www.instagram.com"]
        )
        extracted: Dict[str, str] = {}
        for c in cookies:
            name = c.get("name")
            if name in ("sessionid", "datr", "csrftoken", "mid", "ig_did", "ds_user_id", "ps_l", "ps_n"):
                extracted[name] = c.get("value", "")
        return extracted
