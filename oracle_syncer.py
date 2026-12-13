"""
oracle_syncer.py
-----------------
Automated, robust synchronization of newly created accounts from the host laptop
to the remote Oracle Cloud VM (playwright_clean) via native SSH connection sharing and rsync.

Features:
- Multiplexed SSH ControlMaster with explicit identity key support.
- Fast rsync transfer of user_data/{account_id} excluding volatile browser caches (~4-5MB total).
- Safe, atomic merge into remote profiles.json (preserving existing remote accounts).
- Normalizes user_data_dir to remote path (/home/ubuntu/playwright_clean/user_data/...).
- Reliable background or synchronous worker hook so session directories are never truncated on process exit.
- Standalone CLI support: 'python3 oracle_syncer.py' or 'python3 oracle_syncer.py all' or 'python3 oracle_syncer.py "account 3"'.
"""

import os
import sys
import json
import time
import shutil
import threading
import subprocess
import re
from typing import Optional, Dict, Any, List

DEFAULT_ORACLE_HOST = os.getenv("ORACLE_HOST", "")
DEFAULT_ORACLE_USER = os.getenv("ORACLE_USER", "ubuntu")
DEFAULT_ORACLE_DIR = os.getenv("ORACLE_DIR", "/home/ubuntu/playwright_clean")
DEFAULT_SSH_KEY = os.path.expanduser("~/.ssh/oracle_key.key")

SSH_CONTROL_PATH = "/tmp/ssh_mux_%h_%p_%r"

RSYNC_EXCLUDES = [
    "--exclude=*Cache*",
    "--exclude=*cache*",
    "--exclude=*Service Worker*",
    "--exclude=Crashpad",
    "--exclude=Singleton*",
    "--exclude=*.lock",
    "--exclude=optimization_guide_*",
    "--exclude=*optimization_guide*",
    "--exclude=OnDeviceHeadSuggestModel*",
    "--exclude=component_crx_cache*",
    "--exclude=BrowserMetrics*",
    "--exclude=OptGuidePredictionModels*",
    "--exclude=OptimizationGuideModelsManifest*",
    "--exclude=WidevineCdm*",
    "--exclude=segmentation_platform*",
    "--exclude=WasmTtsEngine*",
    "--exclude=Safe Browsing*",
    "--exclude=CertificateRevocation*",
    "--exclude=ActorSafetyLists*",
    "--exclude=hyphen-data*",
    "--exclude=ZxcvbnData*",
    "--exclude=Subresource Filter*",
    "--exclude=Crowd Deny*",
    "--exclude=SafetyTips*",
    "--exclude=TrustTokenKeyCommitments*",
    "--exclude=AmountExtractionHeuristicRegexes*",
    "--exclude=CaptchaProviders*",
]

def get_ssh_key_path() -> Optional[str]:
    """Finds the SSH private key for Oracle VM."""
    candidates = [
        DEFAULT_SSH_KEY,
        os.path.expanduser("~/.ssh/oracle_key.key"),
        os.path.expanduser("~/Downloads/ssh-key-2026-11-04 (1).key"),
        "/home/david/Downloads/ssh-key-2026-11-04 (1).key",
        os.path.expanduser("~/.ssh/id_rsa"),
        os.path.expanduser("~/.ssh/id_ed25519"),
        os.path.join(os.environ.get("USERPROFILE", ""), ".ssh", "oracle_key.key"),
        os.path.join(os.environ.get("USERPROFILE", ""), ".ssh", "id_rsa"),
        os.path.join(os.environ.get("USERPROFILE", ""), ".ssh", "id_ed25519"),
        os.path.join(os.environ.get("USERPROFILE", ""), "Downloads", "ssh-key-2026-11-04 (1).key"),
    ]
    for search_dir in [
        os.path.expanduser("~/.ssh"),
        os.path.expanduser("~/Downloads"),
        os.path.join(os.environ.get("USERPROFILE", ""), ".ssh"),
        os.path.join(os.environ.get("USERPROFILE", ""), "Downloads")
    ]:
        if os.path.isdir(search_dir):
            try:
                for f in os.listdir(search_dir):
                    if (f.endswith(".key") or f.endswith(".pem")) and any(k in f.lower() for k in ["oracle", "ssh-key"]):
                        candidates.append(os.path.join(search_dir, f))
            except Exception: pass

    for c in candidates:
        if c and os.path.isfile(c):
            return c
    return None

def get_ssh_base_opts(key_path: Optional[str] = None) -> List[str]:
    """Builds standard SSH command arguments."""
    opts = [
        "-o", "BatchMode=yes",
        "-o", "GSSAPIAuthentication=no",
        "-o", "StrictHostKeyChecking=no",
        "-o", "ConnectTimeout=30"
    ]
    if os.name != 'nt':
        opts.extend([
            "-T",
            "-o", "ControlMaster=auto",
            "-o", f"ControlPath={SSH_CONTROL_PATH}",
            "-o", "ControlPersist=120s"
        ])
    key = key_path or get_ssh_key_path()
    if key and os.path.isfile(key):
        opts.extend(["-i", key])
    return opts

def get_oracle_config() -> Dict[str, Any]:
    """Loads Oracle sync settings from global_config.json if defined, else defaults."""
    cfg = {
        "enabled": True,
        "host": DEFAULT_ORACLE_HOST,
        "user": DEFAULT_ORACLE_USER,
        "remote_dir": DEFAULT_ORACLE_DIR,
        "ssh_key": get_ssh_key_path()
    }
    candidates = [
        "global_config.json",
        os.path.expanduser("~/playwright/global_config.json"),
        "/home/david/Desktop/playwright/global_config.json",
        "/home/david/Desktop/playwright_clean/global_config.json"
    ]
    for c in candidates:
        if os.path.exists(c):
            try:
                with open(c, "r", encoding="utf-8") as f:
                    data = json.load(f)
                    if "oracle_sync" in data and isinstance(data["oracle_sync"], dict):
                        cfg.update(data["oracle_sync"])
                        break
            except Exception:
                pass
    return cfg

def run_remote_python(script_str: str, host: str = DEFAULT_ORACLE_HOST, user: str = DEFAULT_ORACLE_USER, timeout: int = 90) -> subprocess.CompletedProcess:
    """Executes a Python snippet on the remote host over SSH."""
    target = f"{user}@{host}" if user else host
    ssh_opts = get_ssh_base_opts()
    if os.name == "nt":
        import base64
        b64 = base64.b64encode(script_str.encode("utf-8")).decode("ascii")
        remote_cmd = f'python3 -c "import base64; exec(base64.b64decode(\'{b64}\').decode(\'utf-8\'))"'
        ssh_cmd = ["ssh", "-T", *ssh_opts, target, remote_cmd]
        return subprocess.run(ssh_cmd, stdin=subprocess.DEVNULL, text=True, capture_output=True, timeout=timeout)
    ssh_cmd = ["ssh", *ssh_opts, target, "python3", "-"]
    return subprocess.run(ssh_cmd, input=script_str, text=True, capture_output=True, timeout=timeout)

def is_oracle_reachable(host: str = DEFAULT_ORACLE_HOST, user: str = DEFAULT_ORACLE_USER, timeout: int = 35) -> bool:
    """Checks if the Oracle VM is reachable over SSH."""
    try:
        res = run_remote_python("print('PONG')\n", host=host, user=user, timeout=timeout)
        return "PONG" in res.stdout
    except Exception:
        return False

REMOTE_PROFILES_CACHE_FILE = "remote_profiles_cache.json"

def get_remote_profiles(max_cache_age: int = 45, timeout: int = 45) -> List[Dict[str, Any]]:
    """
    Fetches the profile list from the Oracle VM.
    Uses a local file cache (max_cache_age seconds) to prevent SSH delays on rapid calls.
    """
    cache_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), REMOTE_PROFILES_CACHE_FILE)
    if os.path.exists(cache_path):
        try:
            with open(cache_path, "r", encoding="utf-8") as f:
                data = json.load(f)
            if time.time() - data.get("timestamp", 0) < max_cache_age:
                return data.get("profiles", [])
        except Exception:
            pass

    # Fetch from Oracle VM
    try:
        script = 'import json, os\np="/home/ubuntu/playwright_clean/profiles.json"\nprint(open(p).read() if os.path.exists(p) else "[]")\n'
        res = run_remote_python(script, timeout=timeout)
        if res.returncode == 0 and res.stdout.strip():
            profs = json.loads(res.stdout)
            try:
                with open(cache_path, "w", encoding="utf-8") as f:
                    json.dump({"timestamp": time.time(), "profiles": profs}, f, indent=2)
            except Exception:
                pass
            return profs
    except Exception:
        if os.path.exists(cache_path):
            try:
                with open(cache_path, "r", encoding="utf-8") as f:
                    return json.load(f).get("profiles", [])
            except Exception:
                pass

    return []

def get_next_cluster_account_id(
    profiles_path: str = "profiles.json",
    allocated_ids: Optional[Any] = None,
    check_remote: bool = True
) -> str:
    """
    Finds the next optimal account ID across the local host and Oracle VM:
    1. If a slot is SUSPENDED (on Oracle VM or locally, and not Active on either host),
       reuses and overwrites that suspended slot (starting with the lowest number).
    2. If a slot is ACTIVE on either machine, protects it and skips it.
    3. If no suspended slots exist, returns the next unused sequential ID.
    """
    slot_info = {}  # num -> {'active': False, 'suspended': False}

    # 1. Inspect local profiles
    if os.path.exists(profiles_path):
        try:
            with open(profiles_path, "r", encoding="utf-8") as f:
                local_profs = json.load(f)
            for p in local_profs:
                m = re.search(r'\d+', str(p.get("id", "")))
                if m:
                    num = int(m.group())
                    st = str(p.get("status", "Active")).strip()
                    info = slot_info.setdefault(num, {"active": False, "suspended": False})
                    if st == "Active":
                        info["active"] = True
                    elif st in ("Suspended", "Disabled", "Restricted", "Not Found / Deleted"):
                        info["suspended"] = True
        except Exception:
            pass

    # 2. Inspect remote Oracle VM profiles
    if check_remote:
        try:
            remote_profs = get_remote_profiles()
            for p in remote_profs:
                m = re.search(r'\d+', str(p.get("id", "")))
                if m:
                    num = int(m.group())
                    st = str(p.get("status", "Active")).strip()
                    info = slot_info.setdefault(num, {"active": False, "suspended": False})
                    if st == "Active":
                        info["active"] = True
                    elif st in ("Suspended", "Disabled", "Restricted", "Not Found / Deleted"):
                        info["suspended"] = True
        except Exception:
            pass

    # 3. Check allocated numbers in current batch
    allocated_nums = set()
    if allocated_ids:
        for a_id in allocated_ids:
            m = re.search(r'\d+', str(a_id))
            if m:
                allocated_nums.add(int(m.group()))

    # Candidate selection:
    # Rule A: Lowest slot that is SUSPENDED (and NOT active on either host)
    reusable_slots = [
        num for num, s in sorted(slot_info.items())
        if not s["active"] and s["suspended"] and num not in allocated_nums
    ]
    if reusable_slots:
        chosen_id = f"account {reusable_slots[0]}"
        if allocated_ids is not None:
            if isinstance(allocated_ids, set):
                allocated_ids.add(chosen_id)
            elif isinstance(allocated_ids, list):
                allocated_ids.append(chosen_id)
        return chosen_id

    # Rule B: Lowest integer starting from 1 that does not exist anywhere and not allocated
    num = 1
    while True:
        if num not in allocated_nums:
            info = slot_info.get(num)
            if info is None or (not info["active"] and not info["suspended"]):
                chosen_id = f"account {num}"
                if allocated_ids is not None:
                    if isinstance(allocated_ids, set):
                        allocated_ids.add(chosen_id)
                    elif isinstance(allocated_ids, list):
                        allocated_ids.append(chosen_id)
                return chosen_id
        num += 1

def sync_account_to_oracle(
    account_id: str,
    profile_dict: Optional[Dict[str, Any]] = None,
    log_fn=print,
    local_base_dir: Optional[str] = None
) -> bool:
    """
    Synchronizes an account from the local machine to the remote Oracle VM.
    1. Transfers user_data/{account_id} via rsync (excluding heavy caches, ~4-5MB total).
    2. Atomically merges profile_dict into remote profiles.json.
    """
    cfg = get_oracle_config()
    if not cfg.get("enabled", True):
        log_fn(f"[OracleSync] Sync disabled in config. Skipping account [{account_id}].")
        return False

    host = cfg.get("host", DEFAULT_ORACLE_HOST)
    user = cfg.get("user", DEFAULT_ORACLE_USER)
    remote_base = cfg.get("remote_dir", DEFAULT_ORACLE_DIR).rstrip("/")
    target = f"{user}@{host}" if user else host

    if not local_base_dir:
        local_base_dir = os.path.dirname(os.path.abspath(__file__))

    # Resolve profile data if not supplied
    if not profile_dict:
        profiles_file = os.path.join(local_base_dir, "profiles.json")
        if os.path.exists(profiles_file):
            try:
                with open(profiles_file, "r", encoding="utf-8") as f:
                    all_profiles = json.load(f)
                match = [p for p in all_profiles if p.get("id") == account_id]
                if match:
                    profile_dict = match[0]
            except Exception as pe:
                log_fn(f"[OracleSync] Note reading local profiles.json: {pe}")

    if not profile_dict:
        log_fn(f"[OracleSync] ERROR: Profile data for [{account_id}] not found. Cannot sync.")
        return False

    log_fn(f"[OracleSync] >>> Syncing [{account_id}] (@{profile_dict.get('username')}) to Oracle VM ({target}) <<<")

    # 1. Resolve safe remote target slot BEFORE transferring files so active remote slots are never overwritten
    new_user_l = str(profile_dict.get("username", "")).strip().lower()
    new_email_l = str(profile_dict.get("email", "")).strip().lower()
    new_tok_s = str(profile_dict.get("auth_token", "")).strip()
    resolve_script = f"""
import json, os, re
target_path = '{remote_base}/profiles.json'
req_id = {repr(account_id)}
new_user = {repr(new_user_l)}
new_email = {repr(new_email_l)}
new_tok = {repr(new_tok_s)}
dead_statuses = ('Suspended', 'Disabled', 'Restricted', 'Not Found / Deleted')

profiles = []
if os.path.exists(target_path):
    try:
        with open(target_path, 'r', encoding='utf-8') as f:
            profiles = json.load(f)
    except Exception:
        profiles = []

target_id = req_id
for p in profiles:
    if p.get('id') == req_id:
        st = str(p.get('status', 'Active')).strip()
        ex_user = str(p.get('username', '')).strip().lower()
        ex_email = str(p.get('email', '')).strip().lower()
        ex_tok = str(p.get('auth_token', '')).strip()
        same_account = (
            (new_tok and ex_tok and new_tok == ex_tok) or
            (ex_user == new_user and (not new_email or not ex_email or ex_email == new_email))
        )
        if st not in dead_statuses and not same_account:
            used_active_ids = set()
            for ep in profiles:
                if str(ep.get('status', 'Active')).strip() not in dead_statuses:
                    m = re.search(r'\\d+', str(ep.get('id', '')))
                    if m:
                        used_active_ids.add(int(m.group()))
            num = 1
            while num in used_active_ids:
                num += 1
            target_id = f"account {{num}}"
        break

remote_dir = f"{remote_base}/user_data/{{target_id}}"
os.makedirs(remote_dir, exist_ok=True)
print("TARGET_ID:" + target_id)
"""
    target_account_id = account_id
    try:
        res = run_remote_python(resolve_script, host=host, user=user, timeout=60)
        for line in res.stdout.splitlines():
            if line.startswith("TARGET_ID:"):
                target_account_id = line.split("TARGET_ID:", 1)[1].strip() or account_id
                break
        if "TARGET_ID:" not in res.stdout:
            log_fn(f"[OracleSync] Remote slot check note: stdout='{res.stdout.strip()}' stderr='{res.stderr.strip()}'")
            return False
    except Exception as e:
        log_fn(f"[OracleSync] Remote slot check failed: {e}")
        return False

    if target_account_id != account_id:
        log_fn(f"[OracleSync] Slot [{account_id}] is active on Oracle with another account -> routing to [{target_account_id}].")

    remote_user_data = f"{remote_base}/user_data/{target_account_id}"

    # 2. Rsync / Tar user_data/{account_id} excluding volatile browser caches
    local_user_data = os.path.join(local_base_dir, "user_data", account_id)
    if os.path.exists(local_user_data):
        log_fn(f"[OracleSync] Transferring session directory: {local_user_data} -> {remote_user_data}...")
        has_rsync = bool(shutil.which("rsync"))
        synced_ok = False
        if has_rsync:
            ssh_opts_list = get_ssh_base_opts()
            ssh_r_opts = " ".join(f"'{opt}'" if " " in opt else opt for opt in ssh_opts_list)
            rsync_cmd = [
                "rsync",
                "-avz",
                "--update",
                *RSYNC_EXCLUDES,
                "-e", f"ssh {ssh_r_opts}",
                f"{local_user_data}/",
                f"{target}:{remote_user_data}/"
            ]
            try:
                rs_res = subprocess.run(rsync_cmd, capture_output=True, text=True, timeout=120)
                if rs_res.returncode == 0:
                    log_fn(f"[OracleSync] Session directory synced successfully via rsync.")
                    synced_ok = True
                else:
                    log_fn(f"[OracleSync] Rsync note (code {rs_res.returncode}): {rs_res.stderr.strip()}")
            except Exception as re:
                log_fn(f"[OracleSync] Rsync execution note: {re}")

        if not synced_ok:
            # Fallback: stream compressed tarball over SSH (native on Windows & Linux, zero extra dependencies)
            log_fn(f"[OracleSync] Packaging session via compressed tar stream...")
            try:
                import io, tarfile
                buf = io.BytesIO()
                tar_skip_dir_keywords = (
                    "cache", "crashpad", "optimization_guide", "serviceworker", "service worker",
                    "component_crx", "browsermetrics", "optguide", "widevinecdm",
                    "segmentation_platform", "wasmttsengine", "safe browsing",
                    "certificaterevocation", "actorsafetylists", "hyphen-data",
                    "zxcvbndata", "subresource filter", "crowd deny", "safetytips",
                    "trusttokenkeycommitments", "amountextractionheuristicregexes",
                    "captchaproviders", "ondeviceheadsuggestmodel",
                )
                with tarfile.open(fileobj=buf, mode="w:gz") as tar:
                    for root, dirs, files in os.walk(local_user_data):
                        dirs[:] = [d for d in dirs if not any(k in d.lower() for k in tar_skip_dir_keywords)]
                        for file in files:
                            if any(k in file.lower() for k in [".lock", "singleton", "cache", "crx_cache"]):
                                continue
                            fpath = os.path.join(root, file)
                            arcname = os.path.relpath(fpath, local_user_data).replace("\\", "/")
                            try:
                                tar.add(fpath, arcname=arcname)
                            except Exception: pass
                tar_bytes = buf.getvalue()
                log_fn(f"[OracleSync] Uploading {len(tar_bytes) / 1048576:.2f} MB compressed session archive...")
                ssh_opts_list = get_ssh_base_opts()
                if os.name == "nt":
                    import tempfile
                    tmp_tar = None
                    try:
                        with tempfile.NamedTemporaryFile(delete=False, suffix=".tar.gz") as tf:
                            tf.write(tar_bytes)
                            tmp_tar = tf.name
                        remote_tmp = f"/tmp/_oracle_sync_{os.getpid()}_{int(time.time())}.tar.gz"
                        scp_cmd = ["scp", *ssh_opts_list, tmp_tar, f"{target}:{remote_tmp}"]
                        s_res = subprocess.run(scp_cmd, stdin=subprocess.DEVNULL, capture_output=True, timeout=180)
                        if s_res.returncode == 0:
                            extract_cmd = ["ssh", "-T", *ssh_opts_list, target, f"tar -xzf '{remote_tmp}' -C '{remote_user_data}' && rm -f '{remote_tmp}'"]
                            t_res = subprocess.run(extract_cmd, stdin=subprocess.DEVNULL, capture_output=True, timeout=120)
                        else:
                            t_res = s_res
                    finally:
                        if tmp_tar and os.path.exists(tmp_tar):
                            try:
                                os.remove(tmp_tar)
                            except Exception:
                                pass
                else:
                    tar_cmd = ["ssh", *ssh_opts_list, target, f"tar -xzf - -C '{remote_user_data}'"]
                    t_res = subprocess.run(tar_cmd, input=tar_bytes, capture_output=True, timeout=360)
                if t_res.returncode == 0:
                    log_fn(f"[OracleSync] Session directory synced successfully via compressed stream.")
                    synced_ok = True
                else:
                    err_msg = t_res.stderr.decode('utf-8', errors='ignore') if isinstance(t_res.stderr, bytes) else str(t_res.stderr)
                    log_fn(f"[OracleSync] Stream sync error: {err_msg}")
            except Exception as te:
                log_fn(f"[OracleSync] Stream packaging error: {te}")
                return False
    else:
        log_fn(f"[OracleSync] Note: Local session directory '{local_user_data}' not found. Skipping folder transfer.")

    # 3. Load local community cache and assignments for account_id to sync
    comm_cache_file = os.path.join(local_base_dir, "communities_cache.json")
    account_comms = None
    if os.path.exists(comm_cache_file):
        try:
            with open(comm_cache_file, "r", encoding="utf-8") as cf:
                all_comms = json.load(cf)
            if account_id in all_comms:
                account_comms = all_comms[account_id]
        except Exception:
            pass

    comm_assign_file = os.path.join(local_base_dir, "community_assignments.json")
    account_assignments = None
    if os.path.exists(comm_assign_file):
        try:
            with open(comm_assign_file, "r", encoding="utf-8") as caf:
                all_assigns = json.load(caf)
            if account_id in all_assigns:
                account_assignments = all_assigns[account_id]
        except Exception:
            pass

    # 4. Atomically merge profile entry, communities cache, assignments, and state.json into remote Oracle VM
    remote_profile_entry = dict(profile_dict)
    remote_profile_entry["id"] = target_account_id
    remote_profile_entry["user_data_dir"] = remote_user_data
    new_p_json = json.dumps(remote_profile_entry)
    new_comms_json = json.dumps(account_comms) if account_comms else "null"
    new_assigns_json = json.dumps(account_assignments) if account_assignments else "null"

    merge_script = f"""
import json, os, time

# 1. Merge profiles.json
target_path = '{remote_base}/profiles.json'
new_p = json.loads({repr(new_p_json)})

profiles = []
if os.path.exists(target_path):
    try:
        with open(target_path, 'r', encoding='utf-8') as f:
            profiles = json.load(f)
    except Exception:
        profiles = []

found = False
for i, p in enumerate(profiles):
    if p.get('id') == new_p.get('id'):
        found = True
        existing_status = str(p.get('status', 'Active')).strip()
        existing_user = str(p.get('username', '')).strip().lower()
        existing_email = str(p.get('email', '')).strip().lower()
        existing_tok = str(p.get('auth_token', '')).strip()
        new_user = str(new_p.get('username', '')).strip().lower()
        new_email = str(new_p.get('email', '')).strip().lower()
        new_tok = str(new_p.get('auth_token', '')).strip()
        same_account = (
            (new_tok and existing_tok and new_tok == existing_tok) or
            (existing_user == new_user and (not new_email or not existing_email or existing_email == new_email))
        )
        # Overwrite if slot was suspended/disabled or re-syncing the same account
        if existing_status in ('Suspended', 'Disabled', 'Restricted', 'Not Found / Deleted') or same_account:
            profiles[i] = new_p
        else:
            # Slot is ACTIVE with a different username! Safeguard: protect active account and allocate next available ID
            import re
            used_active_ids = set()
            for ep in profiles:
                if str(ep.get('status', 'Active')).strip() not in ('Suspended', 'Disabled', 'Restricted', 'Not Found / Deleted'):
                    m = re.search(r'\\d+', str(ep.get('id', '')))
                    if m:
                        used_active_ids.add(int(m.group()))
            num = 1
            while num in used_active_ids:
                num += 1
            target_id = "account " + str(num)
            old_dir = "{remote_base}/user_data/" + str(new_p["id"])
            new_dir = "{remote_base}/user_data/" + target_id
            if os.path.exists(old_dir) and old_dir != new_dir:
                try:
                    os.rename(old_dir, new_dir)
                except Exception:
                    pass
            new_p["id"] = target_id
            new_p["user_data_dir"] = new_dir
            profiles.append(new_p)
            print("COLLISION_PREVENTED:" + target_id)
        break
if not found:
    profiles.append(new_p)

tmp = target_path + '.tmp'
with open(tmp, 'w', encoding='utf-8') as f:
    json.dump(profiles, f, indent=4)
os.replace(tmp, target_path)

# 2. Merge communities_cache.json
new_comms = json.loads({repr(new_comms_json)})
if new_comms is not None:
    comm_path = '{remote_base}/communities_cache.json'
    c_cache = dict()
    if os.path.exists(comm_path):
        try:
            with open(comm_path, 'r', encoding='utf-8') as f:
                c_cache = json.load(f)
        except Exception:
            c_cache = dict()
    c_cache[new_p['id']] = new_comms
    tmp_c = comm_path + '.tmp'
    with open(tmp_c, 'w', encoding='utf-8') as f:
        json.dump(c_cache, f, indent=4)
    os.replace(tmp_c, comm_path)

# 3. Merge community_assignments.json
new_assigns = json.loads({repr(new_assigns_json)})
if new_assigns is not None:
    assign_path = '{remote_base}/community_assignments.json'
    a_cache = dict()
    if os.path.exists(assign_path):
        try:
            with open(assign_path, 'r', encoding='utf-8') as f:
                a_cache = json.load(f)
        except Exception:
            a_cache = dict()
    a_cache[new_p['id']] = new_assigns
    tmp_a = assign_path + '.tmp'
    with open(tmp_a, 'w', encoding='utf-8') as f:
        json.dump(a_cache, f, indent=4)
    os.replace(tmp_a, assign_path)

# 4. Ensure state.json in remote user_data has valid authenticated cookies
token_val = str(new_p.get('auth_token', '')).strip()
if token_val:
    user_data_path = f"{remote_base}/user_data/{{new_p['id']}}"
    os.makedirs(user_data_path, exist_ok=True)
    state_file = os.path.join(user_data_path, 'state.json')
    exp = int(time.time()) + 31536000
    cookies_list = [
        {{"name": "auth_token", "value": token_val, "domain": ".x.com", "path": "/", "secure": True, "expires": exp}},
        {{"name": "auth_token", "value": token_val, "domain": ".twitter.com", "path": "/", "secure": True, "expires": exp}}
    ]
    ct0_val = str(new_p.get('ct0', '')).strip()
    if ct0_val:
        cookies_list.extend([
            {{"name": "ct0", "value": ct0_val, "domain": ".x.com", "path": "/", "secure": True, "expires": exp}},
            {{"name": "ct0", "value": ct0_val, "domain": ".twitter.com", "path": "/", "secure": True, "expires": exp}}
        ])
    tmp_s = state_file + '.tmp'
    with open(tmp_s, 'w', encoding='utf-8') as sf:
        json.dump({{"cookies": cookies_list, "origins": []}}, sf, indent=2)
    os.replace(tmp_s, state_file)

# 5. Automatically sync newly merged active accounts into remote scheduled queue jobs
try:
    import sys
    if '{remote_base}' not in sys.path:
        sys.path.insert(0, '{remote_base}')
    os.chdir('{remote_base}')
    import queue_syncer
    queue_syncer.sync_accounts_to_queued_jobs()
except Exception:
    pass

print('SUCCESS_MERGED')
"""

    log_fn(f"[OracleSync] Merging account record, communities, and session state into remote {remote_base}...")
    try:
        res = run_remote_python(merge_script, host=host, user=user, timeout=90)
        if "SUCCESS_MERGED" in res.stdout:
            cache_path = os.path.join(local_base_dir, REMOTE_PROFILES_CACHE_FILE)
            if os.path.exists(cache_path):
                try:
                    os.remove(cache_path)
                except Exception:
                    pass
            log_fn(f"[OracleSync] SUCCESS: Account [{target_account_id}] (@{profile_dict.get('username')}) is now live and active on Oracle VM!")
            return True
        else:
            log_fn(f"[OracleSync] Merge output note: stdout='{res.stdout.strip()}' stderr='{res.stderr.strip()}'")
            return False
    except Exception as me:
        log_fn(f"[OracleSync] Remote profile merge error: {me}")
        return False

def sync_account_in_background(
    account_id: str,
    profile_dict: Optional[Dict[str, Any]] = None,
    log_fn=print,
    wait_completion: bool = True
):
    """
    Fires sync_account_to_oracle.
    If wait_completion is True (default), waits for the sync to complete cleanly so
    the process does not terminate prematurely mid-transfer.
    """
    if wait_completion:
        return sync_account_to_oracle(account_id, profile_dict=profile_dict, log_fn=log_fn)

    def worker():
        try:
            sync_account_to_oracle(account_id, profile_dict=profile_dict, log_fn=log_fn)
        except Exception as e:
            log_fn(f"[OracleSync] Background sync exception for [{account_id}]: {e}")

    t = threading.Thread(target=worker, daemon=False, name=f"OracleSync-{account_id}")
    t.start()
    return t

def sync_all_accounts_to_oracle(log_fn=print, local_base_dir: Optional[str] = None) -> int:
    """Scans all accounts in local profiles.json and syncs them to the Oracle VM."""
    if not local_base_dir:
        local_base_dir = os.path.dirname(os.path.abspath(__file__))

    profiles_file = os.path.join(local_base_dir, "profiles.json")
    if not os.path.exists(profiles_file):
        log_fn(f"[OracleSync] No local profiles.json found at {profiles_file}.")
        return 0

    with open(profiles_file, "r", encoding="utf-8") as f:
        profiles = json.load(f)

    log_fn(f"[OracleSync] Found {len(profiles)} accounts in local profiles.json.")
    success_cnt = 0
    for p in profiles:
        acc_id = p.get("id")
        if not acc_id:
            continue
        ok = sync_account_to_oracle(acc_id, profile_dict=p, log_fn=log_fn, local_base_dir=local_base_dir)
        if ok:
            success_cnt += 1

    log_fn(f"[OracleSync] Finished sync run: {success_cnt}/{len(profiles)} accounts synced successfully.")
    return success_cnt

if __name__ == "__main__":
    print("=== Oracle Cloud VM Synchronizer ===")
    target = sys.argv[1] if len(sys.argv) > 1 else None
    if target and target.lower() != "all":
        sync_account_to_oracle(target)
    else:
        sync_all_accounts_to_oracle()
