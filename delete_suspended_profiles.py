import json
import os
import shutil
import time

SUSPENDED_IDS = {
    "account 27",
    "account 28",
    "account 29",
    "account 30",
    "account 31",
    "account 32",
    "account 33",
    "account 34",
    "account 37",
    "account 39",
    "account 41",
}

HISTORICAL_DEAD_FOLDERS = [
    "user_data/account 1",
    "user_data/account 2",
    "user_data/account 21",
    "user_data/account 22",
]

# 1. Backup profiles.json
with open("profiles.json", "r") as f:
    profiles = json.load(f)

with open("profiles.json.bak", "w") as f:
    json.dump(profiles, f, indent=4)
print(f"Backed up {len(profiles)} profiles to profiles.json.bak")

# 2. Archive suspended profiles
suspended_profiles = [p for p in profiles if p["id"] in SUSPENDED_IDS]
active_profiles = [p for p in profiles if p["id"] not in SUSPENDED_IDS]

with open("suspended_profiles_archive.json", "w") as f:
    json.dump(suspended_profiles, f, indent=4)
print(f"Archived {len(suspended_profiles)} suspended profiles to suspended_profiles_archive.json")

# 3. Write active profiles to profiles.json
with open("profiles.json", "w") as f:
    json.dump(active_profiles, f, indent=4)
print(f"Updated profiles.json with {len(active_profiles)} active profiles.")

# 4. Update leads_settings.json if needed
if os.path.exists("leads_settings.json"):
    with open("leads_settings.json", "r") as f:
        leads_config = json.load(f)
    if leads_config.get("discovery_account_id") in SUSPENDED_IDS:
        old_acc = leads_config["discovery_account_id"]
        leads_config["discovery_account_id"] = "account 20"
        with open("leads_settings.json", "w") as f:
            json.dump(leads_config, f, indent=4)
        print(f"Updated leads_settings.json discovery_account_id: {old_acc} -> account 20")

# 5. Clean up user_data directories
freed_bytes = 0
deleted_dirs = []

def get_dir_size(path):
    total = 0
    for dirpath, dirnames, filenames in os.walk(path):
        for f in filenames:
            fp = os.path.join(dirpath, f)
            try:
                total += os.path.getsize(fp)
            except OSError:
                pass
    return total

# Delete user_data for suspended accounts
for p in suspended_profiles:
    udd = p.get("user_data_dir")
    if udd and os.path.exists(udd):
        size = get_dir_size(udd)
        freed_bytes += size
        shutil.rmtree(udd, ignore_errors=True)
        deleted_dirs.append((p["id"], udd, size / (1024 * 1024)))

# Delete historical dead folders
for hf in HISTORICAL_DEAD_FOLDERS:
    if os.path.exists(hf):
        size = get_dir_size(hf)
        freed_bytes += size
        shutil.rmtree(hf, ignore_errors=True)
        deleted_dirs.append(("historical", hf, size / (1024 * 1024)))

print(f"\nDeleted user_data for {len(deleted_dirs)} directories.")
print(f"Total storage freed: {freed_bytes / (1024 * 1024 * 1024):.2f} GB")

print("\n--- Remaining Active Profiles in profiles.json ---")
for p in active_profiles:
    print(f"  {p['id']}: @{p.get('username')} ({p.get('status')})")
