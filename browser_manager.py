import os
import shutil
import time
import subprocess
from typing import Dict, List, Optional, Tuple, Any

STRIP_AUTOMATION_ARGS = [
    "--disable-field-trial-config",
    "--disable-background-networking",
    "--disable-background-timer-throttling",
    "--disable-backgrounding-occluded-windows",
    "--disable-breakpad",
    "--disable-features=AvoidUnnecessaryBeforeUnloadCheckSync,DestroyProfileOnBrowserClose,DialMediaRouteProvider,GlobalMediaControls,HttpsUpgrades,LensOverlay,MediaRouter,PaintHolding,ThirdPartyStoragePartitioning,BlockOriginHeaderModificationOnRedirect,AvoidCorsURLLoaderRestartOnRedirect,Translate,AutoDeElevate,OptimizationHints,NetworkTimeServiceQuerying,AimEnabled,msForceBrowserSignIn,msEdgeUpdateLaunchServicesPreferredVersion",
    "--force-color-profile=srgb",
    "--use-mock-keychain",
    "--disable-renderer-backgrounding",
    "--disable-hang-monitor",
    "--enable-automation",
    "--no-sandbox"
]

COMMON_STEALTH_ARGS = [
    "--disable-blink-features=AutomationControlled",
    "--no-first-run",
    "--start-maximized",
    "--ignore-gpu-blocklist",
    "--enable-features=Vulkan",
    "--force-webrtc-ip-handling-policy=disable_non_proxied_udp",
    "--disable-quic"
]

BRAVE_EXTRA_ARGS = [
    "--no-default-browser-check",
    "--disable-features=BraveShields,BraveRewards,BraveWallet,BraveVPN,BraveNews,BraveSpeedreader",
    "--disable-brave-update",
    "--disable-brave-extension"
]

EDGE_EXTRA_ARGS = [
    "--disable-features=msForceBrowserSignIn,msEdgeUpdateLaunchServicesPreferredVersion,msEdgeHub,msEdgeSidebar"
]

OPERA_EXTRA_ARGS = [
    "--no-default-browser-check",
    "--no-first-run",
    "--disable-features=OperaWallet,OperaCrypto,OperaNews,OperaCashback,OperaTouch,OperaGX,ExtendedDWCCollection,DialMediaRouteProvider",
    "--disable-component-update",
    "--disable-background-networking",
    "--disable-sync",
    "--password-store=basic",
    "--use-mock-keychain",
    "--homepage=about:blank",
    "--no-sandbox"
]

OPERA_MINI_USER_AGENT = "Mozilla/5.0 (Linux; Android 14; SM-G998B) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/133.0.0.0 Mobile Safari/537.36 OPR/85.0.2254.73915"
OPERA_MINI_VIEWPORT = {"width": 393, "height": 851}

# Kiwi Browser (src.next Chromium 124 Android build)
KIWI_MOBILE_USER_AGENT = "Mozilla/5.0 (Linux; Android 11; CPH2269) AppleWebKit/537.36 (KHTML, like Gecko) Kiwi Chrome/124.0.6327.4 Mobile Safari/537.36"
KIWI_MOBILE_VIEWPORT = {"width": 360, "height": 800}

FIREFOX_USER_PREFS = {
    "dom.webdriver.enabled": False,
    "useAutomationExtension": False,
    "privacy.resistFingerprinting": False,
    "gfx.webrender.program-cache": False,
    "browser.cache.disk.smart_size.enabled": False
}

FIREFOX_STEALTH_JS = """
try {
    if (navigator.webdriver !== undefined) {
        Object.defineProperty(Object.getPrototypeOf(navigator), 'webdriver', { get: () => undefined });
    }
} catch(e) {}
"""

# Known search paths
if os.name == "nt":
    CANDIDATE_PATHS = {
        "chrome": [
            r"C:\Program Files\Google\Chrome\Application\chrome.exe",
            r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
            os.path.expandvars(r"%LOCALAPPDATA%\Google\Chrome\Application\chrome.exe")
        ],
        "msedge": [
            r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
            r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
            os.path.expandvars(r"%LOCALAPPDATA%\Microsoft\Edge\Application\msedge.exe")
        ],
        "brave": [
            r"C:\Program Files\BraveSoftware\Brave-Browser\Application\brave.exe",
            os.path.expandvars(r"%LOCALAPPDATA%\BraveSoftware\Brave-Browser\Application\brave.exe")
        ],
        "firefox": [
            os.path.expandvars(r"%LOCALAPPDATA%\ms-playwright\firefox-1522\firefox\firefox.exe"),
            r"C:\Program Files\Mozilla Firefox\firefox.exe",
            r"C:\Program Files (x86)\Mozilla Firefox\firefox.exe"
        ],
        "opera": [
            os.path.expandvars(r"%LOCALAPPDATA%\Programs\Opera\opera.exe"),
            os.path.expandvars(r"%LOCALAPPDATA%\Programs\Opera\launcher.exe"),
            r"C:\Program Files\Opera\opera.exe",
            r"C:\Program Files\Opera\launcher.exe"
        ],
        "opera_mini": [
            os.path.expandvars(r"%LOCALAPPDATA%\Programs\Opera\opera.exe"),
            os.path.expandvars(r"%LOCALAPPDATA%\Programs\Opera\launcher.exe"),
            r"C:\Program Files\Opera\opera.exe",
            r"C:\Program Files\Opera\launcher.exe",
            r"C:\Program Files\Google\Chrome\Application\chrome.exe"
        ],
        "kiwi_mobile": [
            os.environ.get("KIWI_CHROMIUM_PATH", ""),
            os.path.expandvars(r"%LOCALAPPDATA%\Chromium-Kiwi\Application\chrome.exe"),
            os.path.expandvars(r"%LOCALAPPDATA%\Chromium\Application\chrome.exe"),
            r"C:\Program Files\Chromium-Kiwi\chrome.exe",
            os.path.expandvars(r"%LOCALAPPDATA%\ms-playwright\chromium-1140\chrome-win\chrome.exe"),
            os.path.expandvars(r"%LOCALAPPDATA%\ms-playwright\chromium-1124\chrome-win\chrome.exe"),
        ],
        "camoufox": [],
        "webkit": [
            os.path.expandvars(r"%LOCALAPPDATA%\ms-playwright\webkit-2370\Playwright.exe"),
            os.path.expandvars(r"%LOCALAPPDATA%\ms-playwright\webkit-2287\Playwright.exe")
        ]
    }
else:
    CANDIDATE_PATHS = {
        "chrome": [
            "/usr/bin/google-chrome",
            "/usr/bin/google-chrome-stable",
            "/usr/bin/chromium-browser",
            "/usr/bin/chromium",
            os.path.expanduser("~/.local/share/browsers/chrome/opt/google/chrome/google-chrome")
        ],
        "firefox": [
            os.path.expanduser("~/.cache/ms-playwright/firefox-1555/firefox/firefox"),
            os.path.expanduser("~/.cache/ms-playwright/firefox-1522/firefox/firefox"),
            "/usr/bin/firefox",
            "/usr/bin/firefox-esr"
        ],
        "opera": [
            os.path.expanduser("~/.local/share/browsers/opera/usr/bin/opera"),
            "/usr/bin/opera",
            "/usr/bin/opera-stable",
            "/usr/lib/x86_64-linux-gnu/opera/opera",
            os.path.expanduser("~/.local/share/browsers/opera/usr/lib/x86_64-linux-gnu/opera-stable/opera")
        ],
        "opera_mini": [
            os.path.expanduser("~/.local/share/browsers/opera/usr/bin/opera"),
            "/usr/bin/opera",
            "/usr/bin/opera-stable",
            "/usr/lib/x86_64-linux-gnu/opera/opera",
            os.path.expanduser("~/.local/share/browsers/opera/usr/lib/x86_64-linux-gnu/opera-stable/opera"),
            "/usr/bin/google-chrome",
            "/usr/bin/chromium"
        ],
        "kiwi_mobile": [
            os.environ.get("KIWI_CHROMIUM_PATH", ""),
            os.path.expanduser("~/.local/share/browsers/kiwi_chromium/chrome"),
            os.path.expanduser("~/.cache/ms-playwright/chromium-1140/chrome-linux/chrome"),
            os.path.expanduser("~/.cache/ms-playwright/chromium-1124/chrome-linux/chrome"),
        ],
        "msedge": [
            "/usr/bin/microsoft-edge-stable",
            "/usr/bin/microsoft-edge",
            "/opt/microsoft/msedge/msedge",
            os.path.expanduser("~/.local/share/browsers/edge/opt/microsoft/msedge/msedge")
        ],
        "brave": [
            "/usr/bin/brave-browser",
            "/usr/bin/brave-browser-stable",
            "/opt/brave.com/brave/brave-browser",
            os.path.expanduser("~/.local/share/browsers/brave/opt/brave.com/brave/brave-browser")
        ],
        "camoufox": [
            os.path.expanduser("~/.cache/camoufox/browsers/official/158.0.1-beta.41-3f2eb1d0/camoufox-bin"),
            os.path.expanduser("~/.cache/camoufox/browsers/official/158.0.1-beta.41-3f2eb1d0/camoufox")
        ],
        "webkit": [
            os.path.expanduser("~/.cache/ms-playwright/webkit-2287/pw_run.sh"),
            os.path.expanduser("~/.cache/ms-playwright/webkit-2370/pw_run.sh")
        ]
    }

def get_display_env() -> Dict[str, str]:
    """Returns an environment dictionary configured for physical display :0 with full X11 auth."""
    env = dict(os.environ)
    if os.name == "nt":
        return env
    if os.path.exists("/tmp/.X11-unix/X0"):
        env["DISPLAY"] = ":0"
        if os.path.exists("/run/user/1000/gdm/Xauthority"):
            env["XAUTHORITY"] = "/run/user/1000/gdm/Xauthority"
        elif os.path.exists(os.path.expanduser("~/.Xauthority")):
            env["XAUTHORITY"] = os.path.expanduser("~/.Xauthority")
        # Ensure access control is open for local desktop clients
        try:
            subprocess.run(["xhost", "+local:"], env=env, capture_output=True, timeout=2)
        except Exception:
            pass
    elif "DISPLAY" not in env:
        env["DISPLAY"] = ":99"
    return env

def setup_display_env():
    """Configures hardware display :0 with user Xauthority on Linux or switches to interactive WinSta0\\Default desktop on Windows."""
    if os.name == "nt":
        try:
            import ctypes
            user32 = ctypes.windll.user32
            h_winsta = user32.OpenWindowStationW("WinSta0", False, 0x0100)
            if h_winsta:
                user32.SetProcessWindowStation(h_winsta)
            h_desk = user32.OpenDesktopW("Default", 0, False, 0x0100)
            if h_desk:
                user32.SetThreadDesktop(h_desk)
        except Exception:
            pass
        return
    target_env = get_display_env()
    for k, v in target_env.items():
        if k in ["DISPLAY", "XAUTHORITY"]:
            os.environ[k] = v

def raise_browser_window(engine: str):
    """Brings the newly launched browser window to the foreground."""
    keywords = {
        "camoufox": ["Camoufox", "Firefox", "Nightly"],
        "firefox": ["Nightly", "Firefox"],
        "opera": ["Opera"],
        "opera_mini": ["Opera"],
        "chrome": ["Chrome", "Chromium"],
        "brave": ["Brave"],
        "msedge": ["Edge"],
        "webkit": ["MiniBrowser", "WebKit", "Playwright"],
        "safari_mobile": ["MiniBrowser", "WebKit", "Playwright"],
        "chrome_mobile": ["Chrome", "Chromium"],
        "kiwi_mobile": ["Chromium", "Chrome"],
        "discord": ["Discord", "Chromium"]
    }.get(engine.lower().strip(), [engine])

    time.sleep(1.2)
    if os.name == "nt":
        try:
            import ctypes
            user32 = ctypes.windll.user32
            def enum_proc(hwnd, _):
                if not user32.IsWindowVisible(hwnd):
                    return True
                length = user32.GetWindowTextLengthW(hwnd)
                if length > 0:
                    buff = ctypes.create_unicode_buffer(length + 1)
                    user32.GetWindowTextW(hwnd, buff, length + 1)
                    txt = buff.value.lower()
                    if any(k.lower() in txt for k in keywords):
                        user32.ShowWindow(hwnd, 9)  # SW_RESTORE
                        user32.SetForegroundWindow(hwnd)
                return True
            WNDENUMPROC = ctypes.WINFUNCTYPE(ctypes.c_bool, ctypes.c_void_p, ctypes.c_void_p)
            user32.EnumWindows(WNDENUMPROC(enum_proc), 0)
        except Exception:
            pass
        return

    try:
        env = get_display_env()
        for kw in keywords:
            res = subprocess.run(["wmctrl", "-a", kw], env=env, capture_output=True, timeout=2)
            if res.returncode == 0:
                break
    except Exception:
        pass

def cleanup_profile_locks(profile_dir: str):
    """Forcefully terminates existing browser processes using profile_dir and clears lock files."""
    if not profile_dir or not os.path.exists(profile_dir):
        return
    abs_dir = os.path.abspath(profile_dir)
    if os.name == "nt":
        try:
            escaped_dir = abs_dir.replace("\\", "\\\\")
            cmd = f'wmic process where "CommandLine like \'%{escaped_dir}%\'" get ProcessId'
            out = subprocess.run(cmd, shell=True, capture_output=True, text=True, timeout=5)
            for line in out.stdout.splitlines():
                line = line.strip()
                if line.isdigit() and int(line) != os.getpid():
                    subprocess.run(f"taskkill /F /T /PID {line}", shell=True, capture_output=True)
        except Exception:
            pass
    else:
        try:
            subprocess.run(f"pkill -9 -f '{abs_dir}'", shell=True, capture_output=True, timeout=2)
        except Exception:
            pass
    try:
        for item in os.listdir(profile_dir):
            if item.startswith("Singleton") or item.endswith(".lock") or item == "lockfile" or item == "parent.lock":
                fp = os.path.join(profile_dir, item)
                try:
                    if os.path.islink(fp) or os.path.isfile(fp):
                        os.unlink(fp)
                    elif os.path.isdir(fp):
                        shutil.rmtree(fp, ignore_errors=True)
                except Exception:
                    pass
    except Exception:
        pass

def find_browser_binary(engine: str) -> Optional[str]:
    """Finds the actual executable path for a given browser engine on the system."""
    engine = engine.lower().strip()
    if engine == "safari_mobile":
        engine = "webkit"
    elif engine == "chrome_mobile":
        engine = "chrome"
    if engine == "camoufox":
        try:
            import camoufox.pkgman as pm
            p = pm.launch_path()
            if p and os.path.exists(p) and (os.name == "nt" or os.access(p, os.X_OK)):
                return str(p)
        except Exception:
            pass
    paths = CANDIDATE_PATHS.get(engine, [])
    for p in paths:
        if p and os.path.exists(p) and (os.name == "nt" or os.access(p, os.X_OK)):
            return p
    if os.name == "nt":
        names = {
            "chrome": ["chrome.exe", "chrome"],
            "msedge": ["msedge.exe", "msedge"],
            "brave": ["brave.exe", "brave"],
            "firefox": ["firefox.exe", "firefox"],
            "opera": ["opera.exe", "launcher.exe"],
        }.get(engine, [])
        for name in names:
            w = shutil.which(name)
            if w:
                return w
    return None

def get_available_engines() -> List[str]:
    """Returns a list of browser engines installed and usable on this system."""
    available = []
    base_engines = ["chrome", "firefox", "camoufox", "opera_mini", "opera", "msedge", "brave", "webkit", "safari_mobile", "chrome_mobile", "kiwi_mobile"]
    for engine in base_engines:
        if engine == "opera_mini":
            if find_browser_binary("opera") or find_browser_binary("chrome"):
                available.append(engine)
        elif engine in ["webkit", "safari_mobile"]:
            if find_browser_binary("webkit") or os.path.exists(os.path.expanduser("~/.cache/ms-playwright/webkit-2287/pw_run.sh")):
                available.append(engine)
        elif engine == "chrome_mobile":
            if find_browser_binary("chrome"):
                available.append(engine)
        elif engine == "kiwi_mobile":
            available.append(engine)
        elif find_browser_binary(engine):
            available.append(engine)
    if not available:
        available.append("chrome")
    return available

def resolve_engine(engine_name: str, log_fn=print) -> Tuple[str, Optional[str], Optional[str]]:
    """
    Resolves the requested engine into (resolved_engine_type, channel, executable_path).
    If the requested engine is unavailable, automatically falls back to chrome.
    """
    eng = (engine_name or "chrome").lower().strip()
    
    if eng == "camoufox":
        binary = find_browser_binary("camoufox")
        if binary:
            return "camoufox", None, binary
        else:
            log_fn(f"[BrowserManager] Warning: Camoufox binary not found. Falling back to Firefox.")
            eng = "firefox"

    if eng == "firefox":
        binary = find_browser_binary("firefox")
        return "firefox", None, binary

    if eng in ["webkit", "safari_mobile"]:
        binary = find_browser_binary("webkit")
        return eng, None, binary

    if eng == "chrome_mobile":
        chrome_bin = find_browser_binary("chrome")
        return "chrome_mobile", "chrome", chrome_bin

    if eng == "kiwi_mobile":
        kiwi_bin = find_browser_binary("kiwi_mobile")
        if kiwi_bin:
            return "kiwi_mobile", None, kiwi_bin
        log_fn("[BrowserManager] Dedicated older Chromium binary for kiwi_mobile not found (set KIWI_CHROMIUM_PATH to use one); falling back to bundled Chromium.")
        return "kiwi_mobile", None, None

    if eng in ["opera", "opera_mini"]:
        binary = find_browser_binary("opera")
        if binary:
            return eng, None, binary
        else:
            log_fn(f"[BrowserManager] Opera binary not found. Falling back to Chromium for {eng}.")
            return eng, "chrome", None

    if eng in ["msedge", "edge"]:
        binary = find_browser_binary("msedge")
        if binary:
            if binary in ["/usr/bin/microsoft-edge-stable", "/usr/bin/microsoft-edge", "/opt/microsoft/msedge/msedge"]:
                return "msedge", "msedge", None
            return "msedge", None, binary
        else:
            log_fn(f"[BrowserManager] Warning: Microsoft Edge binary not found. Falling back to Google Chrome.")
            eng = "chrome"

    if eng == "brave":
        binary = find_browser_binary("brave")
        if binary:
            return "brave", None, binary
        else:
            log_fn(f"[BrowserManager] Warning: Brave Browser binary not found. Falling back to Google Chrome.")
            eng = "chrome"

    # Default: Chrome
    chrome_bin = find_browser_binary("chrome")
    return "chrome", "chrome", chrome_bin

def get_launch_kwargs(
    engine: str = "chrome",
    user_data_dir: Optional[str] = None,
    headless: bool = False,
    permissions: Optional[List[str]] = None,
    extra_args: Optional[List[str]] = None,
    incognito: bool = False,
    log_fn=print
) -> Tuple[Dict[str, Any], str]:
    """
    Generates kwargs dictionary for persistent context launch.
    """
    resolved_engine, channel, executable_path = resolve_engine(engine, log_fn=log_fn)
    
    args = list(COMMON_STEALTH_ARGS)
    if extra_args:
        args.extend(extra_args)

    if incognito:
        if resolved_engine == "firefox":
            if "-private-window" not in args:
                args.append("-private-window")
        elif resolved_engine in ["opera", "opera_mini"]:
            if "--private" not in args:
                args.extend(["--private", "--incognito"])
        elif resolved_engine == "msedge":
            if "--inprivate" not in args:
                args.extend(["--inprivate", "--incognito"])
        else:
            if "--incognito" not in args:
                args.append("--incognito")

    if resolved_engine == "brave":
        args.extend(BRAVE_EXTRA_ARGS)
    elif resolved_engine == "msedge":
        args.extend(EDGE_EXTRA_ARGS)
    elif resolved_engine in ["opera", "opera_mini"]:
        args.extend(OPERA_EXTRA_ARGS)

    kwargs: Dict[str, Any] = {
        "headless": headless,
        "args": args,
        "ignore_default_args": STRIP_AUTOMATION_ARGS,
        "no_viewport": True
    }

    if resolved_engine == "opera_mini":
        if "--start-maximized" in args:
            args.remove("--start-maximized")
        args.append("--window-size=430,900")
        kwargs["user_agent"] = OPERA_MINI_USER_AGENT
        kwargs["viewport"] = OPERA_MINI_VIEWPORT
        kwargs["is_mobile"] = True
        kwargs["has_touch"] = True
        kwargs["no_viewport"] = False
    elif resolved_engine == "chrome_mobile":
        if "--start-maximized" in args:
            args.remove("--start-maximized")
        args.append("--window-size=430,900")
        kwargs["user_agent"] = "Mozilla/5.0 (Linux; Android 14; Pixel 7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/133.0.0.0 Mobile Safari/537.36"
        kwargs["viewport"] = {"width": 412, "height": 839}
        kwargs["device_scale_factor"] = 2.625
        kwargs["is_mobile"] = True
        kwargs["has_touch"] = True
        kwargs["no_viewport"] = False
    elif resolved_engine == "kiwi_mobile":
        if "--start-maximized" in args:
            args.remove("--start-maximized")
        args.append("--window-size=400,860")
        kwargs["user_agent"] = KIWI_MOBILE_USER_AGENT
        kwargs["viewport"] = KIWI_MOBILE_VIEWPORT
        kwargs["device_scale_factor"] = 3.0
        kwargs["is_mobile"] = True
        kwargs["has_touch"] = True
        kwargs["no_viewport"] = False
    elif resolved_engine == "opera" and os.name != "nt":
        kwargs["user_agent"] = "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/128.0.0.0 Safari/537.36 OPR/114.0.0.0"

    kwargs["env"] = get_display_env()

    if user_data_dir:
        kwargs["user_data_dir"] = os.path.abspath(user_data_dir)

    if permissions:
        kwargs["permissions"] = permissions

    if executable_path:
        kwargs["executable_path"] = executable_path
    elif channel:
        kwargs["channel"] = channel

    log_fn(f"[BrowserManager] Resolved Engine: {resolved_engine.upper()} | Target: {executable_path or channel} | Incognito: {incognito} | Headless: {headless}")
    return kwargs, resolved_engine

def resolve_egress_timezone(proxy: Optional[Dict[str, Any]] = None, timeout: float = 3.5) -> Optional[str]:
    """Resolves the IANA timezone of the active egress IP (VPN or proxy) to prevent OS-clock leaks."""
    import json
    import urllib.request

    handlers = []
    if proxy and proxy.get("server"):
        server = str(proxy["server"]).strip()
        if server.startswith(("http://", "https://")):
            handlers.append(urllib.request.ProxyHandler({"http": server, "https": server}))
        else:
            # Skip auto-lookup if a non-HTTP proxy (e.g. SOCKS) is set without PySocks,
            # so we never accidentally query over the unproxied interface.
            return None

    opener = urllib.request.build_opener(*handlers)
    endpoints = [
        ("http://ip-api.com/json/?fields=status,timezone", "timezone"),
        ("https://ipwho.is/", "timezone"),
        ("https://ipapi.co/json/", "timezone"),
    ]
    for url, key in endpoints:
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
            with opener.open(req, timeout=timeout) as resp:
                data = json.loads(resp.read().decode("utf-8", errors="replace"))
            if isinstance(data, dict):
                if url.startswith("http://ip-api.com") and data.get("status") != "success":
                    continue
                val = data.get(key)
                if isinstance(val, dict):
                    val = val.get("id")
                if isinstance(val, str) and "/" in val:
                    return val.strip()
        except Exception:
            continue
    return None

def launch_browser_context(
    playwright_instance=None,
    engine: str = "chrome",
    incognito: bool = True,
    user_data_dir: Optional[str] = None,
    headless: bool = False,
    permissions: Optional[List[str]] = None,
    extra_args: Optional[List[str]] = None,
    proxy: Optional[Dict[str, Any]] = None,
    timezone_id: Optional[str] = None,
    log_fn=print
):
    """
    Primary, unified browser launcher supporting Chrome, Firefox, Opera, and Opera Mini.
    Enforces incognito/private browsing mode across all engines when incognito=True.
    Returns (context, resolved_engine_name).
    """
    setup_display_env()
    eng_clean = (engine or "chrome").lower().strip()

    if not user_data_dir:
        import tempfile
        user_data_dir = tempfile.mkdtemp(prefix=f"{eng_clean}_incognito_")
    os.makedirs(user_data_dir, exist_ok=True)
    cleanup_profile_locks(user_data_dir)

    # Proxy check if not explicitly provided
    if proxy is None:
        try:
            from stealth_config import get_safe_proxy_kwargs
            proxy_kw = get_safe_proxy_kwargs()
            if "proxy" in proxy_kw:
                proxy = proxy_kw["proxy"]
                log_fn(f"[BrowserManager] Routing browser via proxy: {proxy.get('server')}")
        except Exception:
            pass

    # Match browser timezone to active egress IP (VPN / proxy) unless caller explicitly specifies/disables it
    resolved_tz: Optional[str] = None
    if timezone_id is None and eng_clean != "camoufox":
        resolved_tz = resolve_egress_timezone(proxy=proxy)
        if resolved_tz:
            log_fn(f"[BrowserManager] Applying egress-matched timezone: {resolved_tz}")
    elif isinstance(timezone_id, str) and timezone_id.strip():
        resolved_tz = timezone_id.strip()

    # --- CAMOUFOX LAUNCH PIPELINE ---
    if eng_clean == "camoufox":
        import playwright.sync_api
        try:
            from camoufox.sync_api import NewBrowser
        except ImportError:
            raise RuntimeError("Camoufox package not installed in environment. Run `pip install camoufox`")

        owns_pw = (playwright_instance is None)
        pw_driver = playwright_instance if (playwright_instance and hasattr(playwright_instance, "firefox")) else playwright.sync_api.sync_playwright().start()

        cf_launch_kw: Dict[str, Any] = {
            "persistent_context": True,
            "headless": headless,
            "user_data_dir": os.path.abspath(user_data_dir),
            "i_know_what_im_doing": True,
            "env": get_display_env()
        }
        if proxy:
            cf_launch_kw["proxy"] = proxy
        if extra_args:
            cf_launch_kw["args"] = extra_args

        log_fn(f"[BrowserManager] Launching Camoufox Stealth Engine (Incognito: {incognito}, Display: {os.environ.get('DISPLAY')})")
        context = NewBrowser(pw_driver, **cf_launch_kw)

        # Bring Camoufox window to the foreground on display :0
        raise_browser_window("camoufox")

        # Safe close wrapper
        if owns_pw:
            orig_close = context.close
            def _safe_close_cf():
                try:
                    orig_close()
                finally:
                    try: pw_driver.stop()
                    except Exception: pass
            context.close = _safe_close_cf

        return context, "camoufox"

    # --- FIREFOX LAUNCH PIPELINE ---
    if eng_clean == "firefox":
        import playwright.sync_api
        owns_pw = (playwright_instance is None)
        pw_driver = playwright_instance if (playwright_instance and hasattr(playwright_instance, "firefox")) else playwright.sync_api.sync_playwright().start()
        ff_args = []
        if extra_args:
            ff_args.extend(extra_args)

        ff_prefs = dict(FIREFOX_USER_PREFS)
        if incognito:
            ff_prefs["browser.privatebrowsing.autostart"] = True

        launch_kw: Dict[str, Any] = {
            "headless": headless,
            "args": ff_args,
            "firefox_user_prefs": ff_prefs,
            "env": get_display_env()
        }
        if user_data_dir:
            launch_kw["user_data_dir"] = os.path.abspath(user_data_dir)
        else:
            import tempfile
            launch_kw["user_data_dir"] = tempfile.mkdtemp(prefix="firefox_incognito_")

        ff_bin = find_browser_binary("firefox")
        if ff_bin:
            launch_kw["executable_path"] = ff_bin

        if proxy:
            launch_kw["proxy"] = proxy
        if resolved_tz:
            launch_kw["timezone_id"] = resolved_tz

        log_fn(f"[BrowserManager] Launching Mozilla Firefox (Incognito: {incognito}, Display: {os.environ.get('DISPLAY')})")
        context = pw_driver.firefox.launch_persistent_context(**launch_kw)

        # Bring Firefox window to the foreground on display :0
        raise_browser_window("firefox")

        # Apply stealth init script to Firefox
        context.add_init_script(FIREFOX_STEALTH_JS)

        # Safe close wrapper to ensure playwright runner stops cleanly if we created pw
        if owns_pw:
            orig_close = context.close
            def _safe_close():
                try:
                    orig_close()
                finally:
                    try: pw_driver.stop()
                    except Exception: pass
            context.close = _safe_close

        return context, "firefox"

    # --- WEBKIT / SAFARI LAUNCH PIPELINE (WebKit Desktop & Safari Mobile) ---
    if eng_clean in ["webkit", "safari_mobile"]:
        import playwright.sync_api
        owns_pw = True
        if playwright_instance and hasattr(playwright_instance, "webkit") and "patchright" not in getattr(playwright_instance, "__module__", ""):
            pw_driver = playwright_instance
            owns_pw = False
        else:
            pw_driver = playwright.sync_api.sync_playwright().start()

        launch_kw: Dict[str, Any] = {
            "headless": headless,
            "env": get_display_env()
        }
        if user_data_dir:
            launch_kw["user_data_dir"] = os.path.abspath(user_data_dir)
        else:
            import tempfile
            launch_kw["user_data_dir"] = tempfile.mkdtemp(prefix=f"{eng_clean}_incognito_")

        if eng_clean == "safari_mobile":
            device_cfg = {k: v for k, v in pw_driver.devices.get("iPhone 15 Pro Max", {}).items() if k != "default_browser_type"}
            launch_kw.update(device_cfg)

        if proxy:
            launch_kw["proxy"] = proxy
        if resolved_tz:
            launch_kw["timezone_id"] = resolved_tz

        if extra_args:
            launch_kw["args"] = extra_args

        log_fn(f"[BrowserManager] Launching WebKit/Safari Engine: {eng_clean.upper()} (Incognito: {incognito}, Display: {os.environ.get('DISPLAY')})")
        context = pw_driver.webkit.launch_persistent_context(**launch_kw)

        raise_browser_window("webkit")

        # Stealth JS for WebKit
        context.add_init_script(FIREFOX_STEALTH_JS)

        if owns_pw:
            orig_close = context.close
            def _safe_close_webkit():
                try: orig_close()
                finally:
                    try: pw_driver.stop()
                    except Exception: pass
            context.close = _safe_close_webkit

        return context, eng_clean

    # --- CHROMIUM-BASED LAUNCH PIPELINE (Chrome, Opera, Opera Mini, Brave, Edge, Chrome Mobile) ---
    import patchright.sync_api
    pw_driver = playwright_instance or patchright.sync_api.sync_playwright().start()
    owns_pw = (playwright_instance is None)

    for attempt in range(2):
        try:
            if user_data_dir:
                cleanup_profile_locks(user_data_dir)

            kwargs, resolved_eng = get_launch_kwargs(
                engine=eng_clean,
                user_data_dir=user_data_dir,
                headless=headless,
                permissions=permissions or ["camera", "microphone"],
                extra_args=extra_args,
                incognito=incognito,
                log_fn=log_fn
            )
            if proxy:
                kwargs["proxy"] = proxy
            if resolved_tz:
                kwargs["timezone_id"] = resolved_tz

            try:
                context = pw_driver.chromium.launch_persistent_context(**kwargs)
            except Exception as e_launch:
                err_text = str(e_launch)
                is_session_conflict = any(k in err_text for k in ["Opening in existing browser session", "already in use", "Target page, context or browser has been closed"])
                
                if user_data_dir:
                    cleanup_profile_locks(user_data_dir)

                if os.name == "nt" and (is_session_conflict or kwargs.get("channel") == "chrome" or kwargs.get("executable_path")):
                    log_fn(f"[BrowserManager] Notice: Chrome instance conflict detected ({err_text[:120]}). Initiating resilient isolated fallback...")
                    # Fallback 1: Try Microsoft Edge if installed
                    try:
                        kw_edge = dict(kwargs)
                        kw_edge.pop("executable_path", None)
                        kw_edge["channel"] = "msedge"
                        context = pw_driver.chromium.launch_persistent_context(**kw_edge)
                        resolved_eng = "msedge"
                    except Exception:
                        # Fallback 2: Pure Playwright bundled Chromium (completely isolated from desktop browsers)
                        kw_bundled = dict(kwargs)
                        kw_bundled.pop("executable_path", None)
                        kw_bundled.pop("channel", None)
                        context = pw_driver.chromium.launch_persistent_context(**kw_bundled)
                        resolved_eng = "chrome"
                elif os.name == "nt" and kwargs.get("executable_path") and not os.path.exists(str(kwargs.get("executable_path"))):
                    kwargs.pop("executable_path", None)
                    kwargs["channel"] = "chrome"
                    context = pw_driver.chromium.launch_persistent_context(**kwargs)
                else:
                    raise e_launch

            # Bring browser window to the foreground on display :0
            raise_browser_window(resolved_eng)

            # Apply native CDP platform/touch emulation for mobile Chromium profiles
            if resolved_eng in ("chrome_mobile", "opera_mini", "kiwi_mobile"):
                mobile_ua = kwargs.get("user_agent") or OPERA_MINI_USER_AGENT
                if resolved_eng == "kiwi_mobile":
                    ua_metadata = {
                        "brands": [
                            {"brand": "Chromium", "version": "124"},
                            {"brand": "Not-A.Brand", "version": "99"},
                            {"brand": "Kiwi", "version": "124"},
                        ],
                        "fullVersionList": [
                            {"brand": "Chromium", "version": "124.0.6327.4"},
                            {"brand": "Not-A.Brand", "version": "99.0.0.0"},
                            {"brand": "Kiwi", "version": "124.0.6327.4"},
                        ],
                        "platform": "Android",
                        "platformVersion": "11.0.0",
                        "architecture": "",
                        "model": "CPH2269",
                        "mobile": True,
                    }
                else:
                    ua_metadata = {
                        "brands": [
                            {"brand": "Chromium", "version": "133"},
                            {"brand": "Not(A:Brand", "version": "24"},
                            {"brand": "Google Chrome", "version": "133"},
                        ],
                        "fullVersionList": [
                            {"brand": "Chromium", "version": "133.0.6943.137"},
                            {"brand": "Not(A:Brand", "version": "24.0.0.0"},
                            {"brand": "Google Chrome", "version": "133.0.6943.137"},
                        ],
                        "platform": "Android",
                        "platformVersion": "14.0.0",
                        "architecture": "",
                        "model": "Pixel 7",
                        "mobile": True,
                    }
                def _apply_mobile_cdp(pg):
                    try:
                        cdp = context.new_cdp_session(pg)
                        cdp.send("Emulation.setUserAgentOverride", {
                            "userAgent": mobile_ua,
                            "platform": "Linux armv8l",
                            "userAgentMetadata": ua_metadata,
                        })
                        cdp.send("Emulation.setTouchEmulationEnabled", {"enabled": True, "maxTouchPoints": 5})
                    except Exception:
                        pass
                for pg in list(context.pages):
                    _apply_mobile_cdp(pg)
                context.on("page", _apply_mobile_cdp)

            # Apply stealth init script matching the resolved engine
            from stealth_config import apply_stealth_to_context
            apply_stealth_to_context(context, engine=resolved_eng)

            if owns_pw:
                orig_close = context.close
                def _safe_close_chrom():
                    try: orig_close()
                    finally:
                        try: pw_driver.stop()
                        except Exception: pass
                context.close = _safe_close_chrom

            return context, resolved_eng

        except Exception as e:
            err_str = str(e).lower()
            if attempt == 0 and ("existing browser session" in err_str or "singleton" in err_str):
                log_fn(f"[BrowserManager] Cleaning singleton locks and retrying launch...")
                if user_data_dir:
                    cleanup_profile_locks(user_data_dir)
                time.sleep(2.0)
            else:
                if owns_pw:
                    try: pw_driver.stop()
                    except Exception: pass
                raise e

def launch_persistent_context_with_fallback(
    playwright_instance,
    engine: str = "chrome",
    fallback_engines: Optional[List[str]] = None,
    user_data_dir: Optional[str] = None,
    headless: bool = False,
    permissions: Optional[List[str]] = None,
    extra_args: Optional[List[str]] = None,
    log_fn=print
):
    """Backwards-compatible launch with fallback wrapper."""
    return launch_browser_context(
        playwright_instance=playwright_instance,
        engine=engine,
        incognito=True,
        user_data_dir=user_data_dir,
        headless=headless,
        permissions=permissions,
        extra_args=extra_args,
        log_fn=log_fn
    )
