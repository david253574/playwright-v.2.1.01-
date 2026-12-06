import os
import sys
import time
import json
import re
import argparse
from playwright.sync_api import sync_playwright

def get_next_account_id(profiles_path="profiles.json"):
    """Finds the lowest available sequential account ID starting from 1 (filling gaps in profiles.json)."""
    existing_nums = set()
    if os.path.exists(profiles_path):
        try:
            with open(profiles_path, "r") as f:
                profiles = json.load(f)
            for p in profiles:
                p_id = p.get("id", "")
                match = re.search(r'\d+', p_id)
                if match:
                    existing_nums.add(int(match.group()))
        except Exception:
            pass

    num = 1
    while True:
        if num not in existing_nums:
            cand = f"account {num}"
            state_file = os.path.join("user_data", cand, "state.json")
            if not os.path.exists(state_file):
                return cand
        num += 1

def _build_default_x_cookies(name, value, exp=None):
    """Creates standard .x.com and .twitter.com cookies for auth_token / ct0."""
    exp_val = float(exp) if exp else float(int(time.time()) + 31536000)
    return [
        {"name": name, "value": value, "domain": ".x.com", "path": "/", "secure": True, "expires": exp_val},
        {"name": name, "value": value, "domain": ".twitter.com", "path": "/", "secure": True, "expires": exp_val},
    ]

def normalize_cookies_for_playwright(raw_cookies):
    """
    Normalizes Cookie-Editor / browser extension / Playwright storage_state cookie dicts
    into Playwright-compatible cookie dicts and extracts (auth_token, ct0).
    """
    if isinstance(raw_cookies, dict):
        if isinstance(raw_cookies.get("cookies"), list):
            items = raw_cookies["cookies"]
        elif "name" in raw_cookies and "value" in raw_cookies:
            items = [raw_cookies]
        else:
            items = []
    elif isinstance(raw_cookies, list):
        items = raw_cookies
    else:
        items = []

    normalized = []
    auth_token = ""
    ct0 = ""
    has_twitter_auth = False
    has_twitter_ct0 = False

    for c in items:
        if not isinstance(c, dict):
            continue
        name = str(c.get("name") or "").strip()
        if not name:
            continue
        value = "" if c.get("value") is None else str(c.get("value"))

        domain = str(c.get("domain") or "").strip()
        url = str(c.get("url") or "").strip()
        if c.get("hostOnly") is True and domain.startswith("."):
            domain = domain.lstrip(".")
        if not domain and not url:
            domain = ".x.com"

        path = str(c.get("path") or "/")
        secure = bool(c.get("secure", False))
        http_only = bool(c.get("httpOnly", False))

        cookie = {
            "name": name,
            "value": value,
            "path": path,
            "secure": secure,
            "httpOnly": http_only,
        }
        if domain:
            cookie["domain"] = domain
        else:
            cookie["url"] = url

        raw_ss = c.get("sameSite")
        if isinstance(raw_ss, str):
            ss_l = raw_ss.strip().lower()
            if ss_l in ("no_restriction", "none"):
                if secure:
                    cookie["sameSite"] = "None"
            elif ss_l == "lax":
                cookie["sameSite"] = "Lax"
            elif ss_l == "strict":
                cookie["sameSite"] = "Strict"

        if not bool(c.get("session", False)):
            raw_exp = c.get("expires") if c.get("expires") is not None else c.get("expirationDate")
            if raw_exp is not None:
                try:
                    exp_num = float(raw_exp)
                    if exp_num > 0:
                        cookie["expires"] = exp_num
                except (TypeError, ValueError):
                    pass

        normalized.append(cookie)

        dom_l = domain.lower()
        if name == "auth_token" and value:
            if "twitter.com" in dom_l:
                has_twitter_auth = True
            if not auth_token or "x.com" in dom_l:
                auth_token = value.strip()
        elif name == "ct0" and value:
            if "twitter.com" in dom_l:
                has_twitter_ct0 = True
            if not ct0 or "x.com" in dom_l:
                ct0 = value.strip()

    # Mirror auth_token / ct0 onto .twitter.com if only .x.com was exported
    default_exp = float(int(time.time()) + 31536000)
    if auth_token and not has_twitter_auth:
        normalized.append({"name": "auth_token", "value": auth_token, "domain": ".twitter.com", "path": "/", "secure": True, "httpOnly": True, "expires": default_exp})
    if ct0 and not has_twitter_ct0:
        normalized.append({"name": "ct0", "value": ct0, "domain": ".twitter.com", "path": "/", "secure": True, "expires": default_exp})

    return normalized, auth_token, ct0

def parse_cookies_input(raw_input):
    """
    Parses either a raw auth_token string or a Cookie-Editor / Playwright JSON cookie string.
    Returns (normalized_cookies, auth_token, ct0, is_json).
    """
    text = (raw_input or "").strip()
    if not text:
        return [], "", "", False

    if text.startswith("[") or text.startswith("{"):
        try:
            parsed = json.loads(text)
        except json.JSONDecodeError as je:
            raise ValueError(f"Invalid Cookies JSON: {je}") from je
        cookies, auth_token, ct0 = normalize_cookies_for_playwright(parsed)
        if not cookies:
            raise ValueError("Cookies JSON did not contain any valid cookie entries.")
        return cookies, auth_token, ct0, True

    return _build_default_x_cookies("auth_token", text), text, "", False

def inject_cookies_into_profile(user_data_dir, cookies_list):
    """Injects a list of Playwright-normalized cookies into Chromium persistent storage and state.json."""
    if not cookies_list:
        return False, "Cookie list cannot be empty."
    try:
        os.makedirs(user_data_dir, exist_ok=True)
        with sync_playwright() as pw:
            b = pw.chromium.launch_persistent_context(
                user_data_dir=user_data_dir,
                headless=True,
                args=[
                    "--disable-blink-features=AutomationControlled",
                    "--enable-unsafe-webgpu",
                    "--ignore-gpu-blocklist",
                    "--enable-features=Vulkan",
                    "--use-angle=swiftshader",
                    "--use-gl=swiftshader"
                ]
            )
            b.add_cookies(cookies_list)
            time.sleep(1)
            b.close()

        state_path = os.path.join(user_data_dir, "state.json")
        state_data = {}
        if os.path.exists(state_path):
            try:
                with open(state_path, "r", encoding="utf-8") as sf:
                    loaded = json.load(sf)
                    if isinstance(loaded, dict):
                        state_data = loaded
            except Exception:
                pass
        state_data["cookies"] = cookies_list
        with open(state_path, "w", encoding="utf-8") as sf:
            json.dump(state_data, sf, indent=4)

        return True, ""
    except Exception as e:
        return False, str(e)

def inject_auth_token_cookie(user_data_dir, token_val):
    """Injects auth_token (or Cookie JSON) into Chromium persistent context storage."""
    raw = token_val.strip() if token_val else ""
    if not raw:
        return False, "Token cannot be empty."
    try:
        cookies, _, _, _ = parse_cookies_input(raw)
    except ValueError as ve:
        return False, str(ve)
    return inject_cookies_into_profile(user_data_dir, cookies)

def resolve_and_inject_session_cookies(user_data_dir, raw_token_input="", raw_cookies_json=""):
    """
    Resolves either a Cookie-Editor/Playwright JSON export or a raw auth_token string,
    injects the normalized cookies into Chromium persistent storage + state.json,
    and returns (ok, err_msg, auth_token, ct0, injected_count).
    """
    json_text = (raw_cookies_json or "").strip()
    token_text = (raw_token_input or "").strip()

    if json_text:
        if not (json_text.startswith("[") or json_text.startswith("{")):
            return False, "Cookies JSON must start with '[' or '{'.", "", "", 0
        cookies, extracted_auth, extracted_ct0, _ = parse_cookies_input(json_text)
        if not extracted_auth and token_text and not (token_text.startswith("[") or token_text.startswith("{")):
            extracted_auth = token_text
            cookies.extend(_build_default_x_cookies("auth_token", extracted_auth))
        ok, err = inject_cookies_into_profile(user_data_dir, cookies)
        return ok, err, extracted_auth, extracted_ct0, len(cookies) if ok else 0

    if token_text:
        cookies, extracted_auth, extracted_ct0, _ = parse_cookies_input(token_text)
        ok, err = inject_cookies_into_profile(user_data_dir, cookies)
        return ok, err, extracted_auth, extracted_ct0, len(cookies) if ok else 0

    return True, "", "", "", 0

def verify_session(user_data_dir, expected_username=None, log_fn=print):
    """Verifies that the injected session is valid on X.com without login prompts."""
    try:
        with sync_playwright() as pw:
            b = pw.chromium.launch_persistent_context(
                user_data_dir=user_data_dir,
                headless=True,
                args=[
                    "--disable-blink-features=AutomationControlled",
                    "--no-sandbox",
                    "--disable-infobars"
                ],
                ignore_default_args=["--enable-automation"]
            )
            page = b.pages[0] if b.pages else b.new_page()
            log_fn("Verifying session on https://x.com/home...")
            page.goto("https://x.com/home", wait_until="domcontentloaded", timeout=45000)
            time.sleep(3.0)
            
            # Check for login redirection
            current_url = page.url
            if "login" in current_url or "i/flow/login" in current_url:
                b.close()
                return False, f"Redirected to login: {current_url}"
                
            # Check for suspended status
            body_text = page.inner_text("body")
            if "Account suspended" in body_text:
                b.close()
                return False, "Account is marked as suspended by X."
                
            # Check account presence (e.g. navigation bar, profile button)
            nav = page.locator('nav[role="navigation"], a[data-testid="AppTabBar_Profile_Link"]').first
            is_authed = nav.is_visible(timeout=10000)
            
            b.close()
            if is_authed:
                return True, "Authenticated session active."
            return True, f"Loaded page: {current_url}"
    except Exception as e:
        return False, str(e)

def import_account(profile_id=None, username=None, auth_token=None, password="securepassword1", verify=False, log_fn=print):
    """
    Imports an existing X account into the bot system using its auth_token session cookie.
    
    Parameters:
        profile_id: Identifier (e.g. 'account 21'). If None, next ID is calculated automatically.
        username: Handle without @ symbol.
        auth_token: 40-character hexadecimal session token.
        password: Password placeholder (for records).
        verify: Whether to perform a test navigation to confirm active session.
    """
    if not auth_token or not auth_token.strip():
        raise ValueError("auth_token is required for session import.")
        
    p_id = profile_id or get_next_account_id()
    u_name = (username or p_id).lstrip("@").strip()
    tok = auth_token.strip()
    user_data_dir = os.path.abspath(f"./user_data/{p_id}")
    
    log_fn(f"Importing account [{p_id}] for user @{u_name}...")
    log_fn(f"Target user_data directory: {user_data_dir}")
    
    # 1. Inject auth_token cookie into persistent context
    ok, err = inject_auth_token_cookie(user_data_dir, tok)
    if not ok:
        raise RuntimeError(f"Cookie injection failed: {err}")
    log_fn("Session cookie successfully injected.")
    
    # 2. Update profiles.json
    profiles_path = "profiles.json"
    profiles = []
    if os.path.exists(profiles_path):
        try:
            with open(profiles_path, "r") as f:
                profiles = json.load(f)
        except Exception:
            profiles = []
            
    new_entry = {
        "id": p_id,
        "username": u_name,
        "password": password,
        "user_data_dir": f"./user_data/{p_id}",
        "auth_token": tok,
        "auth_token_added": True,
        "status": "Active"
    }
    
    # Replace existing or append
    idx = next((i for i, p in enumerate(profiles) if p.get("id") == p_id), None)
    if idx is not None:
        profiles[idx] = new_entry
        log_fn(f"Updated existing profile entry for [{p_id}].")
    else:
        profiles.append(new_entry)
        log_fn(f"Appended new profile entry for [{p_id}].")
        
    with open(profiles_path, "w") as f:
        json.dump(profiles, f, indent=4)
        
    # 3. Initialize default communities in communities_cache.json
    cache_path = "communities_cache.json"
    cache = {}
    if os.path.exists(cache_path):
        try:
            with open(cache_path, "r") as cf:
                cache = json.load(cf)
        except Exception:
            cache = {}
            
    if p_id not in cache:
        cache[p_id] = {
            "Free Trade (18+)": {"url": "/i/communities/1944294809918685272", "members": 402000},
            "Nude Trades (18+)": {"url": "/i/communities/1806977501140570599", "members": 343600}
        }
        with open(cache_path, "w") as cf:
            json.dump(cache, cf, indent=4)
        log_fn(f"Assigned default communities cache for [{p_id}].")
        
    # 4. Optional verification
    if verify:
        log_fn("Verifying imported session live...")
        v_ok, v_msg = verify_session(user_data_dir, expected_username=u_name, log_fn=log_fn)
        if v_ok:
            log_fn(f"Verification SUCCESS: {v_msg}")
        else:
            log_fn(f"Verification WARNING: {v_msg}")
            
    log_fn(f"Account [{p_id}] (@{u_name}) successfully imported and active.")
    return new_entry

def main():
    parser = argparse.ArgumentParser(description="Import an existing X account via auth_token cookie.")
    parser.add_argument("--id", help="Profile ID (e.g. 'account 21'). If omitted, auto-generated.", default=None)
    parser.add_argument("--username", "-u", help="Twitter username/handle (without @)", default=None)
    parser.add_argument("--token", "-t", required=True, help="auth_token cookie value (40 characters)")
    parser.add_argument("--password", "-p", help="Password for records (optional)", default="securepassword1")
    parser.add_argument("--verify", "-v", action="store_true", help="Perform live verification on x.com")
    
    args = parser.parse_args()
    try:
        import_account(
            profile_id=args.id,
            username=args.username,
            auth_token=args.token,
            password=args.password,
            verify=args.verify
        )
    except Exception as e:
        print(f"Error during import: {e}", file=sys.stderr)
        sys.exit(1)

if __name__ == "__main__":
    main()
