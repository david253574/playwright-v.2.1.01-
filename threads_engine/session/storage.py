"""
threads_engine.session.storage
------------------------------
Client-side state hooks for LocalStorage, SessionStorage, and IndexedDB context state.
Provides origin-scoped state hydration and session snapshot export.
"""

import json
import os
from typing import Dict, Any, Optional
from rebrowser_playwright.async_api import BrowserContext, Page


class SessionStorageManager:
    """Manages client-side storage hydration (LocalStorage / IndexedDB state)."""

    def __init__(self, context: BrowserContext):
        self.context = context

    async def inject_scoped_local_storage(self, page: Page, items: Dict[str, str]):
        """
        Injects key-value pairs strictly into Meta origins (threads.net, instagram.com).
        Guards against cross-origin SecurityError exceptions in foreign iframes.
        """
        script = f"""
        (() => {{
            try {{
                const host = window.location.hostname;
                if (!host.includes("threads.net") && !host.includes("instagram.com")) {{
                    return;
                }}
                const items = {json.dumps(items)};
                for (const [k, v] of Object.entries(items)) {{
                    window.localStorage.setItem(k, v);
                }}
            }} catch (e) {{}}
        }})();
        """
        await page.add_init_script(script)

    async def ensure_indexeddb_scaffolding(self, page: Page):
        """
        Pre-seeds Meta's standard IndexedDB keyval-store and telemetry database scaffolding
        to prevent 'zero-database' detection on authenticated sessions.
        """
        script = """
        (() => {
            if (!window.indexedDB) return;
            try {
                const req = indexedDB.open("keyval-store", 1);
                req.onupgradeneeded = (e) => {
                    const db = e.target.result;
                    if (!db.objectStoreNames.contains("keyval")) {
                        db.createObjectStore("keyval");
                    }
                };
            } catch (e) {}
        })();
        """
        await page.add_init_script(script)

    async def export_storage_state(self, file_path: str):
        """Dumps cookies and origins (LocalStorage) to a persistent JSON state file."""
        os.makedirs(os.path.dirname(os.path.abspath(file_path)), exist_ok=True)
        await self.context.storage_state(path=file_path)

    async def restore_from_storage_state(self, file_path: str, page: Page):
        """Restores scoped local storage state for matching origins."""
        if not os.path.exists(file_path):
            return

        with open(file_path, "r", encoding="utf-8") as f:
            state = json.load(f)

        origins = state.get("origins", [])
        for origin_entry in origins:
            origin_url = origin_entry.get("origin", "")
            if "threads.net" in origin_url or "instagram.com" in origin_url:
                local_storage = origin_entry.get("localStorage", [])
                if local_storage:
                    items = {entry["name"]: entry["value"] for entry in local_storage}
                    await self.inject_scoped_local_storage(page, items)
