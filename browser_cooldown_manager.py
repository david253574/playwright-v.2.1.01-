import os
import json
import time
from typing import Dict, Any, List, Tuple, Optional

COOLDOWNS_FILE = "browser_cooldowns.json"
DEFAULT_COOLDOWN_MINUTES = 15

SUPPORTED_ENGINES = {
    "chrome": "Google Chrome (Default)",
    "firefox": "Mozilla Firefox",
    "camoufox": "Camoufox (Stealth Anti-Detect Firefox)",
    "opera_mini": "Opera Mini (Private Mobile)",
    "opera": "Opera Desktop",
    "msedge": "Microsoft Edge",
    "brave": "Brave Browser",
    "webkit": "WebKit / Safari Engine (Desktop)",
    "safari_mobile": "Safari Mobile (Apple iPhone 15 Pro Max)"
}

def load_cooldowns() -> Dict[str, Any]:
    """Loads current browser usage timestamps and stats from disk."""
    if os.path.exists(COOLDOWNS_FILE):
        try:
            with open(COOLDOWNS_FILE, "r") as f:
                data = json.load(f)
                if isinstance(data, dict):
                    return data
        except Exception:
            pass
    return {}

def save_cooldowns(data: Dict[str, Any]):
    """Persists browser usage timestamps and stats to disk."""
    try:
        with open(COOLDOWNS_FILE, "w") as f:
            json.dump(data, f, indent=2)
    except Exception:
        pass

def get_engine_status(engine_key: str, cooldown_minutes: int = DEFAULT_COOLDOWN_MINUTES) -> Dict[str, Any]:
    """Returns real-time status and cooldown information for a specific browser engine."""
    cooldowns = load_cooldowns()
    engine_data = cooldowns.get(engine_key, {})
    
    last_used = engine_data.get("last_used", 0)
    total_creations = engine_data.get("total_creations", 0)
    last_account_id = engine_data.get("last_account_id")
    
    cooldown_seconds = cooldown_minutes * 60
    now = time.time()
    elapsed = now - last_used
    
    if last_used == 0:
        is_ready = True
        remaining_seconds = 0
        status_text = "Ready (Never Used)"
        cooldown_str = "Available now"
        last_used_str = "Never"
    elif elapsed >= cooldown_seconds:
        is_ready = True
        remaining_seconds = 0
        status_text = "Ready"
        cooldown_str = "Available now"
        mins_ago = int(elapsed // 60)
        last_used_str = f"{mins_ago}m ago" if mins_ago < 60 else f"{mins_ago // 60}h {mins_ago % 60}m ago"
    else:
        is_ready = False
        remaining_seconds = int(cooldown_seconds - elapsed)
        rem_m = remaining_seconds // 60
        rem_s = remaining_seconds % 60
        status_text = f"In Cooldown ({rem_m}m {rem_s}s left)"
        cooldown_str = f"{rem_m}m {rem_s}s left"
        mins_ago = int(elapsed // 60)
        last_used_str = f"{mins_ago}m ago"
        
    return {
        "engine_key": engine_key,
        "engine_name": SUPPORTED_ENGINES.get(engine_key, engine_key),
        "is_ready": is_ready,
        "remaining_seconds": remaining_seconds,
        "status_text": status_text,
        "cooldown_str": cooldown_str,
        "last_used": last_used,
        "last_used_str": last_used_str,
        "total_creations": total_creations,
        "last_account_id": last_account_id
    }

def get_all_engine_statuses(cooldown_minutes: int = DEFAULT_COOLDOWN_MINUTES) -> List[Dict[str, Any]]:
    """Returns a status summary for all supported browser engines."""
    return [get_engine_status(eng, cooldown_minutes=cooldown_minutes) for eng in SUPPORTED_ENGINES]

def get_next_available_engine(
    preferred: str = "auto",
    cooldown_minutes: int = DEFAULT_COOLDOWN_MINUTES
) -> Tuple[str, bool, int, str]:
    """
    Selects the optimal browser engine.
    - If preferred is 'auto':
      Picks the engine that is ready and has been resting the longest.
      If all engines are in cooldown, picks the one closest to finishing cooldown.
    - If preferred is a specific engine:
      Returns that engine's ready status and remaining wait time.
    Returns: (engine_key, is_ready, remaining_seconds, detail_message)
    """
    pref_clean = (preferred or "auto").lower().strip()
    
    if pref_clean in SUPPORTED_ENGINES:
        stat = get_engine_status(pref_clean, cooldown_minutes=cooldown_minutes)
        if stat["is_ready"]:
            return pref_clean, True, 0, f"{stat['engine_name']} is ready."
        else:
            return pref_clean, False, stat["remaining_seconds"], f"{stat['engine_name']} is in cooldown ({stat['cooldown_str']})."

    # Auto mode: Evaluate all engines
    statuses = get_all_engine_statuses(cooldown_minutes=cooldown_minutes)
    ready_engines = [s for s in statuses if s["is_ready"]]
    
    if ready_engines:
        # Pick the ready engine that was used the longest time ago (or never used)
        best = min(ready_engines, key=lambda s: s["last_used"])
        return best["engine_key"], True, 0, f"Auto-selected {best['engine_name']} (rested: {best['last_used_str']})."
    
    # All engines are currently in cooldown: pick the one closest to expiring
    soonest = min(statuses, key=lambda s: s["remaining_seconds"])
    return soonest["engine_key"], False, soonest["remaining_seconds"], (
        f"All engines in cooldown. {soonest['engine_name']} will be available in {soonest['cooldown_str']}."
    )

def record_engine_used(engine_key: str, account_id: Optional[str] = None):
    """Records that a browser engine was used for account creation, starting its cooldown."""
    eng_clean = (engine_key or "chrome").lower().strip()
    # Normalize aliases
    if eng_clean in ["google-chrome", "google_chrome", "default"]:
        eng_clean = "chrome"
    elif eng_clean in ["edge", "microsoft-edge", "microsoft_edge"]:
        eng_clean = "msedge"
    elif eng_clean in ["brave-browser", "brave_browser"]:
        eng_clean = "brave"
    elif eng_clean in ["opera-desktop", "opera_desktop"]:
        eng_clean = "opera"
    elif eng_clean in ["opera-mini", "operamini"]:
        eng_clean = "opera_mini"
    elif eng_clean in ["safari", "webkit_desktop", "safari_desktop"]:
        eng_clean = "webkit"
    elif eng_clean in ["iphone", "iphone15", "safari_ios", "apple_iphone_15_pro_max"]:
        eng_clean = "safari_mobile"
    elif eng_clean not in SUPPORTED_ENGINES:
        eng_clean = "chrome"
        
    cooldowns = load_cooldowns()
    entry = cooldowns.get(eng_clean, {})
    entry["last_used"] = time.time()
    entry["total_creations"] = entry.get("total_creations", 0) + 1
    if account_id:
        entry["last_account_id"] = account_id
    cooldowns[eng_clean] = entry
    save_cooldowns(cooldowns)

def reset_cooldown(engine_key: str):
    """Resets the cooldown for a specific engine."""
    eng_clean = engine_key.lower().strip()
    cooldowns = load_cooldowns()
    if eng_clean in cooldowns:
        cooldowns[eng_clean]["last_used"] = 0
        save_cooldowns(cooldowns)
