"""
threads_engine.session.profile_manager
--------------------------------------
Multi-account profile manager for Meta Threads.
Supports creating, switching, updating, and isolating multiple Threads profiles.
Maintains persistent profiles in threads_engine/storage/threads_profiles.json,
keeps browser user-data directories isolated per account, and synchronizes
the active profile with tokens_default.json for backwards compatibility.
"""

import json
import logging
import os
from datetime import datetime
from typing import Dict, Any, List, Optional

logger = logging.getLogger("threads_profile_manager")

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
STORAGE_DIR = os.path.join(BASE_DIR, "storage")
PROFILES_FILE = os.path.join(STORAGE_DIR, "threads_profiles.json")
TOKENS_DEFAULT_FILE = os.path.join(STORAGE_DIR, "tokens_default.json")
PROFILES_DATA_DIR = os.path.join(STORAGE_DIR, "profiles")


class ThreadsProfileManager:
    """Manages multi-account profiles and token storage for Threads."""

    def __init__(self, profiles_file: Optional[str] = None):
        self.profiles_file = profiles_file or PROFILES_FILE
        self._ensure_storage_structure()

    def _ensure_storage_structure(self):
        """Ensures storage directory and initial profile registry exist."""
        os.makedirs(STORAGE_DIR, exist_ok=True)
        os.makedirs(PROFILES_DATA_DIR, exist_ok=True)

        if not os.path.exists(self.profiles_file):
            # Seed from tokens_default.json if available
            initial_profile = self._read_tokens_default()
            username = initial_profile.get("username", "amy_ande001")
            registry = {
                "active_profile": username,
                "profiles": {
                    username: initial_profile
                }
            }
            self._save_registry(registry)

    def _read_tokens_default(self) -> Dict[str, Any]:
        """Reads tokens_default.json or returns default fallback schema."""
        if os.path.exists(TOKENS_DEFAULT_FILE):
            try:
                with open(TOKENS_DEFAULT_FILE, "r", encoding="utf-8") as f:
                    data = json.load(f)
                    if isinstance(data, dict):
                        data.setdefault("username", "amy_ande001")
                        data.setdefault("account_id", data.get("ds_user_id", "74921575759"))
                        return data
            except Exception as e:
                logger.warning("Error reading tokens_default.json: %s", e)

        return {
            "sessionid": "",
            "csrftoken": "",
            "ds_user_id": "",
            "ig_did": "",
            "mid": "",
            "ps_l": "1",
            "ps_n": "1",
            "username": "amy_ande001",
            "account_id": "74921575759",
            "updated_at": datetime.now().isoformat(),
        }

    def _read_registry(self) -> Dict[str, Any]:
        """Reads registry file with error handling."""
        if os.path.exists(self.profiles_file):
            try:
                with open(self.profiles_file, "r", encoding="utf-8") as f:
                    content = f.read().strip()
                    if content:
                        return json.loads(content)
            except Exception as e:
                logger.error("Error reading %s: %s", self.profiles_file, e)

        # Fallback to seed
        initial_profile = self._read_tokens_default()
        username = initial_profile.get("username", "amy_ande001")
        return {
            "active_profile": username,
            "profiles": {username: initial_profile}
        }

    def _save_registry(self, registry: Dict[str, Any]):
        """Persists registry to disk atomically."""
        tmp_file = f"{self.profiles_file}.tmp"
        with open(tmp_file, "w", encoding="utf-8") as f:
            json.dump(registry, f, indent=4)
        os.replace(tmp_file, self.profiles_file)

    def list_profiles(self) -> Dict[str, Dict[str, Any]]:
        """Returns dictionary of all registered profiles keyed by username."""
        reg = self._read_registry()
        return reg.get("profiles", {})

    def get_active_profile_username(self) -> str:
        """Returns username of the currently active profile."""
        reg = self._read_registry()
        active = reg.get("active_profile")
        profiles = reg.get("profiles", {})
        if active and active in profiles:
            return active
        if profiles:
            return next(iter(profiles.keys()))
        return "amy_ande001"

    def get_active_profile(self) -> Dict[str, Any]:
        """Returns the full dictionary of the currently active profile."""
        reg = self._read_registry()
        active = self.get_active_profile_username()
        profiles = reg.get("profiles", {})
        if active in profiles:
            return profiles[active]
        return self._read_tokens_default()

    def get_profile(self, identifier: str) -> Optional[Dict[str, Any]]:
        """Looks up a profile by username or account_id."""
        reg = self._read_registry()
        profiles = reg.get("profiles", {})

        # Direct username match
        if identifier in profiles:
            return profiles[identifier]

        # Account ID / ds_user_id match
        for prof in profiles.values():
            if prof.get("account_id") == identifier or prof.get("ds_user_id") == identifier:
                return prof

        return None

    def save_profile(self, data: Dict[str, Any], make_active: bool = False) -> bool:
        """
        Saves or updates a profile.
        Ensures isolated browser storage directory is prepared.
        """
        username = data.get("username", "").strip()
        if not username:
            raise ValueError("Profile must have a non-empty username.")

        # Strip leading @ if user pasted it
        if username.startswith("@"):
            username = username[1:]

        account_id = str(data.get("account_id") or data.get("ds_user_id") or username).strip()
        data["username"] = username
        data["account_id"] = account_id
        data["updated_at"] = datetime.now().isoformat()

        # Ensure user data dir exists
        user_dir = os.path.join(PROFILES_DATA_DIR, account_id)
        os.makedirs(user_dir, exist_ok=True)

        reg = self._read_registry()
        profiles = reg.get("profiles", {})
        profiles[username] = data
        reg["profiles"] = profiles

        if make_active or reg.get("active_profile") not in profiles:
            reg["active_profile"] = username
            self._sync_tokens_default(data)

        self._save_registry(reg)
        logger.info("Profile '@%s' saved successfully (account_id=%s)", username, account_id)
        return True

    def set_active_profile(self, username: str) -> bool:
        """Switches the active profile and syncs tokens_default.json."""
        reg = self._read_registry()
        profiles = reg.get("profiles", {})
        if username not in profiles:
            return False

        reg["active_profile"] = username
        self._save_registry(reg)
        self._sync_tokens_default(profiles[username])
        logger.info("Active profile switched to '@%s'", username)
        return True

    def delete_profile(self, username: str) -> bool:
        """Deletes a profile. Safeguards against deleting the last remaining profile."""
        reg = self._read_registry()
        profiles = reg.get("profiles", {})
        if username not in profiles:
            return False

        if len(profiles) <= 1:
            raise ValueError("Cannot delete the only existing profile.")

        del profiles[username]
        if reg.get("active_profile") == username:
            # Switch active to another profile
            remaining = next(iter(profiles.keys()))
            reg["active_profile"] = remaining
            self._sync_tokens_default(profiles[remaining])

        reg["profiles"] = profiles
        self._save_registry(reg)
        logger.info("Profile '@%s' deleted.", username)
        return True

    def _sync_tokens_default(self, profile_data: Dict[str, Any]):
        """Synchronizes tokens_default.json with active profile for legacy scripts."""
        try:
            with open(TOKENS_DEFAULT_FILE, "w", encoding="utf-8") as f:
                json.dump(profile_data, f, indent=4)
        except Exception as e:
            logger.warning("Failed to sync tokens_default.json: %s", e)

    def get_token_object(self, identifier: Optional[str] = None):
        """Constructs a MetaTokens dataclass object for the given account or active profile."""
        from threads_engine.config import MetaTokens

        profile = None
        if identifier:
            profile = self.get_profile(identifier)
        if not profile:
            profile = self.get_active_profile()

        return MetaTokens(
            sessionid=profile.get("sessionid", ""),
            csrftoken=profile.get("csrftoken", ""),
            ds_user_id=profile.get("ds_user_id") or profile.get("account_id"),
            ig_did=profile.get("ig_did"),
            mid=profile.get("mid"),
            ps_l=profile.get("ps_l", "1"),
            ps_n=profile.get("ps_n", "1"),
        )

    def update_profile_status(
        self,
        username: str,
        status: str,
        detail: Optional[str] = None,
        screenshot: Optional[str] = None,
    ) -> bool:
        """
        Updates the health status, details, and last checked timestamp for a profile.
        Status values: 'Active', 'Suspended', 'Checkpoint', 'Action Blocked', 'Session Expired', 'Unknown'
        """
        clean_user = username.lstrip("@").strip()
        reg = self._read_registry()
        profiles = reg.get("profiles", {})
        if clean_user not in profiles:
            found_key = None
            for k, p in profiles.items():
                if p.get("account_id") == clean_user or p.get("ds_user_id") == clean_user:
                    found_key = k
                    break
            if not found_key:
                return False
            clean_user = found_key

        prof = profiles[clean_user]
        prof["status"] = status
        if detail:
            prof["status_detail"] = detail
        if screenshot:
            prof["status_screenshot"] = screenshot
        prof["last_health_check"] = datetime.now().isoformat()
        prof["is_suspended"] = (status == "Suspended")
        prof["is_flagged"] = (status in ["Suspended", "Checkpoint", "Action Blocked"])

        profiles[clean_user] = prof
        reg["profiles"] = profiles
        self._save_registry(reg)

        if reg.get("active_profile") == clean_user:
            self._sync_tokens_default(prof)

        logger.info("Updated status for @%s to '%s'", clean_user, status)
        return True

    def list_profiles_health_summary(self) -> Dict[str, Any]:
        """Returns fleet-wide health metrics for all Threads profiles."""
        profiles = self.list_profiles()
        summary = {
            "total": len(profiles),
            "active": 0,
            "suspended": 0,
            "checkpoint": 0,
            "action_blocked": 0,
            "session_expired": 0,
            "unknown": 0,
            "items": [],
        }
        for u, p in profiles.items():
            st = p.get("status", "Active")
            if st == "Active":
                summary["active"] += 1
            elif st == "Suspended":
                summary["suspended"] += 1
            elif st == "Checkpoint":
                summary["checkpoint"] += 1
            elif st == "Action Blocked":
                summary["action_blocked"] += 1
            elif st == "Session Expired":
                summary["session_expired"] += 1
            else:
                summary["unknown"] += 1

            summary["items"].append({
                "username": u,
                "account_id": p.get("account_id") or p.get("ds_user_id"),
                "status": st,
                "status_detail": p.get("status_detail", "No issues recorded"),
                "last_health_check": p.get("last_health_check"),
                "status_screenshot": p.get("status_screenshot"),
                "is_suspended": p.get("is_suspended", False),
                "is_flagged": p.get("is_flagged", False),
            })
        return summary


# Global singleton manager instance
_profile_manager = ThreadsProfileManager()


def get_profile_manager() -> ThreadsProfileManager:
    return _profile_manager
