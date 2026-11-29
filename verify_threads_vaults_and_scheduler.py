"""
verify_threads_vaults_and_scheduler.py
--------------------------------------
Comprehensive diagnostic verification test for:
1. NSFW Text Vault (threads_nsfw_vault.json)
2. Photo Vault (threads_image_vault/ populated from /home/david/Desktop/amyphotos)
3. Automated Vault-Driven Scheduler (threads_scheduler.py)
4. Queue Persistence & Synchronization (threads_scheduled_queue.json & scheduled_queue.json)
5. Queue Syncer Non-Interference (queue_syncer.py)
6. Background Worker Daemon Execution Readiness (background_worker.py)
7. Streamlit UI Dashboard Integrity (threads_ui.py)
"""

import os
import sys
import json
import uuid
import struct
from datetime import datetime, timedelta

# Ensure root in sys.path
WORKSPACE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, WORKSPACE)

import threads_scheduler
import queue_syncer

def check_image_header(path: str) -> bool:
    """Verifies that the file starts with valid image magic bytes (PNG, JPEG, WebP)."""
    with open(path, "rb") as f:
        head = f.read(16)
        # PNG magic bytes: \x89PNG\r\n\x1a\n
        if head.startswith(b"\x89PNG\r\n\x1a\n"):
            return True
        # JPEG magic bytes: \xff\xd8\xff
        if head.startswith(b"\xff\xd8\xff"):
            return True
        # WebP magic bytes: RIFF....WEBP
        if head.startswith(b"RIFF") and b"WEBP" in head:
            return True
    return False


def test_nsfw_text_vault():
    print("\n[TEST 1/6] Validating NSFW Text Vault...")
    vault_path = threads_scheduler.NSFW_VAULT_FILE
    assert os.path.exists(vault_path), f"FAIL: Vault file missing at {vault_path}"
    
    drafts = threads_scheduler.load_nsfw_vault()
    assert len(drafts) >= 70, f"FAIL: Expected >= 70 drafts, found {len(drafts)}"
    
    # Check schema and content quality
    for i, item in enumerate(drafts):
        assert isinstance(item, dict), f"FAIL: Item {i} is not a dict"
        assert "message" in item and item["message"].strip(), f"FAIL: Item {i} missing message"
        assert "category" in item and item["category"].strip(), f"FAIL: Item {i} missing category"
        assert len(item["message"]) >= 10, f"FAIL: Item {i} text too short: '{item['message']}'"
    
    # Test adding, retrieving, and deleting a test draft
    test_msg = f"TEST_DRAFT_{uuid.uuid4().hex[:8]} - teasing check"
    ok = threads_scheduler.add_nsfw_text(test_msg, category="test_cat")
    assert ok, "FAIL: Failed to add new draft to vault"
    
    updated_drafts = threads_scheduler.load_nsfw_vault()
    added_item = next((d for d in updated_drafts if d.get("message") == test_msg), None)
    assert added_item is not None, "FAIL: Added draft not found in vault"
    assert added_item.get("category") == "test_cat"
    
    # Delete test draft
    target_idx = updated_drafts.index(added_item)
    del_ok = threads_scheduler.delete_nsfw_text_by_index(target_idx)
    assert del_ok, "FAIL: Failed to delete test draft"
    
    cleared_drafts = threads_scheduler.load_nsfw_vault()
    assert not any(d.get("message") == test_msg for d in cleared_drafts), "FAIL: Draft still present after deletion"
    print(f"      ✓ NSFW Text Vault verified: {len(cleared_drafts)} drafts valid, schema checked, CRUD confirmed.")


def test_photo_vault():
    print("\n[TEST 2/6] Validating Photo Vault & Source Amyphotos...")
    vault_dir = threads_scheduler.PHOTO_VAULT_DIR
    source_dir = threads_scheduler.SOURCE_AMYPHOTOS_DIR
    
    assert os.path.exists(vault_dir), f"FAIL: Photo vault dir missing at {vault_dir}"
    if os.path.exists(source_dir):
        assert os.path.isdir(source_dir)
    
    images = threads_scheduler.get_photo_vault_images()
    assert len(images) == 22, f"FAIL: Expected 22 photos in vault, got {len(images)}"
    
    # Verify magic bytes and file size for every single image in vault
    for img_path in images:
        assert os.path.isfile(img_path), f"FAIL: {img_path} is not a file"
        size = os.path.getsize(img_path)
        assert size > 20000, f"FAIL: Image {img_path} size too small: {size} bytes"
        assert check_image_header(img_path), f"FAIL: Image {img_path} corrupt or invalid image format"
    
    # Verify movie files (.mkv) from source folder were NOT copied
    vault_files = os.listdir(vault_dir)
    assert not any(f.lower().endswith(".mkv") for f in vault_files), "FAIL: Found .mkv file in photo vault!"
    
    # Test random photo selection
    photo1 = threads_scheduler.get_random_photo()
    assert photo1 in images
    assert os.path.exists(photo1)
    
    # Test exclusion logic
    photo2 = threads_scheduler.get_random_photo(exclude_photos=[photo1])
    assert photo2 in images
    assert photo2 != photo1, "FAIL: Random photo selection did not exclude specified photo"
    
    # Test sync idempotency
    if os.path.exists(source_dir):
        added = threads_scheduler.sync_from_amyphotos()
        assert added == 0, f"FAIL: Idempotent sync should add 0 files, got {added}"
    print(f"      ✓ Photo Vault verified: 22 high-res images validated, headers confirmed, non-image files excluded.")


def test_single_schedule_auto_vault():
    print("\n[TEST 3/6] Validating Single Post Scheduling (Auto-Draw from Vaults)...")
    now = datetime.now()
    target_dt = (now + timedelta(hours=2)).isoformat()
    
    job = threads_scheduler.schedule_thread_post(
        scheduled_datetime=target_dt,
        auto_vault=True,
        topic="Moots",
    )
    
    assert job is not None, "FAIL: Schedule call returned None"
    assert job["platform"] == "threads"
    assert job["job_type"] == "threads_post"
    assert job["status"] == "pending"
    assert job["scheduled_datetime"] == target_dt
    assert job["topic"] == "Moots"
    
    # Assert text was drawn from NSFW vault
    vault_texts = [d["message"] for d in threads_scheduler.load_nsfw_vault()]
    assert job["text"] in vault_texts, f"FAIL: Text '{job['text']}' was not drawn from NSFW vault"
    
    # Assert photo was drawn from Photo vault and exists
    vault_photos = threads_scheduler.get_photo_vault_images()
    assert job["media_file"] in vault_photos, f"FAIL: Media '{job['media_file']}' was not drawn from Photo vault"
    assert os.path.exists(job["media_file"]), f"FAIL: Media file on disk does not exist: {job['media_file']}"
    
    # Verify presence in threads_scheduled_queue.json
    queue = threads_scheduler.load_scheduled_queue()
    matching_q = next((j for j in queue if j["id"] == job["id"]), None)
    assert matching_q is not None, "FAIL: Job not found in threads_scheduled_queue.json"
    
    # Verify synchronization to unified scheduled_queue.json
    with open(threads_scheduler.UNIFIED_QUEUE_FILE, "r") as uf:
        unified_q = json.load(uf)
    matching_u = next((j for j in unified_q if j["id"] == job["id"]), None)
    assert matching_u is not None, "FAIL: Job not synchronized to scheduled_queue.json"
    
    # Clean up single job
    threads_scheduler.delete_scheduled_job(job["id"])
    print(f"      ✓ Single post scheduling verified: Auto-drawn NSFW text and Photo validated, dual-queue sync confirmed.")


def test_recurring_waves_campaign():
    print("\n[TEST 4/6] Validating Recurring Campaign Scheduling (Waves with Unique Vault Pairing)...")
    initial_len = len(threads_scheduler.load_scheduled_queue())
    start_dt = datetime.now() + timedelta(hours=1)
    WAVE_COUNT = 6
    INTERVAL_HOURS = 3
    
    waves = threads_scheduler.schedule_recurring_wave(
        start_dt=start_dt,
        count=WAVE_COUNT,
        interval_hours=INTERVAL_HOURS,
        topic="Sultry",
    )
    
    assert len(waves) == WAVE_COUNT, f"FAIL: Expected {WAVE_COUNT} waves, got {len(waves)}"
    
    vault_texts = [d["message"] for d in threads_scheduler.load_nsfw_vault()]
    vault_photos = threads_scheduler.get_photo_vault_images()
    
    assigned_texts = []
    assigned_photos = []
    
    for i, w in enumerate(waves):
        # Verify interval calculation
        expected_dt = start_dt + timedelta(hours=INTERVAL_HOURS * i)
        actual_dt = datetime.fromisoformat(w["scheduled_datetime"])
        assert actual_dt == expected_dt, f"FAIL: Wave {i} dt mismatch: expected {expected_dt}, got {actual_dt}"
        
        # Verify text source
        assert w["text"] in vault_texts, f"FAIL: Wave {i} text not from NSFW vault"
        assigned_texts.append(w["text"])
        
        # Verify photo source
        assert w["media_file"] in vault_photos, f"FAIL: Wave {i} photo not from Photo vault"
        assert os.path.exists(w["media_file"]), f"FAIL: Wave {i} photo does not exist"
        assigned_photos.append(w["media_file"])
    
    # Verify zero repetitions across the 6 waves
    assert len(set(assigned_texts)) == WAVE_COUNT, "FAIL: Text repeated within waves"
    assert len(set(assigned_photos)) == WAVE_COUNT, "FAIL: Photo repeated within waves"
    
    # Clean up all created waves
    for w in waves:
        threads_scheduler.delete_scheduled_job(w["id"])
    
    post_clean_q = threads_scheduler.load_scheduled_queue()
    assert len(post_clean_q) == initial_len, f"FAIL: Queue count mismatch after wave deletion: expected {initial_len}, got {len(post_clean_q)}"
    print(f"      ✓ Recurring campaign verified: 6 waves staggered strictly by 3h, 100% unique text & photo pairings.")


def test_queue_syncer_isolation():
    print("\n[TEST 5/6] Validating Queue Syncer Non-Interference with Threads Jobs...")
    # Inject a threads job into scheduled_queue.json
    dummy_job = {
        "id": "threads_isolation_test_001",
        "platform": "threads",
        "job_type": "threads_post",
        "scheduled_datetime": (datetime.now() + timedelta(days=1)).isoformat(),
        "text": "test text",
        "media_file": "/tmp/dummy.png"
    }
    
    with open(threads_scheduler.UNIFIED_QUEUE_FILE, "r") as uf:
        orig = json.load(uf)
    
    with open(threads_scheduler.UNIFIED_QUEUE_FILE, "w") as uf:
        json.dump(orig + [dummy_job], uf)
    
    # Run queue syncer
    queue_syncer.sync_accounts_to_queued_jobs()
    
    # Verify dummy_job is still in scheduled_queue.json untouched
    with open(threads_scheduler.UNIFIED_QUEUE_FILE, "r") as uf:
        after_sync = json.load(uf)
        
    found = next((j for j in after_sync if j["id"] == dummy_job["id"]), None)
    assert found is not None, "FAIL: queue_syncer stripped or altered the Threads job!"
    assert found["platform"] == "threads"
    assert "active_drafts" not in found, "FAIL: queue_syncer polluted Threads job with Twitter fields"
    
    # Clean up
    cleaned = [j for j in after_sync if j["id"] != dummy_job["id"]]
    with open(threads_scheduler.UNIFIED_QUEUE_FILE, "w") as uf:
        json.dump(cleaned, uf)
    print("      ✓ Queue syncer isolation verified: Threads jobs completely protected from Twitter sync logic.")


def test_due_execution_contract_and_ui():
    print("\n[TEST 6/6] Validating UI Routes & Background Worker Hook...")
    import threads_ui
    assert hasattr(threads_ui, "render_threads_dashboard")
    assert hasattr(threads_ui, "load_meta_tokens")
    assert hasattr(threads_ui, "get_token_object")
    assert hasattr(threads_ui, "format_countdown")
    
    # Test countdown formatter
    future_time = (datetime.now() + timedelta(minutes=45)).isoformat()
    past_time = (datetime.now() - timedelta(minutes=5)).isoformat()
    assert "45m" in threads_ui.format_countdown(future_time)
    assert "Due Now" in threads_ui.format_countdown(past_time)
    
    # Verify background_worker hook runs without error
    try:
        ran = threads_scheduler.check_and_execute_due_threads()
        assert isinstance(ran, int)
    except Exception as e:
        assert False, f"FAIL: check_and_execute_due_threads crashed: {e}"
        
    print("      ✓ UI routes, formatting functions, and background worker hooks verified.")


def test_threads_profile_vault():
    print("\n[TEST 7/7] Validating Avatar Vault, Bio Links & Spicy Bio Generator...")
    import threads_profile_vault

    # 1. Avatar Vault
    avatars = threads_profile_vault.get_avatar_images()
    assert len(avatars) >= 11, f"FAIL: Expected >= 11 avatars in vault, got {len(avatars)}"
    for a in avatars:
        assert os.path.isfile(a), f"FAIL: Avatar {a} not a file"
        assert check_image_header(a), f"FAIL: Avatar {a} invalid image format"

    random_avatar = threads_profile_vault.get_random_avatar()
    assert random_avatar in avatars

    # 2. Bio Links
    links = threads_profile_vault.load_bio_links()
    assert len(links) >= 5, f"FAIL: Expected >= 5 bio links, got {len(links)}"
    rand_link = threads_profile_vault.get_random_bio_link()
    assert rand_link in links

    # 3. Curated & Generated Spicy Bios
    curated = threads_profile_vault.load_curated_spicy_bios()
    assert len(curated) >= 10, f"FAIL: Expected >= 10 curated spicy bios, got {len(curated)}"
    rand_bio = threads_profile_vault.get_random_spicy_bio()
    assert len(rand_bio) > 10

    # 4. Deal Full Profile
    deal = threads_profile_vault.deal_full_profile()
    assert deal["avatar"] in avatars
    assert deal["link"] in links
    assert len(deal["bio"]) > 10
    print(f"      ✓ Threads Profile Vault verified: {len(avatars)} avatars, {len(links)} links, {len(curated)} spicy bios.")


if __name__ == "__main__":
    print("================================================================")
    print("  RUNNING COMPREHENSIVE META THREADS VAULT & SCHEDULER AUDIT   ")
    print("================================================================")
    test_nsfw_text_vault()
    test_photo_vault()
    test_single_schedule_auto_vault()
    test_recurring_waves_campaign()
    test_queue_syncer_isolation()
    test_due_execution_contract_and_ui()
    test_threads_profile_vault()
    print("\n================================================================")
    print("  >>> ALL 7 META THREADS VERIFICATION SUITES PASSED 100%! <<<  ")
    print("================================================================")
