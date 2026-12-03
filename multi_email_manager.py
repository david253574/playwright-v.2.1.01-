import os
import re
import json
import time
import random
from datetime import datetime

DEFAULT_STATE_FILE = "multi_email_state.json"
MASTER_VAULT_FILE = "master_mailboxes.json"

def load_master_vault(vault_file=MASTER_VAULT_FILE):
    """Loads saved master email credentials from JSON vault."""
    if os.path.exists(vault_file):
        try:
            with open(vault_file, "r") as f:
                return json.load(f)
        except Exception as e:
            print(f"[MasterVault] Failed to load {vault_file}: {e}")
    return {}

def save_master_vault(vault_dict, vault_file=MASTER_VAULT_FILE):
    """Saves master email credentials to JSON vault."""
    try:
        with open(vault_file, "w") as f:
            json.dump(vault_dict, f, indent=4)
        return True
    except Exception as e:
        print(f"[MasterVault] Failed to save {vault_file}: {e}")
        return False

def add_master_to_vault(email_addr, password, imap_server="imap.gmail.com", imap_port=993, custom_domains=None, vault_file=MASTER_VAULT_FILE, state_file=DEFAULT_STATE_FILE):
    """Adds or updates a master mailbox in the persistent credentials vault and syncs scheduler state."""
    vault = load_master_vault(vault_file)
    clean_email = email_addr.strip().lower()
    clean_pwd = password.strip()
    existing = vault.get(clean_email, {})
    vault[clean_email] = {
        "email": clean_email,
        "password": clean_pwd,
        "imap_server": imap_server.strip() or existing.get("imap_server", "imap.gmail.com"),
        "imap_port": int(imap_port) if str(imap_port).isdigit() else existing.get("imap_port", 993),
        "custom_domains": [d.strip().lower() for d in (custom_domains or existing.get("custom_domains", [])) if d.strip()],
        "updated_at": datetime.now().isoformat()
    }
    save_master_vault(vault, vault_file)

    try:
        if os.path.exists(state_file):
            with open(state_file, "r", encoding="utf-8") as f:
                s_data = json.load(f)
            if "masters" in s_data and clean_email in s_data["masters"]:
                if clean_pwd:
                    s_data["masters"][clean_email]["password"] = clean_pwd
                s_data["masters"][clean_email]["imap_server"] = vault[clean_email]["imap_server"]
                s_data["masters"][clean_email]["imap_port"] = vault[clean_email]["imap_port"]
                s_data["updated_at"] = datetime.now().isoformat()
                with open(state_file, "w", encoding="utf-8") as f:
                    json.dump(s_data, f, indent=4)
    except Exception:
        pass

    return True

def update_master_password(email_addr, password, vault_file=MASTER_VAULT_FILE, state_file=DEFAULT_STATE_FILE):
    """Updates the password for an existing master email in the vault and scheduler state."""
    vault = load_master_vault(vault_file)
    clean_email = email_addr.strip().lower()
    clean_pwd = password.strip()
    if clean_email in vault:
        vault[clean_email]["password"] = clean_pwd
        vault[clean_email]["updated_at"] = datetime.now().isoformat()
    else:
        vault[clean_email] = {
            "email": clean_email,
            "password": clean_pwd,
            "imap_server": "imap.gmail.com",
            "imap_port": 993,
            "custom_domains": [],
            "updated_at": datetime.now().isoformat()
        }
    save_master_vault(vault, vault_file)

    try:
        if os.path.exists(state_file):
            with open(state_file, "r", encoding="utf-8") as f:
                s_data = json.load(f)
            if "masters" in s_data and clean_email in s_data["masters"]:
                s_data["masters"][clean_email]["password"] = clean_pwd
                s_data["updated_at"] = datetime.now().isoformat()
                with open(state_file, "w", encoding="utf-8") as f:
                    json.dump(s_data, f, indent=4)
    except Exception:
        pass

    return True

def delete_master_from_vault(email_addr, vault_file=MASTER_VAULT_FILE, state_file=DEFAULT_STATE_FILE):
    """Removes a master mailbox from both the credentials vault and the active state queue."""
    vault = load_master_vault(vault_file)
    clean_email = email_addr.strip().lower()
    deleted = False
    if clean_email in vault:
        del vault[clean_email]
        save_master_vault(vault, vault_file)
        deleted = True

    try:
        if os.path.exists(state_file):
            with open(state_file, "r", encoding="utf-8") as f:
                s_data = json.load(f)
            if "masters" in s_data and clean_email in s_data["masters"]:
                del s_data["masters"][clean_email]
                s_data["updated_at"] = datetime.now().isoformat()
                with open(state_file, "w", encoding="utf-8") as f:
                    json.dump(s_data, f, indent=4)
                deleted = True
    except Exception:
        pass

    return deleted

def reset_all_master_cooldowns(state_file=DEFAULT_STATE_FILE):
    """Resets the last_used_timestamp for all master mailboxes to 0 (READY)."""
    try:
        if os.path.exists(state_file):
            with open(state_file, "r", encoding="utf-8") as f:
                s_data = json.load(f)
            if "masters" in s_data:
                for m_data in s_data["masters"].values():
                    m_data["last_used_timestamp"] = 0
                s_data["updated_at"] = datetime.now().isoformat()
                with open(state_file, "w", encoding="utf-8") as f:
                    json.dump(s_data, f, indent=4)
        return True
    except Exception as e:
        print(f"Error resetting master cooldowns: {e}")
        return False

def test_imap_credentials(email_addr, password, imap_server="imap.gmail.com", imap_port=993):
    """Validates login to an IMAP mailbox."""
    import imaplib
    try:
        mail = imaplib.IMAP4_SSL(imap_server.strip(), int(imap_port))
        mail.login(email_addr.strip(), password.strip())
        status, _ = mail.select("INBOX", readonly=True)
        mail.logout()
        return True, "IMAP connection successful! Verification codes can be received."
    except Exception as e:
        return False, f"IMAP authentication failed: {e}"

def resolve_master_for_alias(alias, master_vault, fallback_master=None):
    """
    Intelligently determines which master email owns an alias:
    1. Exact match (alias is master itself).
    2. Gmail dot-trick & plus-addressing (e.g. d.a.v.id+promo@gmail.com -> david@gmail.com).
    3. Plus-addressing for any domain (user+tag@domain.com -> user@domain.com).
    4. Custom domain mapping configured in vault.
    5. Fallback master if specified.
    6. If only 1 master exists in vault, assigns to that master.
    """
    clean_alias = alias.strip().lower()
    if "@" not in clean_alias:
        return None

    user_part, domain_part = clean_alias.split("@", 1)

    # 1. Exact match in vault
    for m in master_vault:
        if m.lower() == clean_alias:
            return m

    # 2. Gmail dot-trick and plus-addressing
    if "gmail.com" in domain_part or "googlemail.com" in domain_part:
        base_user = user_part.replace(".", "").split("+")[0]
        for m in master_vault:
            m_parts = m.split("@")
            if len(m_parts) == 2:
                m_user = m_parts[0].replace(".", "").split("+")[0].lower()
                m_domain = m_parts[1].lower()
                if "gmail.com" in m_domain or "googlemail.com" in m_domain:
                    if m_user == base_user:
                        return m
                    # Tolerant match ignoring separators (dots, underscores, hyphens)
                    if m_user.replace("_", "").replace("-", "") == base_user.replace("_", "").replace("-", ""):
                        return m

    # 3. Plus-addressing for any other domain
    if "+" in user_part:
        base_user = user_part.split("+")[0]
        derived_email = f"{base_user}@{domain_part}"
        for m in master_vault:
            if m.lower() == derived_email:
                return m

    # 4. Custom domain mapping configured in vault
    for m, data in master_vault.items():
        domains = [d.lower().strip() for d in data.get("custom_domains", [])]
        if domain_part in domains:
            return m

    # 5. Check fallback_master
    if fallback_master and fallback_master in master_vault:
        return fallback_master

    # 6. Single-master vault fallback
    if len(master_vault) == 1:
        return list(master_vault.keys())[0]

    return None


class MultiMasterScheduler:
    """
    Manages and schedules email aliases distributed across multiple master mailboxes.
    Enforces a strict cooldown (e.g., 1 hour / 3600s) per master email so no master
    mailbox receives multiple verification requests within the cooldown window.
    Shuffles among eligible master mailboxes to maximize anti-detect stealth.
    """
    def __init__(self, state_file=DEFAULT_STATE_FILE, vault_file=MASTER_VAULT_FILE, cooldown_seconds=3600):
        self.state_file = state_file
        self.vault_file = vault_file
        self.cooldown_seconds = int(cooldown_seconds)
        self.masters = {}
        self.load_state()
        self.sync_with_vault()

    def delete_master(self, email_addr):
        """Deletes a master from both the scheduler queue and the credentials vault."""
        clean_email = email_addr.strip().lower()
        if clean_email in self.masters:
            del self.masters[clean_email]
            self.save_state()
        delete_master_from_vault(clean_email, self.vault_file, self.state_file)
        return True

    def sync_with_vault(self):
        """Syncs registered master accounts from master_mailboxes.json."""
        vault = load_master_vault(self.vault_file)
        changed = False

        # 1. Prune any masters removed from vault
        stale_masters = [m for m in list(self.masters.keys()) if m not in vault]
        for sm in stale_masters:
            del self.masters[sm]
            changed = True

        # 2. Add or update masters from vault
        for m_email, v_data in vault.items():
            if m_email not in self.masters:
                self.masters[m_email] = {
                    "password": v_data.get("password", ""),
                    "imap_server": v_data.get("imap_server", "imap.gmail.com"),
                    "imap_port": v_data.get("imap_port", 993),
                    "last_used_timestamp": 0,
                    "pending_aliases": [],
                    "completed_aliases": [],
                    "failed_aliases": []
                }
                changed = True
            else:
                # Update credentials from vault if changed
                if v_data.get("password") and self.masters[m_email].get("password") != v_data["password"]:
                    self.masters[m_email]["password"] = v_data["password"]
                    changed = True
                if v_data.get("imap_server"):
                    self.masters[m_email]["imap_server"] = v_data["imap_server"]
                if v_data.get("imap_port"):
                    self.masters[m_email]["imap_port"] = v_data["imap_port"]
        if changed:
            self.save_state()

    def reset_all_cooldowns(self):
        """Immediately resets cooldown timer to 0 for all managed master mailboxes."""
        for m_data in self.masters.values():
            m_data["last_used_timestamp"] = 0
        self.save_state()
        reset_all_master_cooldowns(self.state_file)
        return True

    def parse_txt_content(self, text_content, fallback_master=None, default_imap_server="imap.gmail.com", default_imap_port=993):
        """
        Parses text content supporting:
        1. Pure raw list of email aliases (one per line, NO passwords):
           d.avidoil93@gmail.com
           dav.idoil93@gmail.com
           nova.1@gmail.com
           -> Intelligently matched to masters in the vault!

        2. Grouped headers:
           [master1@gmail.com:app_password] or [master1@gmail.com]
           alias1@gmail.com

        3. Inline:
           alias@domain.com:master@gmail.com[:password]
        """
        vault = load_master_vault(self.vault_file)
        parsed_masters = {}
        unmatched_aliases = []
        current_master = None
        current_password = None

        lines = [line.strip() for line in text_content.splitlines()]

        for raw_line in lines:
            line = raw_line.strip()
            if not line or line.startswith("#"):
                continue

            # Header format: [master@email.com:app_password] or [master@email.com]
            header_match = re.match(r'^\[\s*([a-zA-Z0-9_.+-]+@[a-zA-Z0-9-]+\.[a-zA-Z0-9-.]+)\s*(?::\s*([^\]]*))?\s*\]$', line)
            if header_match:
                m_email = header_match.group(1).strip().lower()
                cred_part = (header_match.group(2) or "").strip()
                parts = [p.strip() for p in cred_part.split(":")] if cred_part else []
                m_pass = parts[0] if len(parts) > 0 and parts[0] else vault.get(m_email, {}).get("password", "")
                m_host = parts[1] if len(parts) > 1 and parts[1] else vault.get(m_email, {}).get("imap_server", default_imap_server)
                m_port = int(parts[2]) if len(parts) > 2 and parts[2].isdigit() else vault.get(m_email, {}).get("imap_port", default_imap_port)

                current_master = m_email
                current_password = m_pass
                if current_master not in parsed_masters:
                    parsed_masters[current_master] = {
                        "password": current_password,
                        "imap_server": m_host,
                        "imap_port": m_port,
                        "aliases": []
                    }
                continue

            # If under an active bracket header:
            if current_master:
                email_match = re.match(r'^\s*([a-zA-Z0-9_.+-]+@[a-zA-Z0-9-]+\.[a-zA-Z0-9-.]+)', line)
                if email_match:
                    alias_clean = email_match.group(1).lower()
                    if alias_clean not in parsed_masters[current_master]["aliases"]:
                        parsed_masters[current_master]["aliases"].append(alias_clean)
                    continue

            # Check for candidate email at start of line (e.g. alias@gmail.com:password or alias@gmail.com)
            email_match = re.match(r'^\s*([a-zA-Z0-9_.+-]+@[a-zA-Z0-9-]+\.[a-zA-Z0-9-.]+)', line)
            if email_match:
                candidate_alias = email_match.group(1).lower()
                remainder = line[email_match.end():].strip()

                # Check if remainder explicitly defines a master email via :master@domain.com
                explicit_master = None
                if remainder.startswith(":") or remainder.startswith("|") or remainder.startswith(";"):
                    parts = [p.strip() for p in re.split(r'[:|;]', remainder[1:])]
                    if parts and re.match(r'^[a-zA-Z0-9_.+-]+@[a-zA-Z0-9-]+\.[a-zA-Z0-9-.]+$', parts[0]):
                        cand_m = parts[0].lower()
                        if cand_m in vault:
                            explicit_master = cand_m

                matched_master = explicit_master or resolve_master_for_alias(candidate_alias, vault, fallback_master)
                if matched_master:
                    v_info = vault.get(matched_master, {})
                    if matched_master not in parsed_masters:
                        parsed_masters[matched_master] = {
                            "password": v_info.get("password", ""),
                            "imap_server": v_info.get("imap_server", default_imap_server),
                            "imap_port": v_info.get("imap_port", default_imap_port),
                            "aliases": []
                        }
                    if candidate_alias not in parsed_masters[matched_master]["aliases"]:
                        parsed_masters[matched_master]["aliases"].append(candidate_alias)
                else:
                    unmatched_aliases.append(candidate_alias)
                continue

        return parsed_masters, unmatched_aliases

    def import_from_text(self, text_content, fallback_master=None, default_imap_server="imap.gmail.com", default_imap_port=993):
        """
        Parses text and integrates aliases into the scheduler.
        Automatically maps raw emails to vault masters.
        Preserves existing completion history and timestamps if already known.
        """
        self.sync_with_vault()
        parsed, unmatched = self.parse_txt_content(text_content, fallback_master, default_imap_server, default_imap_port)
        imported_count = 0

        for m_email, data in parsed.items():
            if m_email not in self.masters:
                self.masters[m_email] = {
                    "password": data["password"],
                    "imap_server": data.get("imap_server", default_imap_server),
                    "imap_port": data.get("imap_port", default_imap_port),
                    "last_used_timestamp": 0,
                    "pending_aliases": [],
                    "completed_aliases": [],
                    "failed_aliases": []
                }
            else:
                if data["password"]:
                    self.masters[m_email]["password"] = data["password"]
                if data.get("imap_server"):
                    self.masters[m_email]["imap_server"] = data["imap_server"]
                if data.get("imap_port"):
                    self.masters[m_email]["imap_port"] = data["imap_port"]

            # Merge aliases
            existing_all = set(self.masters[m_email]["pending_aliases"] +
                               self.masters[m_email]["completed_aliases"] +
                               self.masters[m_email]["failed_aliases"])
            for al in data["aliases"]:
                if al not in existing_all:
                    self.masters[m_email]["pending_aliases"].append(al)
                    imported_count += 1

        self.save_state()
        return len(parsed), imported_count, unmatched

    def get_summary(self):
        """Returns statistics of all master mailboxes."""
        self.sync_with_vault()
        total_pending = 0
        total_completed = 0
        total_failed = 0
        master_summaries = []
        now = time.time()

        for m_email, m_data in self.masters.items():
            pend = len(m_data.get("pending_aliases", []))
            comp = len(m_data.get("completed_aliases", []))
            fail = len(m_data.get("failed_aliases", []))
            last_used = m_data.get("last_used_timestamp", 0)
            elapsed = now - last_used
            cooldown_rem = max(0, int(self.cooldown_seconds - elapsed)) if last_used > 0 else 0

            total_pending += pend
            total_completed += comp
            total_failed += fail

            master_summaries.append({
                "master_email": m_email,
                "pending": pend,
                "completed": comp,
                "failed": fail,
                "has_password": bool(m_data.get("password")),
                "imap_server": m_data.get("imap_server", "imap.gmail.com"),
                "last_used": datetime.fromtimestamp(last_used).strftime("%Y-%m-%d %H:%M:%S") if last_used > 0 else "Never",
                "cooldown_remaining_sec": cooldown_rem,
                "is_ready": (cooldown_rem == 0 and pend > 0)
            })

        return {
            "total_masters": len(self.masters),
            "total_pending": total_pending,
            "total_completed": total_completed,
            "total_failed": total_failed,
            "cooldown_seconds": self.cooldown_seconds,
            "masters": master_summaries
        }

    def get_next_eligible_alias(self, shuffle=True, exclude_aliases=None):
        """
        Selects the next alias to register while strictly respecting the 1-hour cooldown per master.
        Optionally skips any aliases in exclude_aliases so retries never reuse a failed alias.
        Returns:
            (alias, master_email, master_data, None) if an eligible alias is ready.
            (None, next_master, None, wait_seconds) if all masters with pending aliases are in cooldown.
            (None, None, None, None) if all pending aliases across all masters are exhausted.
        """
        now = time.time()
        exclude_set = {a.strip().lower() for a in (exclude_aliases or []) if a and str(a).strip()}
        eligible_masters = []
        in_cooldown_waits = []

        for m_email, m_data in self.masters.items():
            pending = [
                a for a in m_data.get("pending_aliases", [])
                if a and str(a).strip().lower() not in exclude_set
            ]
            if not pending:
                continue

            last_used = m_data.get("last_used_timestamp", 0)
            elapsed = now - last_used

            if last_used == 0 or elapsed >= self.cooldown_seconds:
                eligible_masters.append((m_email, pending[0]))
            else:
                wait_left = int(self.cooldown_seconds - elapsed)
                in_cooldown_waits.append((wait_left, m_email))

        if not eligible_masters:
            if in_cooldown_waits:
                in_cooldown_waits.sort(key=lambda x: x[0])
                min_wait, next_m = in_cooldown_waits[0]
                return None, next_m, None, min_wait
            return None, None, None, None

        if shuffle and len(eligible_masters) > 1:
            random.shuffle(eligible_masters)

        chosen_master, chosen_alias = eligible_masters[0]
        m_info = self.masters[chosen_master]

        return chosen_alias, chosen_master, m_info, None

    def reserve_alias_for_creation(self, alias, master_email):
        now = time.time()
        if master_email in self.masters:
            self.masters[master_email]["last_used_timestamp"] = now
            if alias in self.masters[master_email]["pending_aliases"]:
                self.masters[master_email]["pending_aliases"].remove(alias)
            self.save_state()

    def release_alias(
        self,
        alias,
        master_email,
        prev_master_ts=0,
        mark_failed=False,
        reached_code=False,
        error_msg=None,
        requeue_front=False,
    ):
        """
        Finalizes a reserved alias when an attempt fails or is cancelled:
        - Marks the alias as failed if it was rejected by X or reached the verification code step.
        - Otherwise returns it to pending_aliases (at the back on failure so retries rotate, or front on cancel).
        - Restores master cooldown timestamp when no verification email was dispatched.
        """
        if master_email not in self.masters:
            return
        m_entry = self.masters[master_email]
        if not reached_code:
            m_entry["last_used_timestamp"] = prev_master_ts

        if mark_failed or reached_code:
            self.record_alias_outcome(alias, master_email, success=False, error_msg=error_msg)
        else:
            pend = m_entry.setdefault("pending_aliases", [])
            if alias and alias not in pend:
                if requeue_front:
                    pend.insert(0, alias)
                else:
                    pend.append(alias)
            self.save_state()

    def record_alias_outcome(self, alias, master_email, success=True, error_msg=None):
        if master_email in self.masters:
            target_list = "completed_aliases" if success else "failed_aliases"
            record = {
                "alias": alias,
                "timestamp": datetime.now().isoformat(),
                "error": error_msg
            } if error_msg else alias

            if record not in self.masters[master_email][target_list]:
                self.masters[master_email][target_list].append(record)
            self.save_state()

    def backup_state(self):
        """Creates a timestamped and .bak backup of the current state file before destructive operations."""
        if os.path.exists(self.state_file):
            try:
                import shutil
                bak_path = f"{self.state_file}.bak"
                shutil.copy2(self.state_file, bak_path)
                ts = datetime.now().strftime("%Y%m%d_%H%M%S")
                shutil.copy2(self.state_file, f"multi_email_state_backup_{ts}.json")
            except Exception as e:
                print(f"[MultiMasterScheduler] Failed to backup state: {e}")

    def restore_backup(self):
        """Restores state from multi_email_state.json.bak if present."""
        bak_path = f"{self.state_file}.bak"
        if os.path.exists(bak_path):
            try:
                import shutil
                shutil.copy2(bak_path, self.state_file)
                self.load_state()
                return True, "Successfully restored queue from backup file."
            except Exception as e:
                return False, f"Failed to restore backup: {e}"
        return False, "No backup file (.bak) found."

    def clear_pending_aliases_only(self):
        """Safely clears only pending aliases across masters, retaining completed/failed history and vault config."""
        self.backup_state()
        for m_data in self.masters.values():
            m_data["pending_aliases"] = []
        self.save_state()

    def save_state(self):
        try:
            if os.path.exists(self.state_file):
                try:
                    import shutil
                    shutil.copy2(self.state_file, f"{self.state_file}.bak")
                except Exception:
                    pass
            with open(self.state_file, "w") as f:
                json.dump({
                    "cooldown_seconds": self.cooldown_seconds,
                    "updated_at": datetime.now().isoformat(),
                    "masters": self.masters
                }, f, indent=4)
        except Exception as e:
            print(f"[MultiMasterScheduler] Failed to save state: {e}")

    def load_state(self):
        if os.path.exists(self.state_file):
            try:
                with open(self.state_file, "r") as f:
                    data = json.load(f)
                    self.cooldown_seconds = data.get("cooldown_seconds", self.cooldown_seconds)
                    self.masters = data.get("masters", {})
            except Exception as e:
                print(f"[MultiMasterScheduler] Failed to load state: {e}")
