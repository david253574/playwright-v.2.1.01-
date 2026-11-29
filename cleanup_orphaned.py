import json
import os
import shutil

def cleanup_orphaned_user_data():
    if not os.path.exists("profiles.json"):
        print("profiles.json not found.")
        return
        
    with open("profiles.json", "r") as f:
        profiles = json.load(f)
        
    active_dirs = set()
    for p in profiles:
        udd = p.get("user_data_dir")
        if udd:
            # normalize path
            active_dirs.add(os.path.abspath(udd))
            
    user_data_base = os.path.abspath("user_data")
    if not os.path.exists(user_data_base):
        print("user_data dir not found.")
        return
        
    deleted_count = 0
    for item in os.listdir(user_data_base):
        item_path = os.path.join(user_data_base, item)
        if os.path.isdir(item_path):
            if item_path not in active_dirs:
                print(f"Deleting orphaned directory: {item_path}")
                shutil.rmtree(item_path, ignore_errors=True)
                deleted_count += 1
                
    print(f"Cleanup complete. Deleted {deleted_count} orphaned directories.")

if __name__ == "__main__":
    cleanup_orphaned_user_data()
