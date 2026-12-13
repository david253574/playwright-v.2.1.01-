import os
import json
import socket
import urllib.parse

STEALTH_USER_AGENT = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/133.0.0.0 Safari/537.36" if os.name == "nt" else "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/133.0.0.0 Safari/537.36"

STEALTH_ARGS = [
    "--disable-blink-features=AutomationControlled",
    "--no-first-run",
    "--disable-infobars",
    "--disable-features=Translate",
    "--disable-sync",
    "--use-fake-ui-for-media-stream",
    "--disable-background-timer-throttling",
    "--disable-backgrounding-occluded-windows",
    "--disable-renderer-backgrounding",
    "--ignore-gpu-blocklist",
    "--enable-features=Vulkan",
    "--force-webrtc-ip-handling-policy=disable_non_proxied_udp",
    "--disable-quic"
]

STRIP_AUTOMATION_ARGS = [
    "--enable-automation",
    "--disable-field-trial-config"
]

STEALTH_CORE_JS = """
try {
    // 1. Prototype-level removal and masking of navigator.webdriver
    if (navigator.webdriver !== undefined) {
        Object.defineProperty(Object.getPrototypeOf(navigator), 'webdriver', {
            get: () => undefined,
            configurable: true
        });
        delete navigator.__proto__.webdriver;
    }
} catch(e) {}

try {
    // 2. Ensure minimal window.chrome object exists without injecting fake extension runtime enums
    if (!window.chrome) {
        window.chrome = {};
    }
    if (!window.chrome.loadTimes) window.chrome.loadTimes = function() {};
    if (!window.chrome.csi) window.chrome.csi = function() {};
} catch(e) {}

try {
    // 3. Fake standard plugins array if empty
    if (navigator.plugins && navigator.plugins.length === 0) {
        const dummyPlugins = [
            { name: "PDF Viewer", filename: "internal-pdf-viewer", description: "Portable Document Format" },
            { name: "Chrome PDF Viewer", filename: "internal-pdf-viewer", description: "Portable Document Format" },
            { name: "Chromium PDF Viewer", filename: "internal-pdf-viewer", description: "Portable Document Format" },
            { name: "Microsoft Edge PDF Viewer", filename: "internal-pdf-viewer", description: "Portable Document Format" },
            { name: "WebKit built-in PDF", filename: "internal-pdf-viewer", description: "Portable Document Format" }
        ];
        Object.defineProperty(navigator, 'plugins', {
            get: () => dummyPlugins,
            configurable: true
        });
    }
} catch(e) {}

try {
    // 4. Ensure notification permissions pass standard queries
    if (window.navigator && window.navigator.permissions && window.navigator.permissions.query) {
        const origQuery = window.navigator.permissions.query;
        window.navigator.permissions.query = (params) => (
            params && params.name === 'notifications'
                ? Promise.resolve({ state: Notification.permission || 'default' })
                : origQuery(params)
        );
    }
} catch(e) {}
"""

STEALTH_INIT_SCRIPT_LINUX = STEALTH_CORE_JS + """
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

STEALTH_INIT_SCRIPT_WIN = STEALTH_CORE_JS + """
try {
    if (window.screen && (!window.screen.availHeight || window.screen.availHeight === window.screen.height)) {
        Object.defineProperty(window.screen, 'availHeight', { get: () => window.screen.height - 48, configurable: true });
        Object.defineProperty(window.screen, 'availWidth', { get: () => window.screen.width, configurable: true });
    }
    if (navigator) {
        Object.defineProperty(navigator, 'platform', { get: () => 'Win32', configurable: true });
    }
} catch(e) {}
"""

STEALTH_INIT_SCRIPT_ANDROID = STEALTH_CORE_JS + """
try {
    if (navigator) {
        Object.defineProperty(navigator, 'platform', { get: () => 'Linux armv8l', configurable: true });
        Object.defineProperty(navigator, 'maxTouchPoints', { get: () => 5, configurable: true });
    }
} catch(e) {}
"""

STEALTH_INIT_SCRIPT_KIWI = STEALTH_CORE_JS + """
try {
    const navProto = Object.getPrototypeOf(navigator);
    Object.defineProperty(navProto, 'platform', { get: () => 'Linux armv8l', configurable: true });
    Object.defineProperty(navProto, 'maxTouchPoints', { get: () => 5, configurable: true });
    Object.defineProperty(navProto, 'hardwareConcurrency', { get: () => 8, configurable: true });
    Object.defineProperty(navProto, 'deviceMemory', { get: () => 6, configurable: true });
} catch(e) {}
try {
    if (!navigator.connection) {
        Object.defineProperty(Object.getPrototypeOf(navigator), 'connection', {
            get: () => ({ effectiveType: '4g', rtt: 50, downlink: 10, saveData: false }),
            configurable: true
        });
    }
} catch(e) {}
try {
    if (window.screen) {
        const scrProto = Object.getPrototypeOf(window.screen);
        Object.defineProperty(scrProto, 'width', { get: () => 360, configurable: true });
        Object.defineProperty(scrProto, 'height', { get: () => 800, configurable: true });
        Object.defineProperty(scrProto, 'availWidth', { get: () => 360, configurable: true });
        Object.defineProperty(scrProto, 'availHeight', { get: () => 800, configurable: true });
        Object.defineProperty(scrProto, 'colorDepth', { get: () => 24, configurable: true });
        Object.defineProperty(scrProto, 'pixelDepth', { get: () => 24, configurable: true });
    }
} catch(e) {}
try {
    if (window.devicePixelRatio !== 3) {
        Object.defineProperty(window, 'devicePixelRatio', { get: () => 3, configurable: true });
    }
} catch(e) {}
try {
    const patchWebGL = (proto) => {
        if (!proto || !proto.getParameter) return;
        const origGetParam = proto.getParameter;
        proto.getParameter = function(parameter) {
            if (parameter === 37445) return 'Qualcomm';
            if (parameter === 37446) return 'Adreno (TM) 619';
            return origGetParam.apply(this, arguments);
        };
    };
    if (typeof WebGLRenderingContext !== 'undefined') patchWebGL(WebGLRenderingContext.prototype);
    if (typeof WebGL2RenderingContext !== 'undefined') patchWebGL(WebGL2RenderingContext.prototype);
} catch(e) {}
"""

STEALTH_INIT_SCRIPT = STEALTH_INIT_SCRIPT_WIN if os.name == "nt" else STEALTH_INIT_SCRIPT_LINUX

def get_browser_channel():
    if os.name == "nt":
        return "chrome"
    if os.path.exists("/usr/bin/google-chrome") or os.path.exists("/opt/google/chrome/chrome"):
        return "chrome"
    return None

def get_stealth_init_script(engine: str = "chrome") -> str:
    eng = (engine or "chrome").lower().strip()
    if eng == "kiwi_mobile":
        return STEALTH_INIT_SCRIPT_KIWI
    if eng in ("chrome_mobile", "opera_mini"):
        return STEALTH_INIT_SCRIPT_ANDROID
    return STEALTH_INIT_SCRIPT

def apply_stealth_to_context(context, engine: str = "chrome"):
    try:
        context.add_init_script(get_stealth_init_script(engine))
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

import math
import random
import time

def bezier_point(p0, p1, p2, p3, t):
    """Calculates a point along a cubic Bezier curve."""
    return (
        (1 - t)**3 * p0 + 3 * (1 - t)**2 * t * p1 + 3 * (1 - t) * t**2 * p2 + t**3 * p3
    )

def human_move_and_click(page, locator_or_selector, click=True, log_fn=None):
    """
    Moves mouse along a smooth cubic Bezier trajectory with acceleration and deceleration,
    settles briefly on the target, and simulates natural mousedown/mouseup.
    Defeats client-side telemetry measuring mouse path dynamics.
    """
    try:
        loc = locator_or_selector if hasattr(locator_or_selector, "bounding_box") else page.locator(locator_or_selector).first
        box = loc.bounding_box()
        if not box:
            if click: loc.click(force=True)
            return
            
        target_x = box["x"] + box["width"] * random.uniform(0.3, 0.7)
        target_y = box["y"] + box["height"] * random.uniform(0.3, 0.7)
        
        start_x = getattr(page, "_mouse_x", random.uniform(100, 300))
        start_y = getattr(page, "_mouse_y", random.uniform(100, 300))
        
        dx = target_x - start_x
        dy = target_y - start_y
        dist = math.hypot(dx, dy)
        
        ctrl1_x = start_x + dx * random.uniform(0.1, 0.4) + random.uniform(-40, 40)
        ctrl1_y = start_y + dy * random.uniform(0.1, 0.4) + random.uniform(-40, 40)
        ctrl2_x = start_x + dx * random.uniform(0.6, 0.9) + random.uniform(-20, 20)
        ctrl2_y = start_y + dy * random.uniform(0.6, 0.9) + random.uniform(-20, 20)
        
        steps = max(12, min(35, int(dist / 25)))
        for i in range(1, steps + 1):
            t = i / steps
            eased_t = (1 - math.cos(t * math.pi)) / 2
            x = bezier_point(start_x, ctrl1_x, ctrl2_x, target_x, eased_t)
            y = bezier_point(start_y, ctrl1_y, ctrl2_y, target_y, eased_t)
            page.mouse.move(x, y)
            time.sleep(random.uniform(0.005, 0.018))
            
        page._mouse_x = target_x
        page._mouse_y = target_y
        
        time.sleep(random.uniform(0.06, 0.14))
        if click:
            page.mouse.down()
            time.sleep(random.uniform(0.04, 0.09))
            page.mouse.up()
            time.sleep(random.uniform(0.05, 0.12))
    except Exception as e:
        if log_fn: log_fn(f"Human click fallback: {e}")
        try:
            if click:
                if hasattr(locator_or_selector, "click"): locator_or_selector.click()
                else: page.locator(locator_or_selector).first.click()
        except: pass

def human_type(page, locator_or_selector, text, min_flight=0.07, max_flight=0.19, log_fn=None):
    """
    Types text with humanized keystroke flight times, realistic variance, and occasional micro-pauses.
    Defeats keystroke dynamics telemetry used in x-client-transaction-id calculation.
    """
    try:
        loc = locator_or_selector if hasattr(locator_or_selector, "click") else page.locator(locator_or_selector).first
        human_move_and_click(page, loc, click=True, log_fn=log_fn)
        time.sleep(random.uniform(0.1, 0.25))
        
        for idx, char in enumerate(str(text)):
            page.keyboard.type(char, delay=int(random.uniform(min_flight, max_flight) * 1000))
            if char in " .-_@" or (idx > 0 and idx % 4 == 0 and random.random() < 0.25):
                time.sleep(random.uniform(0.12, 0.35))
    except Exception as e:
        if log_fn: log_fn(f"Human type fallback: {e}")
        try:
            if hasattr(locator_or_selector, "fill"): locator_or_selector.fill(str(text))
            else: page.locator(locator_or_selector).first.fill(str(text))
        except: pass

