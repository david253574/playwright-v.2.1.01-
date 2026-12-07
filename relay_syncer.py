"""
relay_syncer.py
Pulls newly created accounts from the user's Vercel + Supabase relay
and imports them into the local profiles.json and ./user_data/ directory.
"""

import json
import os
import secrets
import time
import urllib.parse
import urllib.request

import import_account

RELAY_CONFIG_FILE = "relay_config.json"
_LAST_POLL_TS = 0.0


def generate_user_token() -> str:
    """Generates a cryptographically random, URL-safe user token for the relay."""
    return f"usr_{secrets.token_hex(12)}"


def load_relay_config(config_path=RELAY_CONFIG_FILE):
    default_cfg = {
        "enabled": False,
        "relay_url": "",
        "user_token": "",
        "poll_interval_seconds": 30,
    }
    if os.path.exists(config_path):
        try:
            with open(config_path, "r", encoding="utf-8") as f:
                data = json.load(f)
                if isinstance(data, dict):
                    default_cfg.update(data)
        except Exception:
            pass
    if not str(default_cfg.get("user_token") or "").strip():
        default_cfg["user_token"] = generate_user_token()
        try:
            save_relay_config(default_cfg, config_path=config_path)
        except Exception:
            pass
    return default_cfg


def save_relay_config(cfg, config_path=RELAY_CONFIG_FILE):
    with open(config_path, "w", encoding="utf-8") as f:
        json.dump(cfg, f, indent=4)


def _http_json(url, method="GET", payload=None, timeout=15):
    data = None
    headers = {"Accept": "application/json"}
    if payload is not None:
        data = json.dumps(payload).encode("utf-8")
        headers["Content-Type"] = "application/json"
    req = urllib.request.Request(url, data=data, headers=headers, method=method)
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        raw = resp.read().decode("utf-8")
        return json.loads(raw) if raw else {}


def _save_account_without_auth_token(username, password, phone="", ct0="", log_fn=print):
    """Fallback import when HttpOnly auth_token wasn't captured in browser JS."""
    p_id = import_account.get_next_account_id()
    u_name = (username or p_id).lstrip("@").strip()
    user_data_dir = f"./user_data/{p_id}"
    os.makedirs(os.path.abspath(user_data_dir), exist_ok=True)

    if ct0:
        try:
            cookies = import_account._build_default_x_cookies("ct0", ct0)
            import_account.inject_cookies_into_profile(os.path.abspath(user_data_dir), cookies)
        except Exception:
            pass

    profiles_path = "profiles.json"
    profiles = []
    if os.path.exists(profiles_path):
        try:
            with open(profiles_path, "r", encoding="utf-8") as f:
                profiles = json.load(f)
        except Exception:
            profiles = []

    new_entry = {
        "id": p_id,
        "username": u_name,
        "password": password or "",
        "phone": phone or "",
        "user_data_dir": user_data_dir,
        "auth_token": "",
        "auth_token_added": False,
        "status": "Active",
    }
    profiles.append(new_entry)
    with open(profiles_path, "w", encoding="utf-8") as f:
        json.dump(profiles, f, indent=4)

    cache_path = "communities_cache.json"
    cache = {}
    if os.path.exists(cache_path):
        try:
            with open(cache_path, "r", encoding="utf-8") as cf:
                cache = json.load(cf)
        except Exception:
            cache = {}
    if p_id not in cache:
        cache[p_id] = {
            "Free Trade (18+)": {"url": "/i/communities/1944294809918685272", "members": 402000},
            "Nude Trades (18+)": {"url": "/i/communities/1806977501140570599", "members": 343600},
        }
        with open(cache_path, "w", encoding="utf-8") as cf:
            json.dump(cache, cf, indent=4)

    log_fn(f"[RelaySync] Saved [{p_id}] (@{u_name}) with credentials (no auth_token captured).")
    return new_entry


def sync_from_relay(force=False, log_fn=print):
    """
    Polls the configured Vercel relay for unsynced accounts matching user_token,
    imports them into profiles.json, and acknowledges imported IDs.
    Returns (imported_count, error_message_or_None).
    """
    global _LAST_POLL_TS
    cfg = load_relay_config()
    if not force and not cfg.get("enabled"):
        return 0, None

    relay_url = str(cfg.get("relay_url") or "").strip().rstrip("/")
    user_token = str(cfg.get("user_token") or "").strip()
    if not relay_url or not user_token:
        return 0, None

    interval = max(10, int(cfg.get("poll_interval_seconds") or 30))
    now = time.time()
    if not force and (now - _LAST_POLL_TS) < interval:
        return 0, None
    _LAST_POLL_TS = now

    try:
        pull_url = f"{relay_url}/api/pull?token={urllib.parse.quote(user_token)}"
        res = _http_json(pull_url, method="GET")
        accounts = res.get("accounts") or []
        if not accounts:
            return 0, None

        existing_usernames = set()
        if os.path.exists("profiles.json"):
            try:
                with open("profiles.json", "r", encoding="utf-8") as pf:
                    for p in json.load(pf):
                        u = str(p.get("username") or "").strip().lstrip("@").lower()
                        if u:
                            existing_usernames.add(u)
            except Exception:
                pass

        imported_count = 0
        acked_ids = []

        for acct in accounts:
            acct_id = acct.get("id")
            username = str(acct.get("username") or "").strip().lstrip("@")
            password = str(acct.get("password") or "")
            phone = str(acct.get("phone") or "")
            auth_token = str(acct.get("auth_token") or "").strip()
            ct0 = str(acct.get("ct0") or "").strip()

            if not username:
                if acct_id is not None:
                    acked_ids.append(acct_id)
                continue

            if username.lower() in existing_usernames:
                log_fn(f"[RelaySync] @{username} already exists in profiles.json; acknowledging.")
                if acct_id is not None:
                    acked_ids.append(acct_id)
                continue

            if auth_token:
                import_account.import_account(
                    username=username,
                    auth_token=auth_token,
                    password=password or "securepassword1",
                    verify=False,
                    log_fn=log_fn,
                )
            else:
                _save_account_without_auth_token(
                    username=username,
                    password=password,
                    phone=phone,
                    ct0=ct0,
                    log_fn=log_fn,
                )

            existing_usernames.add(username.lower())
            imported_count += 1
            if acct_id is not None:
                acked_ids.append(acct_id)

        if acked_ids:
            _http_json(
                f"{relay_url}/api/pull",
                method="POST",
                payload={"token": user_token, "ids": acked_ids},
            )
            log_fn(f"[RelaySync] Imported {imported_count} new account(s) from Vercel relay.")

        return imported_count, None
    except Exception as e:
        log_fn(f"[RelaySync] Sync error: {e}")
        return 0, str(e)
