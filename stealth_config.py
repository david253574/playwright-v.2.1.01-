import os
import json
import socket
import urllib.parse

STEALTH_USER_AGENT = "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/155.0.0.0 Safari/537.36"

STEALTH_ARGS = [
    "--disable-blink-features=AutomationControlled",
    "--no-first-run",
    "--disable-infobars",
    "--disable-features=Translate",
    "--disable-sync",
    "--use-fake-ui-for-media-stream",
    "--disable-background-timer-throttling",
    "--disable-backgrounding-occluded-windows",
    "--disable-renderer-backgrounding"
]

STEALTH_INIT_SCRIPT_LINUX = """
try {
    if (window.screen) {
        Object.defineProperty(window.screen, 'availHeight', { get: () => window.screen.height - 40, configurable: true });
        Object.defineProperty(window.screen, 'availWidth', { get: () => window.screen.width, configurable: true });
    }
    if (navigator) {
        Object.defineProperty(navigator, 'platform', { get: () => 'Linux x86_64', configurable: true });
        Object.defineProperty(navigator, 'deviceMemory', { get: () => 8, configurable: true });
        Object.defineProperty(navigator, 'hardwareConcurrency', { get: () => 4, configurable: true });
    }
} catch(e) {}
"""

STEALTH_INIT_SCRIPT_WIN = """
try {
    if (window.screen) {
        Object.defineProperty(window.screen, 'availHeight', { get: () => window.screen.height - 40, configurable: true });
        Object.defineProperty(window.screen, 'availWidth', { get: () => window.screen.width, configurable: true });
    }
    // On Windows, keep genuine navigator platform and worker concurrency to prevent Prelude worker discrepancies
} catch(e) {}
"""

STEALTH_INIT_SCRIPT = STEALTH_INIT_SCRIPT_WIN if os.name == "nt" else STEALTH_INIT_SCRIPT_LINUX

def get_browser_channel():
    if os.name == "nt":
        return "chrome"
    if os.path.exists("/usr/bin/google-chrome") or os.path.exists("/opt/google/chrome/chrome"):
        return "chrome"
    return None

def apply_stealth_to_context(context):
    try:
        context.add_init_script(STEALTH_INIT_SCRIPT)
    except Exception:
        pass

def is_proxy_reachable(proxy_url: str, timeout: float = 3.0) -> bool:
    try:
        parsed = urllib.parse.urlparse(proxy_url)
        host = parsed.hostname
        port = parsed.port or (1080 if 'socks' in (parsed.scheme or '') else 8080)
        if not host:
            return False
        with socket.create_connection((host, port), timeout=timeout):
            return True
    except Exception:
        return False

def get_proxy_config(base_dir: str = None) -> dict:
    candidates = []
    if base_dir:
        candidates.append(os.path.join(base_dir, "global_config.json"))
    candidates.extend([
        "global_config.json",
        os.path.expanduser("~/playwright/global_config.json"),
        "/home/david/Desktop/playwright/global_config.json",
        os.path.expanduser("~/playwright_clean/global_config.json"),
        "/home/david/Desktop/playwright_clean/global_config.json"
    ])
    for config_file in candidates:
        if os.path.exists(config_file):
            try:
                with open(config_file, "r") as f:
                    cfg = json.load(f)
                    if cfg.get("use_proxy") and cfg.get("proxy_server"):
                        server = cfg["proxy_server"].strip()
                        if server:
                            if server.startswith("socks5://"):
                                server = "socks4://" + server[len("socks5://"):]
                            return {"server": server}
            except Exception:
                pass
            break
    return None

def get_safe_proxy_kwargs(base_dir: str = None, alert_on_failure: bool = True) -> dict:
    proxy_cfg = get_proxy_config(base_dir)
    if not proxy_cfg:
        return {}
        
    server_url = proxy_cfg["server"]
    if is_proxy_reachable(server_url):
        return {"proxy": proxy_cfg}
    
    if alert_on_failure:
        try:
            from telegram_notifier import send_telegram_message
            send_telegram_message(
                f"⚠️ <b>Mobile Proxy Offline!</b>\n"
                f"Proxy server <code>{server_url}</code> is currently unreachable.\n"
                f"Pausing browser launch to prevent leaking datacenter IP."
            )
        except Exception:
            pass
    raise ConnectionError(f"Mobile proxy {server_url} is unreachable. Refusing to leak datacenter IP.")
