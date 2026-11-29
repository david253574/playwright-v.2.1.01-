"""
threads_profile_vault.py
-------------------------
Manages:
1. Avatar Vault (threads_avatar_vault/ populated from '/home/david/Desktop/amy pfp')
2. Bio Promo Links (threads_bio_links.json)
3. AI-Powered Spicy Bio Generator via local Ollama (with instant fallback to threads_spicy_bios.json)
"""

import json
import logging
import os
import random
import re
import shutil
import urllib.request
from typing import List, Optional, Tuple, Dict, Any

logger = logging.getLogger("threads_profile_vault")

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
SOURCE_PFP_DIR = "/home/david/Desktop/amy pfp"
AVATAR_VAULT_DIR = os.path.join(BASE_DIR, "threads_avatar_vault")
BIO_LINKS_FILE = os.path.join(BASE_DIR, "threads_bio_links.json")
SPICY_BIOS_FILE = os.path.join(BASE_DIR, "threads_spicy_bios.json")
OLLAMA_API_URL = "http://localhost:11434/api/generate"

DEFAULT_LINKS = [
    "https://tht.bio/amyphotosbb",
    "https://spicyside.link/amyphotosbb",
    "https://shameless.bio/amyphotosbb",
    "https://morespicy.site/amyphotosbb",
    "https://morespicy.link/amyphotosbb",
    "https://mommy.bio/amyphotosbb",
    "https://fanstack.link/amyphotosbb",
    "https://babe.bio/amyphotosbb",
    "https://msgme.click/amyphotosbb",
    "https://textmehere.chat/amyphotosbb",
    "https://dms.tg/amyphotosbb",
]


# =============================================================================
# 1. AVATAR VAULT MANAGEMENT
# =============================================================================

def sync_from_amy_pfp() -> int:
    """Scans '/home/david/Desktop/amy pfp' and imports valid images into the avatar vault."""
    os.makedirs(AVATAR_VAULT_DIR, exist_ok=True)
    if not os.path.exists(SOURCE_PFP_DIR):
        return 0

    copied = 0
    valid_exts = ('.png', '.jpg', '.jpeg', '.webp')
    for f in os.listdir(SOURCE_PFP_DIR):
        if f.lower().endswith(valid_exts):
            clean_name = f.replace(" ", "_").replace("(", "").replace(")", "")
            src = os.path.join(SOURCE_PFP_DIR, f)
            dst = os.path.join(AVATAR_VAULT_DIR, clean_name)
            if os.path.isfile(src) and not os.path.exists(dst):
                try:
                    shutil.copy2(src, dst)
                    copied += 1
                except Exception as e:
                    logger.warning(f"Could not copy avatar {src}: {e}")
    return copied


def get_avatar_images() -> List[str]:
    """Returns sorted absolute paths of all images present in threads_avatar_vault."""
    if not os.path.exists(AVATAR_VAULT_DIR):
        sync_from_amy_pfp()
    valid_exts = ('.png', '.jpg', '.jpeg', '.webp')
    files = []
    if os.path.exists(AVATAR_VAULT_DIR):
        for f in os.listdir(AVATAR_VAULT_DIR):
            if f.lower().endswith(valid_exts):
                p = os.path.join(AVATAR_VAULT_DIR, f)
                if os.path.isfile(p):
                    files.append(os.path.abspath(p))
    return sorted(files)


def get_random_avatar(exclude_avatars: Optional[List[str]] = None) -> Optional[str]:
    """Picks a random avatar path from the vault."""
    avatars = get_avatar_images()
    if not avatars and os.path.exists(SOURCE_PFP_DIR):
        sync_from_amy_pfp()
        avatars = get_avatar_images()

    if not avatars:
        return None

    if exclude_avatars:
        pool = [a for a in avatars if a not in exclude_avatars]
        if pool:
            return random.choice(pool)

    return random.choice(avatars)


def save_uploaded_avatar(filename: str, data: bytes) -> str:
    """Saves an uploaded image into the avatar vault."""
    os.makedirs(AVATAR_VAULT_DIR, exist_ok=True)
    clean_name = os.path.basename(filename).replace(" ", "_").replace("(", "").replace(")", "")
    dst = os.path.join(AVATAR_VAULT_DIR, clean_name)
    with open(dst, "wb") as f:
        f.write(data)
    return os.path.abspath(dst)


def delete_avatar(filepath: str) -> bool:
    """Deletes an avatar file from the vault."""
    try:
        if os.path.exists(filepath):
            os.remove(filepath)
            return True
    except Exception as e:
        logger.error(f"Error removing avatar {filepath}: {e}")
    return False


# =============================================================================
# 2. BIO TELEGRAM / PROMO LINKS
# =============================================================================

def load_bio_links() -> List[str]:
    """Loads Telegram and promo links from threads_bio_links.json."""
    if not os.path.exists(BIO_LINKS_FILE):
        save_bio_links(DEFAULT_LINKS)
        return list(DEFAULT_LINKS)

    try:
        with open(BIO_LINKS_FILE, "r", encoding="utf-8") as f:
            data = json.load(f)
            if isinstance(data, list) and data:
                return data
    except Exception as e:
        logger.warning(f"Error reading {BIO_LINKS_FILE}: {e}")

    return list(DEFAULT_LINKS)


def save_bio_links(links: List[str]) -> bool:
    """Saves links list to disk atomically."""
    clean_links = [l.strip() for l in links if l.strip()]
    tmp_f = f"{BIO_LINKS_FILE}.tmp"
    try:
        with open(tmp_f, "w", encoding="utf-8") as f:
            json.dump(clean_links, f, indent=4)
        os.replace(tmp_f, BIO_LINKS_FILE)
        return True
    except Exception as e:
        logger.error(f"Error saving bio links: {e}")
        return False


def get_random_bio_link() -> str:
    """Returns a random Telegram/promo link from the rotation."""
    links = load_bio_links()
    return random.choice(links) if links else "https://tht.bio/amyphotosbb"


# =============================================================================
# 3. SPICY BIO GENERATOR (OLLAMA + FALLBACK VAULT)
# =============================================================================

def load_curated_spicy_bios() -> List[str]:
    """Loads pre-curated spicy bios from threads_spicy_bios.json."""
    if not os.path.exists(SPICY_BIOS_FILE):
        return [
            "sweet on the outside, pure menace in private. text me: {link}",
            "19 & way too distracting for your feed. chat with me: {link}",
            "not wearing much and craving some company tonight. message me: {link}",
            "dangerously bored and full of late-night thoughts. come say hi: {link}",
            "bratty, curious & never behaving. reach me directly: {link}",
        ]
    try:
        with open(SPICY_BIOS_FILE, "r", encoding="utf-8") as f:
            data = json.load(f)
            if isinstance(data, list) and data:
                return data
    except Exception:
        pass
    return ["sweet on the outside, pure menace in private. text me: {link}"]


def get_random_spicy_bio(link: Optional[str] = None) -> str:
    """Picks a random pre-curated spicy bio and attaches a rotated link."""
    active_link = link or get_random_bio_link()
    curated = load_curated_spicy_bios()
    template = random.choice(curated)
    if "{link}" in template:
        return template.replace("{link}", active_link)
    return f"{template.strip()} {active_link}"


def generate_spicy_bio_ollama(
    model: str = "qwen2.5:0.5b",
    link: Optional[str] = None,
    timeout_sec: float = 8.0,
) -> str:
    """
    Generates a fresh suggestive / spicy bio using local Ollama.
    Falls back gracefully to curated vault if Ollama is unreachable.
    """
    target_link = link or get_random_bio_link()

    system_prompt = (
        "You are Amy, a flirty 19-year-old girl writing your own first-person bio for your social profile.\n"
        "Rules:\n"
        "1. Write in the first person ('I', 'me', 'my'). Example: 'sweet on the outside, pure menace in private. text me:'\n"
        "2. Strictly ONE short sentence under 14 words.\n"
        "3. Make it alluring, teasing, slightly spicy and NSFW, inviting them to chat or DM.\n"
        "4. DO NOT write greetings like 'Hi Amy'. DO NOT output hashtags, brackets, quotes, emojis, or URLs. Output only the bio text."
    )

    payload = {
        "model": model,
        "prompt": system_prompt,
        "stream": False,
        "options": {
            "temperature": 0.85,
            "num_predict": 40,
        }
    }

    try:
        data = json.dumps(payload).encode("utf-8")
        req = urllib.request.Request(
            OLLAMA_API_URL,
            data=data,
            headers={"Content-Type": "application/json"}
        )
        with urllib.request.urlopen(req, timeout=timeout_sec) as resp:
            res_json = json.loads(resp.read().decode("utf-8"))
            raw_text = res_json.get("response", "").strip()

            # Clean raw output
            raw_text = raw_text.strip('"\'`').replace("\n", " ").strip()
            # Remove any hashtags
            raw_text = re.sub(r'#\w+', '', raw_text).strip()
            # Remove brackets or placeholder handles like [@myname]
            raw_text = re.sub(r'\[.*?\]', '', raw_text).strip()
            # Remove any existing URLs
            raw_text = re.sub(r'https?://[^\s]+', '', raw_text).strip()
            # Remove any emojis
            raw_text = re.sub(r'[\U00010000-\U0010ffff\u2600-\u26ff\u2700-\u27bf]', '', raw_text).strip()
            # Collapse whitespace
            raw_text = re.sub(r'\s+', ' ', raw_text).strip()

            if len(raw_text) > 10:
                return f"{raw_text} {target_link}"
    except Exception as e:
        logger.info(f"Ollama bio generation skipped or timed out ({e}). Using curated vault.")

    # Seamless fallback to curated spicy bios
    return get_random_spicy_bio(link=target_link)


def deal_full_profile() -> Dict[str, Any]:
    """1-click deal: returns a random avatar image path, a fresh spicy bio, and the rotated link."""
    avatar = get_random_avatar()
    link = get_random_bio_link()
    bio = generate_spicy_bio_ollama(link=link)
    return {
        "avatar": avatar,
        "bio": bio,
        "link": link,
    }
