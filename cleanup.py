import os
import time
import glob
import logging
import shutil
import json

logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')

def cleanup_browser_caches():
    """
    Purges heavy browser caches (Cache, Code Cache, GPUCache, GrShaderCache, Crashpad)
    inside user_data profiles without touching cookies, login tokens, or local storage.
    """
    cache_folder_names = {
        "Cache", "Code Cache", "GPUCache", "ShaderCache",
        "GrShaderCache", "Crashpad", "CacheStorage"
    }
    user_data_base = "user_data"
    if not os.path.exists(user_data_base):
        return
        
    freed_bytes = 0
    cleaned_folders = 0
    
    for root, dirs, files in os.walk(user_data_base, topdown=False):
        for d in dirs:
            if d in cache_folder_names:
                full_path = os.path.join(root, d)
                try:
                    for cr, _, cf in os.walk(full_path):
                        for f in cf:
                            try:
                                freed_bytes += os.path.getsize(os.path.join(cr, f))
                            except Exception:
                                pass
                    shutil.rmtree(full_path, ignore_errors=True)
                    cleaned_folders += 1
                except Exception as e:
                    logging.warning(f"Could not purge cache folder {full_path}: {e}")
                    
    if cleaned_folders > 0:
        logging.info(f"[Cleanup] Purged {cleaned_folders} browser cache folders. Freed {freed_bytes / (1024*1024):.1f} MB.")

def cleanup_debug_screenshots(max_age_hours=12):
    """Deletes old debug/captcha screenshots."""
    now = time.time()
    max_age_sec = max_age_hours * 3600
    cleaned = 0
    
    patterns = [
        "captcha_*.png", "face_challenge_*.png", "email_signup_*.png",
        "debug_*.png", "sync_debug_*.png", "sync_debug_*.html",
        "probe_*.png", "check_*.png", "scratch_*.png", "native_test_*.png",
        "captcha_alert.png"
    ]
    
    for pat in patterns:
        for fp in glob.glob(pat):
            try:
                if (now - os.path.getmtime(fp)) > max_age_sec:
                    os.remove(fp)
                    cleaned += 1
            except Exception:
                pass
            
    if cleaned > 0:
        logging.info(f"[Cleanup] Removed {cleaned} old debug screenshots older than {max_age_hours}h.")

def cleanup_orphaned_uploads(max_age_hours=24):
    """Removes files in scheduled_uploads and temp_uploads that are not in the current queue."""
    now = time.time()
    max_age_sec = max_age_hours * 3600
    
    active_media = set()
    for qfile in ["scheduled_queue.json", "promo_vault_drafts.json", "saved_drafts.json"]:
        if os.path.exists(qfile):
            try:
                raw = json.dumps(json.load(open(qfile)))
                if os.path.exists("scheduled_uploads"):
                    for f in os.listdir("scheduled_uploads"):
                        if f in raw:
                            active_media.add(f)
            except Exception:
                pass

    cleaned_uploads = 0
    if os.path.exists("scheduled_uploads"):
        for f in os.listdir("scheduled_uploads"):
            if f not in active_media:
                fp = os.path.join("scheduled_uploads", f)
                try:
                    if os.path.isfile(fp) and (now - os.path.getmtime(fp)) > max_age_sec:
                        os.remove(fp)
                        cleaned_uploads += 1
                except Exception:
                    pass
                
    cleaned_temp = 0
    if os.path.exists("temp_uploads"):
        for f in os.listdir("temp_uploads"):
            fp = os.path.join("temp_uploads", f)
            try:
                if os.path.isfile(fp) and (now - os.path.getmtime(fp)) > max_age_sec:
                    os.remove(fp)
                    cleaned_temp += 1
            except Exception:
                pass
            
    if (cleaned_uploads + cleaned_temp) > 0:
        logging.info(f"[Cleanup] Removed {cleaned_uploads} orphaned scheduled uploads and {cleaned_temp} temp uploads.")

def rotate_large_logs(max_size_mb=30):
    """Truncates log files that exceed max_size_mb, keeping the most recent 5MB."""
    max_bytes = max_size_mb * 1024 * 1024
    for log_file in glob.glob("*.log"):
        try:
            if os.path.isfile(log_file) and os.path.getsize(log_file) > max_bytes:
                with open(log_file, "rb") as f:
                    f.seek(-5 * 1024 * 1024, os.SEEK_END)
                    tail_data = f.read()
                with open(log_file, "wb") as f:
                    f.write(b"...[Log truncated by automated storage cleaner]...\n" + tail_data)
                logging.info(f"[Cleanup] Rotated large log file {log_file} (> {max_size_mb} MB).")
        except Exception:
            pass

def run_cleanup():
    logging.info("=== Starting Automated Server Storage Cleaner ===")
    cleanup_browser_caches()
    cleanup_debug_screenshots(max_age_hours=12)
    cleanup_orphaned_uploads(max_age_hours=24)
    rotate_large_logs(max_size_mb=30)
    logging.info("=== Storage Cleaner Completed ===")

if __name__ == "__main__":
    run_cleanup()
