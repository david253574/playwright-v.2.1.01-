"""
threads_scheduler.py
--------------------
Scheduler, Vault Manager, and Background Dispatcher for Meta Threads.
Manages:
1. NSFW Text Vault (threads_nsfw_vault.json)
2. Photo Vault (threads_image_vault/ populated from /home/david/Desktop/amyphotos)
3. Scheduled Threads Queue (threads_scheduled_queue.json & scheduled_queue.json)
4. Automated background execution via ThreadsClient
"""

import asyncio
import json
import logging
import os
import random
import shutil
import uuid
from datetime import datetime
from typing import Dict, Any, List, Optional, Tuple

logger = logging.getLogger("threads_scheduler")

WORKSPACE_DIR = os.path.dirname(os.path.abspath(__file__))
NSFW_VAULT_FILE = os.path.join(WORKSPACE_DIR, "threads_nsfw_vault.json")
PHOTO_VAULT_DIR = os.path.join(WORKSPACE_DIR, "threads_image_vault")
QUEUE_FILE = os.path.join(WORKSPACE_DIR, "threads_scheduled_queue.json")
UNIFIED_QUEUE_FILE = os.path.join(WORKSPACE_DIR, "scheduled_queue.json")
HISTORY_FILE = os.path.join(WORKSPACE_DIR, "threads_scheduled_history.json")
SOURCE_AMYPHOTOS_DIR = "/home/david/Desktop/amyphotos"
TOKENS_FILE = os.path.join(WORKSPACE_DIR, "threads_engine/storage/tokens_default.json")


# =============================================================================
# 1. NSFW TEXT VAULT MANAGEMENT
# =============================================================================

def load_nsfw_vault() -> List[Dict[str, Any]]:
    """Loads all drafts from threads_nsfw_vault.json."""
    if not os.path.exists(NSFW_VAULT_FILE):
        return []
    try:
        with open(NSFW_VAULT_FILE, "r", encoding="utf-8") as f:
            content = f.read().strip()
            if not content:
                return []
            data = json.loads(content)
            if isinstance(data, list):
                return data
            elif isinstance(data, dict):
                return list(data.values())
            return []
    except Exception as e:
        logger.error(f"Error loading NSFW text vault: {e}")
        return []


def save_nsfw_vault(vault: List[Dict[str, Any]]) -> bool:
    """Atomically writes drafts list to threads_nsfw_vault.json."""
    tmp_path = f"{NSFW_VAULT_FILE}.tmp"
    try:
        with open(tmp_path, "w", encoding="utf-8") as f:
            json.dump(vault, f, indent=4, ensure_ascii=False)
        os.replace(tmp_path, NSFW_VAULT_FILE)
        return True
    except Exception as e:
        logger.error(f"Error saving NSFW text vault: {e}")
        if os.path.exists(tmp_path):
            try:
                os.remove(tmp_path)
            except Exception:
                pass
        return False


def get_random_nsfw_text(exclude_messages: Optional[List[str]] = None) -> str:
    """Returns a random text draft from the vault, optionally excluding recent ones."""
    vault = load_nsfw_vault()
    if not vault:
        return "wearing this out tonight... be honest, is it too distracting? 🙈"

    messages = [item.get("message", "").strip() for item in vault if isinstance(item, dict) and item.get("message", "").strip()]
    if not messages:
        return "wearing this out tonight... be honest, is it too distracting? 🙈"

    if exclude_messages:
        pool = [m for m in messages if m not in exclude_messages]
        if pool:
            return random.choice(pool)

    return random.choice(messages)


def add_nsfw_text(message: str, category: str = "spicy_tease") -> bool:
    """Adds a single draft to the NSFW text vault."""
    message = message.strip()
    if not message:
        return False
    vault = load_nsfw_vault()
    # Check for duplicate
    for item in vault:
        if isinstance(item, dict) and item.get("message", "").strip() == message:
            return False  # Already exists

    next_id = len(vault) + 1
    vault.append({
        "id": next_id,
        "message": message,
        "category": category,
        "added_at": datetime.now().isoformat()
    })
    return save_nsfw_vault(vault)


def bulk_add_nsfw_texts(messages: List[str], category: str = "spicy_tease") -> int:
    """Adds multiple messages to the vault, skipping duplicates."""
    vault = load_nsfw_vault()
    existing = set(item.get("message", "").strip() for item in vault if isinstance(item, dict))
    added = 0
    next_id = len(vault) + 1
    for msg in messages:
        clean = msg.strip()
        if clean and clean not in existing:
            vault.append({
                "id": next_id,
                "message": clean,
                "category": category,
                "added_at": datetime.now().isoformat()
            })
            existing.add(clean)
            next_id += 1
            added += 1
    if added > 0:
        save_nsfw_vault(vault)
    return added


def delete_nsfw_text_by_index(idx: int) -> bool:
    """Deletes a draft from the vault by its list index."""
    vault = load_nsfw_vault()
    if 0 <= idx < len(vault):
        vault.pop(idx)
        return save_nsfw_vault(vault)
    return False


# =============================================================================
# 2. PHOTO VAULT MANAGEMENT
# =============================================================================

def init_photo_vault() -> int:
    """Ensures photo vault directory exists and copies photos from /home/david/Desktop/amyphotos."""
    os.makedirs(PHOTO_VAULT_DIR, exist_ok=True)
    return sync_from_amyphotos()


def sync_from_amyphotos() -> int:
    """Scans /home/david/Desktop/amyphotos and imports all valid image files into the vault."""
    os.makedirs(PHOTO_VAULT_DIR, exist_ok=True)
    if not os.path.exists(SOURCE_AMYPHOTOS_DIR):
        return 0

    copied = 0
    valid_exts = ('.png', '.jpg', '.jpeg', '.webp')
    for f in os.listdir(SOURCE_AMYPHOTOS_DIR):
        if f.lower().endswith(valid_exts):
            src = os.path.join(SOURCE_AMYPHOTOS_DIR, f)
            dst = os.path.join(PHOTO_VAULT_DIR, f)
            if os.path.isfile(src) and not os.path.exists(dst):
                try:
                    shutil.copy2(src, dst)
                    copied += 1
                except Exception as e:
                    logger.warning(f"Could not copy photo {src}: {e}")
    return copied


def get_photo_vault_images() -> List[str]:
    """Returns sorted absolute paths of all images present in threads_image_vault."""
    if not os.path.exists(PHOTO_VAULT_DIR):
        return []
    valid_exts = ('.png', '.jpg', '.jpeg', '.webp')
    files = []
    for f in os.listdir(PHOTO_VAULT_DIR):
        if f.lower().endswith(valid_exts):
            p = os.path.join(PHOTO_VAULT_DIR, f)
            if os.path.isfile(p):
                files.append(os.path.abspath(p))
    return sorted(files)


def get_random_photo(exclude_photos: Optional[List[str]] = None) -> Optional[str]:
    """Returns a random absolute image path from the photo vault."""
    photos = get_photo_vault_images()
    if not photos:
        # Fallback to scanning amyphotos directly
        if os.path.exists(SOURCE_AMYPHOTOS_DIR):
            sync_from_amyphotos()
            photos = get_photo_vault_images()

    if not photos:
        return None

    if exclude_photos:
        pool = [p for p in photos if p not in exclude_photos]
        if pool:
            return random.choice(pool)

    return random.choice(photos)


def add_uploaded_photo(filename: str, data: bytes) -> str:
    """Saves an uploaded photo into the vault."""
    os.makedirs(PHOTO_VAULT_DIR, exist_ok=True)
    safe_name = os.path.basename(filename)
    dest_path = os.path.join(PHOTO_VAULT_DIR, safe_name)
    with open(dest_path, "wb") as f:
        f.write(data)
    return os.path.abspath(dest_path)


def delete_photo_from_vault(filepath: str) -> bool:
    """Deletes an image from the vault."""
    try:
        if os.path.exists(filepath):
            os.remove(filepath)
            return True
    except Exception as e:
        logger.error(f"Error removing photo {filepath}: {e}")
    return False


# =============================================================================
# 3. SCHEDULED POSTS QUEUE MANAGEMENT
# =============================================================================

def load_scheduled_queue() -> List[Dict[str, Any]]:
    """Loads upcoming scheduled jobs from threads_scheduled_queue.json."""
    if not os.path.exists(QUEUE_FILE):
        return []
    try:
        with open(QUEUE_FILE, "r", encoding="utf-8") as f:
            content = f.read().strip()
            if not content:
                return []
            data = json.loads(content)
            return data if isinstance(data, list) else []
    except Exception as e:
        logger.error(f"Error reading scheduled queue: {e}")
        return []


def save_scheduled_queue(queue: List[Dict[str, Any]]) -> bool:
    """Saves scheduled jobs to threads_scheduled_queue.json and syncs to scheduled_queue.json."""
    tmp_path = f"{QUEUE_FILE}.tmp"
    try:
        with open(tmp_path, "w", encoding="utf-8") as f:
            json.dump(queue, f, indent=4, ensure_ascii=False)
        os.replace(tmp_path, QUEUE_FILE)

        # Mirror / sync to scheduled_queue.json so background_worker can see it
        sync_threads_to_unified_queue(queue)
        return True
    except Exception as e:
        logger.error(f"Error saving scheduled queue: {e}")
        if os.path.exists(tmp_path):
            try:
                os.remove(tmp_path)
            except Exception:
                pass
        return False


def sync_threads_to_unified_queue(threads_queue: List[Dict[str, Any]]):
    """Safely synchronizes Threads scheduled jobs into unified scheduled_queue.json."""
    if not os.path.exists(UNIFIED_QUEUE_FILE):
        try:
            with open(UNIFIED_QUEUE_FILE, "w", encoding="utf-8") as f:
                json.dump([], f)
        except Exception:
            return

    try:
        with open(UNIFIED_QUEUE_FILE, "r", encoding="utf-8") as f:
            content = f.read().strip()
            unified = json.loads(content) if content else []
    except Exception:
        unified = []

    # Filter out existing threads jobs in unified queue
    unified_non_threads = [j for j in unified if j.get("platform") != "threads" and j.get("job_type") != "threads_post"]

    # Append active threads jobs
    active_threads_jobs = [j for j in threads_queue if j.get("status") == "pending"]
    new_unified = unified_non_threads + active_threads_jobs

    try:
        tmp_u = f"{UNIFIED_QUEUE_FILE}.threads_tmp"
        with open(tmp_u, "w", encoding="utf-8") as f:
            json.dump(new_unified, f, indent=4, ensure_ascii=False)
        os.replace(tmp_u, UNIFIED_QUEUE_FILE)
    except Exception as e:
        logger.warning(f"Could not sync to unified queue: {e}")


def schedule_thread_post(
    scheduled_datetime: str,
    text: Optional[str] = None,
    media_file: Optional[str] = None,
    topic: Optional[str] = None,
    account_id: str = "74921575759",
    username: str = "amy_ande001",
    auto_vault: bool = True,
) -> Dict[str, Any]:
    """
    Creates and queues a new scheduled Threads post.
    If text or media_file are not explicitly provided, they are automatically
    drawn from the NSFW text vault and Photo vault.
    """
    queue = load_scheduled_queue()

    # Draw text from NSFW vault if needed
    final_text = text.strip() if text else ""
    if not final_text and auto_vault:
        used_texts = [j.get("text", "") for j in queue if j.get("status") == "pending"]
        final_text = get_random_nsfw_text(exclude_messages=used_texts)

    # Draw photo from Photo vault if needed
    final_media = media_file
    if not final_media and auto_vault:
        used_photos = [j.get("media_file", "") for j in queue if j.get("status") == "pending"]
        final_media = get_random_photo(exclude_photos=used_photos)

    job_id = f"threads_{datetime.now().strftime('%Y%m%d_%H%M%S')}_{uuid.uuid4().hex[:6]}"

    job = {
        "id": job_id,
        "platform": "threads",
        "job_type": "threads_post",
        "scheduled_datetime": scheduled_datetime,
        "text": final_text,
        "media_file": final_media,
        "topic": topic if topic else None,
        "account_id": account_id,
        "username": username,
        "status": "pending",
        "created_at": datetime.now().isoformat(),
    }

    queue.append(job)
    save_scheduled_queue(queue)
    return job


def schedule_recurring_wave(
    start_dt: datetime,
    count: int,
    interval_hours: int = 2,
    interval_minutes: int = 0,
    topic: Optional[str] = None,
    account_id: str = "74921575759",
    username: str = "amy_ande001",
    accounts: Optional[List[Dict[str, str]]] = None,
) -> List[Dict[str, Any]]:
    """
    Schedules wave campaigns across all selected accounts.
    In each round, ALL selected accounts publish once (spaced by 1 minute pacing).
    Then, the system waits for the scheduled interval before running the next round.
    Every single post is automatically paired with a distinct text from the NSFW vault
    and a distinct photo from the Photo vault so that NO accounts share identical content.
    """
    from datetime import timedelta
    queue = load_scheduled_queue()

    vault_texts = load_nsfw_vault()
    all_texts = [t.get("message", "").strip() for t in vault_texts if t.get("message", "").strip()]

    photo_pool_all = get_photo_vault_images()

    # Prioritize items not recently posted in history
    recent_history = []
    if os.path.exists(HISTORY_FILE):
        try:
            with open(HISTORY_FILE, "r", encoding="utf-8") as hf:
                recent_history = json.load(hf)
        except Exception:
            pass

    recent_texts = set(h.get("text", "").strip() for h in recent_history[-50:])
    recent_photos = set(h.get("media_file", "") for h in recent_history[-50:])

    fresh_texts = [t for t in all_texts if t not in recent_texts]
    random.shuffle(fresh_texts)
    reused_texts = [t for t in all_texts if t in recent_texts]
    random.shuffle(reused_texts)
    text_pool = fresh_texts + reused_texts

    fresh_photos = [p for p in photo_pool_all if p not in recent_photos]
    random.shuffle(fresh_photos)
    reused_photos = [p for p in photo_pool_all if p in recent_photos]
    random.shuffle(reused_photos)
    photo_pool = fresh_photos + reused_photos

    total_step_mins = (interval_hours * 60) + interval_minutes
    if total_step_mins <= 0:
        total_step_mins = 120  # default 2h

    if not accounts:
        accounts = [{"account_id": account_id, "username": username}]

    created_jobs = []
    job_idx = 0
    for r in range(count):
        round_base_dt = start_dt + timedelta(minutes=total_step_mins * r)
        for a_idx, acc in enumerate(accounts):
            target_account_id = acc.get("account_id") or account_id
            target_username = acc.get("username") or username

            # 1-minute organic pacing delay between accounts in the same round
            job_dt = round_base_dt + timedelta(minutes=1 * a_idx)
            assigned_text = text_pool[job_idx % len(text_pool)] if text_pool else "wearing this out tonight... be honest, is it too distracting? 🙈"
            assigned_photo = photo_pool[job_idx % len(photo_pool)] if photo_pool else None

            job_id = f"threads_wave_{datetime.now().strftime('%Y%m%d_%H%M%S')}_r{r+1}_{target_username}_{uuid.uuid4().hex[:4]}"

            job = {
                "id": job_id,
                "platform": "threads",
                "job_type": "threads_post",
                "scheduled_datetime": job_dt.isoformat(),
                "text": assigned_text,
                "media_file": assigned_photo,
                "topic": topic if topic else None,
                "account_id": target_account_id,
                "username": target_username,
                "status": "pending",
                "round": r + 1,
                "created_at": datetime.now().isoformat(),
            }
            queue.append(job)
            created_jobs.append(job)
            job_idx += 1

    save_scheduled_queue(queue)
    return created_jobs


def delete_scheduled_job(job_id: str) -> bool:
    """Removes a job from the scheduled queue."""
    queue = load_scheduled_queue()
    initial_len = len(queue)
    queue = [j for j in queue if j.get("id") != job_id]
    if len(queue) != initial_len:
        save_scheduled_queue(queue)
        return True
    return False


def update_scheduled_job(job_id: str, new_datetime: Optional[str] = None, new_text: Optional[str] = None, new_media: Optional[str] = None) -> bool:
    """Updates fields of an existing scheduled post."""
    queue = load_scheduled_queue()
    modified = False
    for j in queue:
        if j.get("id") == job_id:
            if new_datetime:
                j["scheduled_datetime"] = new_datetime
            if new_text is not None:
                j["text"] = new_text
            if new_media is not None:
                j["media_file"] = new_media
            modified = True
            break
    if modified:
        save_scheduled_queue(queue)
    return modified


# =============================================================================
# 4. EXECUTION OF SCHEDULED THREAD POSTS
# =============================================================================

def load_meta_tokens(account_identifier: Optional[str] = None) -> Dict[str, Any]:
    """Reads saved Meta SSO tokens for a specific account or the active profile."""
    try:
        from threads_engine.session import get_profile_manager
        mgr = get_profile_manager()
        if account_identifier:
            prof = mgr.get_profile(account_identifier)
            if prof:
                return prof
        return mgr.get_active_profile()
    except Exception:
        pass

    if os.path.exists(TOKENS_FILE):
        try:
            with open(TOKENS_FILE, "r") as f:
                return json.load(f)
        except Exception:
            pass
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
    }


async def _async_execute_thread_job(job: Dict[str, Any]) -> Tuple[bool, str]:
    """
    Asynchronous implementation using ThreadsClient:
    - Launches browser with persistent context and tokens
    - Resolves text and media from vaults if not assigned
    - Posts through Lexical editor
    - Captures verification screenshot
    """
    from threads_engine.client import ThreadsClient
    from threads_engine.config import MetaTokens

    account_identifier = job.get("username") or job.get("account_id")
    tokens_data = load_meta_tokens(account_identifier)
    account_id = job.get("account_id") or tokens_data.get("account_id", "74921575759")
    username = job.get("username") or tokens_data.get("username", account_identifier)

    # Pre-execution safety check: Skip suspended or checkpointed profiles
    try:
        from threads_engine.session.profile_manager import get_profile_manager
        pm = get_profile_manager()
        prof_record = pm.get_profile(account_identifier) or {}
        prof_status = prof_record.get("status", "Active")
        if prof_status in ["Suspended", "Disabled", "Checkpoint"]:
            logger.warning("Safety gate: Skipping job %s for @%s (Status: %s).", job.get("id"), username, prof_status)
            return False, f"Profile @{username} is marked '{prof_status}'. Job skipped by safety gate."
    except Exception as se:
        logger.debug("Safety gate check note: %s", se)

    extra_tokens = {}
    if tokens_data.get("rur"):
        extra_tokens["rur"] = tokens_data["rur"]

    tokens_obj = MetaTokens(
        sessionid=tokens_data.get("sessionid", ""),
        csrftoken=tokens_data.get("csrftoken", ""),
        ds_user_id=tokens_data.get("ds_user_id"),
        ig_did=tokens_data.get("ig_did"),
        mid=tokens_data.get("mid"),
        ps_l=tokens_data.get("ps_l"),
        ps_n=tokens_data.get("ps_n"),
        extra=extra_tokens,
    )

    text = job.get("text", "").strip()
    if not text:
        text = get_random_nsfw_text()

    media_file = job.get("media_file")
    media_files = []
    if media_file:
        if not os.path.exists(media_file):
            candidate = os.path.join(PHOTO_VAULT_DIR, os.path.basename(media_file))
            if os.path.exists(candidate):
                media_file = candidate
        if os.path.exists(media_file):
            media_files.append(os.path.abspath(media_file))
    if not media_files:
        random_p = get_random_photo()
        if random_p and os.path.exists(random_p):
            media_files.append(os.path.abspath(random_p))

    topic = job.get("topic")
    target_community = topic or "datingthreads"

    client = ThreadsClient()
    try:
        await client.start(account_id=account_id, tokens=tokens_obj, headless=True)

        # Pre-check: Ensure account is joined to the target community
        if target_community:
            try:
                logger.info("Checking community membership for @%s in '%s'...", username, target_community)
                await client.join_community(target_community)
            except Exception as e:
                logger.warning("Community join check warning for @%s: %s", username, e)

        await client.navigate_to_threads()

        success = await client.post(
            text=text,
            topic=target_community,
            media_files=media_files if media_files else None,
        )

        screenshot_path = os.path.join(WORKSPACE_DIR, "threads_engine/storage/last_post_result.png")
        try:
            await client.page.screenshot(path=screenshot_path)
        except Exception:
            pass

        return success, f"Post executed. Success: {success}"
    finally:
        await client.close()


def execute_thread_job_sync(job: Dict[str, Any]) -> Tuple[bool, str]:
    """Synchronous entry point to execute a scheduled job."""
    loop = asyncio.new_event_loop()
    asyncio.set_event_loop(loop)
    try:
        success, msg = loop.run_until_complete(_async_execute_thread_job(job))
        record_job_completion(job, success=success, error_msg=msg if not success else None)
        return success, msg
    except Exception as e:
        logger.error(f"Execution failed for job {job.get('id')}: {e}")
        record_job_completion(job, success=False, error_msg=str(e))
        return False, str(e)
    finally:
        loop.close()


def record_job_completion(job: Dict[str, Any], success: bool = True, error_msg: Optional[str] = None):
    """Marks job completed in history and removes from active queues."""
    history = []
    if os.path.exists(HISTORY_FILE):
        try:
            with open(HISTORY_FILE, "r", encoding="utf-8") as f:
                history = json.load(f)
        except Exception:
            history = []

    completed_entry = dict(job)
    completed_entry["completed_at"] = datetime.now().isoformat()
    completed_entry["success"] = success
    if error_msg:
        completed_entry["error"] = error_msg
    history.append(completed_entry)

    try:
        with open(HISTORY_FILE, "w", encoding="utf-8") as f:
            json.dump(history[-200:], f, indent=4)  # keep last 200
    except Exception:
        pass

    # Remove from active queue
    delete_scheduled_job(job.get("id"))


def check_and_execute_due_threads(log_func=None) -> int:
    """
    Checks threads_scheduled_queue.json for any jobs whose scheduled_datetime has arrived.
    Executes due jobs sequentially. Returns number of executed jobs.
    Can be safely called from background_worker or periodic timers.
    """
    def _log(msg: str):
        if log_func:
            log_func(msg)
        else:
            logger.info(msg)

    queue = load_scheduled_queue()
    if not queue:
        return 0

    now = datetime.now()
    executed_count = 0

    for job in list(queue):
        if job.get("status") != "pending":
            continue
        try:
            job_dt = datetime.fromisoformat(job["scheduled_datetime"])
        except Exception:
            continue

        if now >= job_dt:
            _log(f"⏰ [Threads Scheduler] Executing due job {job['id']} scheduled for {job['scheduled_datetime']}")
            _log(f"   Text: {repr(job.get('text', '')[:60])}...")
            _log(f"   Photo: {job.get('media_file')}")

            try:
                success, msg = execute_thread_job_sync(job)
                if success:
                    _log(f"   ✅ [Threads Scheduler] Job {job['id']} published successfully!")
                    executed_count += 1
                else:
                    _log(f"   ⚠️ [Threads Scheduler] Job {job['id']} returned: {msg}")
            except Exception as e:
                _log(f"   ❌ [Threads Scheduler] Job {job['id']} execution error: {e}")
                delete_scheduled_job(job.get("id"))

    return executed_count
