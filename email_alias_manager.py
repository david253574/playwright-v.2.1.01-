import os
import json
import time
import re

ALIASES_FILE = "email_aliases.json"

def clean_gmail_username(email):
    """Extracts username without dots if Gmail."""
    parts = email.split("@")
    if len(parts) != 2:
        return email, ""
    user, domain = parts[0], parts[1].lower()
    return user, domain

def generate_dot_aliases(email, max_count=100):
    """
    Generates stealthy dot-based aliases for Gmail.
    Gmail delivers all period variations to the exact same inbox.
    """
    user, domain = clean_gmail_username(email)
    clean_user = user.replace(".", "")
    n = len(clean_user)
    if n <= 1:
        return [email]
        
    aliases = []
    # Up to 2^(n-1) variations
    limit = min(2**(n - 1), 2048)
    for i in range(1, limit):
        parts = []
        for j in range(n):
            parts.append(clean_user[j])
            if (i >> j) & 1 and j < n - 1:
                parts.append(".")
        candidate = "".join(parts) + "@" + domain
        if candidate not in aliases:
            aliases.append(candidate)
        if len(aliases) >= max_count:
            break
    return aliases

def generate_plus_alias(email, tag):
    """
    Generates a plus-addressed alias: user+tag@domain
    """
    parts = email.split("@")
    if len(parts) != 2:
        return email
    user, domain = parts[0], parts[1]
    # Remove existing plus if any
    base_user = user.split("+")[0]
    # Sanitize tag for email compatibility
    clean_tag = re.sub(r'[^a-zA-Z0-9_.-]', '', str(tag))
    return f"{base_user}+{clean_tag}@{domain}"

def load_aliases():
    """Loads stored aliases from email_aliases.json."""
    if not os.path.exists(ALIASES_FILE):
        return {}
    try:
        with open(ALIASES_FILE, "r") as f:
            return json.load(f)
    except Exception:
        return {}

def save_aliases(aliases_dict):
    """Saves aliases dictionary to email_aliases.json."""
    with open(ALIASES_FILE, "w") as f:
        json.dump(aliases_dict, f, indent=4)

def _collect_blocked_aliases(aliases_dict, exclude_aliases=None):
    """Collects all currently assigned, failed, and explicitly excluded aliases (lowercased)."""
    blocked = {a.strip().lower() for a in (exclude_aliases or []) if a and str(a).strip()}
    for v in aliases_dict.values():
        if not isinstance(v, dict):
            continue
        cur = v.get("alias")
        if cur:
            blocked.add(str(cur).strip().lower())
        for failed in v.get("failed_aliases", []):
            if failed:
                blocked.add(str(failed).strip().lower())
    return blocked

def get_or_create_alias_for_account(
    account_id,
    base_email="davidosili93@gmail.com",
    strategy="dot",
    exclude_aliases=None,
    force_new=False
):
    """
    Retrieves the existing alias for an account or generates a new one.
    strategy: 'plus', 'dot' / 'dot_trick', or 'direct' (raw/exact email)
    """
    clean_base = base_email.strip()
    if strategy in ("direct", "exact", "raw"):
        aliases = load_aliases()
        aliases[account_id] = {
            "account_id": account_id,
            "base_email": clean_base,
            "alias": clean_base,
            "strategy": "direct",
            "created_at": time.strftime("%Y-%m-%d %H:%M:%S")
        }
        save_aliases(aliases)
        return clean_base

    # Force base email to remove unwanted internal dots from base
    user_part, domain = clean_base.split("@")[0].replace(".", ""), clean_base.split("@")[1]
    base_email = f"{user_part}@{domain}"

    aliases = load_aliases()
    existing_entry = aliases.get(account_id) if isinstance(aliases.get(account_id), dict) else {}
    failed_list = list(existing_entry.get("failed_aliases", []))
    exclude_set = {a.strip().lower() for a in (exclude_aliases or []) if a and str(a).strip()}

    if not force_new and existing_entry and existing_entry.get("base_email") == base_email:
        existing_alias = existing_entry.get("alias", "")
        is_failed = (
            existing_entry.get("last_status") == "failed"
            or existing_alias.strip().lower() in {f.strip().lower() for f in failed_list}
        )
        if existing_alias and not is_failed and existing_alias.strip().lower() not in exclude_set:
            return existing_alias

    if force_new and existing_entry.get("alias"):
        prev_alias = existing_entry["alias"]
        if prev_alias not in failed_list:
            failed_list.append(prev_alias)

    for ex in exclude_aliases or []:
        if ex and ex not in failed_list:
            failed_list.append(ex)

    blocked_aliases = _collect_blocked_aliases(aliases, exclude_aliases=failed_list)
    clean_id = account_id.replace(" ", "_").lower()

    if strategy in ("dot", "dot_trick"):
        candidates = generate_dot_aliases(base_email, max_count=200)
        chosen = next((c for c in candidates if c.lower() not in blocked_aliases), None)
        if not chosen:
            suffix = 1
            while True:
                cand = generate_plus_alias(base_email, f"{clean_id}_r{suffix}")
                if cand.lower() not in blocked_aliases:
                    chosen = cand
                    break
                suffix += 1
    else:
        chosen = generate_plus_alias(base_email, clean_id)
        if chosen.lower() in blocked_aliases:
            suffix = 1
            ts_part = int(time.time()) % 10000
            while True:
                cand = generate_plus_alias(base_email, f"{clean_id}_r{suffix}_{ts_part}")
                if cand.lower() not in blocked_aliases:
                    chosen = cand
                    break
                suffix += 1

    aliases[account_id] = {
        "account_id": account_id,
        "base_email": base_email,
        "alias": chosen,
        "strategy": strategy,
        "last_status": "pending",
        "failed_aliases": failed_list,
        "created_at": time.strftime("%Y-%m-%d %H:%M:%S")
    }
    save_aliases(aliases)
    return chosen

def rotate_alias_for_account(
    account_id,
    base_email="davidosili93@gmail.com",
    strategy="dot",
    failed_alias=None,
    exclude_aliases=None
):
    """Marks the previous alias as failed/excluded and returns a fresh alias for retry."""
    merged_exclude = list(exclude_aliases or [])
    if failed_alias and failed_alias not in merged_exclude:
        merged_exclude.append(failed_alias)
    return get_or_create_alias_for_account(
        account_id,
        base_email=base_email,
        strategy=strategy,
        exclude_aliases=merged_exclude,
        force_new=True,
    )

def mark_alias_outcome(account_id, alias=None, success=True):
    """Records whether the current alias succeeded or failed so failed aliases are not reused."""
    aliases = load_aliases()
    entry = aliases.get(account_id)
    if not isinstance(entry, dict):
        return
    entry["last_status"] = "success" if success else "failed"
    if not success:
        target = alias or entry.get("alias")
        failed_list = entry.setdefault("failed_aliases", [])
        if target and target not in failed_list:
            failed_list.append(target)
    save_aliases(aliases)
