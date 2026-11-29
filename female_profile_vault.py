import os
import json
import random

NAMES_VAULT_FILE = "female_names_vault.json"
BIOS_VAULT_FILE = "female_bios_vault.json"
DEFAULT_WEBSITE = "https://t.me/amyjoyride"
AMY_PHOTOS_DIR = "/home/david/Desktop/amyphotos"

AMY_PROMO_LINKS = [
    "https://telegram.me/amyjoyride",
    "https://t.me/amyjoyride",
    "t.me/amyjoyride"
]

def parse_urls(text):
    """
    Parses and extracts individual URLs from text or a list, seamlessly handling
    concatenated/smashed URLs (e.g. 'https://url1https://url2'), newlines, commas, or spaces.
    """
    if not text:
        return []
    import re
    if isinstance(text, (list, tuple)):
        urls = []
        for item in text:
            urls.extend(parse_urls(item))
        return urls
    
    parts = re.split(r"(?=https?://)|[\s,]+", str(text).strip())
    clean = []
    for p in parts:
        p = p.strip()
        if p.startswith("http://") or p.startswith("https://"):
            clean.append(p)
    return clean

def get_amy_promo_links():
    """Returns a list of Amy promo links from disk if configured, or default list."""
    base_dir = os.path.dirname(os.path.abspath(__file__))
    bio_links_file = os.path.join(base_dir, "threads_bio_links.json")
    if os.path.exists(bio_links_file):
        try:
            with open(bio_links_file, "r", encoding="utf-8") as f:
                data = json.load(f)
                if isinstance(data, list) and data:
                    parsed = [u.strip() for u in data if u.strip().startswith("http")]
                    if parsed:
                        return parsed
        except Exception:
            pass
    return list(AMY_PROMO_LINKS)

def get_random_amy_website(account_idx=None, custom_urls=None):
    """
    Picks a promo website for an Amy profile.
    If custom_urls is provided, uses that pool. Otherwise uses get_amy_promo_links().
    If account_idx is provided (1-based int > 0), cycles through deterministically.
    Otherwise picks randomly (reshuffled).
    """
    if custom_urls:
        if isinstance(custom_urls, (str, list, tuple)):
            pool = parse_urls(custom_urls)
        else:
            pool = []
    else:
        pool = []

    if not pool:
        pool = get_amy_promo_links()
    if not pool:
        pool = [DEFAULT_WEBSITE]

    if account_idx is not None and isinstance(account_idx, int) and account_idx > 0:
        return pool[(account_idx - 1) % len(pool)]
    return random.choice(pool)


AMY_LAST_NAMES = [
    "Rose", "Brooks", "Taylor", "Miller", "Davis", "Wilson",
    "Anderson", "Thomas", "Moore", "Jackson", "Martin", "Lee",
    "Harris", "Clark", "Lewis", "Walker", "Hall", "Allen", "Young", "Scott"
]

def get_amy_name():
    """Generates a realistic display name with 'Amy' as the first name."""
    return f"Amy {random.choice(AMY_LAST_NAMES)}"

def is_amy_profile(profile_obj):
    """
    Checks whether a profile represents an 'Amy' account.
    Returns True if display_name, username, or name matches 'Amy' (case-insensitive).
    """
    if not profile_obj or not isinstance(profile_obj, dict):
        return False
    import re
    dname = str(profile_obj.get("display_name", "")).strip()
    uname = str(profile_obj.get("username", "")).strip()
    name = str(profile_obj.get("name", "")).strip()

    if bool(re.search(r'\bamy\b', dname, re.I)) or dname.lower().startswith("amy"):
        return True
    if uname.lower().startswith("amy") or bool(re.search(r'\bamy\b', uname, re.I)):
        return True
    if bool(re.search(r'\bamy\b', name, re.I)) or name.lower().startswith("amy"):
        return True
    return False

def get_amy_photos():
    """Scans and returns all valid image files from the amyphotos directory."""
    if os.path.exists(AMY_PHOTOS_DIR):
        return sorted([
            os.path.join(AMY_PHOTOS_DIR, f)
            for f in os.listdir(AMY_PHOTOS_DIR)
            if f.lower().endswith(('.png', '.jpg', '.jpeg', '.webp')) and os.path.isfile(os.path.join(AMY_PHOTOS_DIR, f))
        ])
    return []

def get_random_amy_photo(account_idx=None):
    """Picks a photo from amyphotos, optionally cycling by account index."""
    photos = get_amy_photos()
    if not photos:
        return None
    if account_idx is not None and isinstance(account_idx, int) and account_idx > 0:
        return photos[(account_idx - 1) % len(photos)]
    return random.choice(photos)

DEFAULT_FEMALE_NAMES = [
    "Chloe", "Mia", "Sophia", "Hailey", "Emma",
    "Bella", "Lily", "Zoe", "Maya", "Elena",
    "Ava", "Scarlett", "Harper", "Aria", "Layla",
    "Ella", "Luna", "Stella", "Nora", "Hazel",
    "Aurora", "Penelope", "Ivy", "Willow", "Claire",
    "Ruby", "Alice", "Daisy", "Fiona", "Serena",
    "Hannah", "Amber", "Jade", "Brooke", "Sienna"
]

DEFAULT_FEMALE_BIOS = [
    "18 ☆ college is ruining me",
    "₍ᐢ. .ᐢ₎♡ soft purrs & sweet thoughts 18 ♡ i reply here ↓",
    "18 ⋆˙⟡ innocent face, mischievous mind ౨ৎ",
    "just an 18yo college girl trying her best ♡ i reply faster here ↓",
    "18 ☆ sleepy college freshman ⋆˙⟡ whispers & sweet secrets ↓",
    "₍ᐢ. .ᐢ₎ shy 18yo student ♡ always texting back here ↓",
    "18 ⋆ student by day, sweet mess by night ☆ link below ↓",
    "college is tough but i'm sweeter 18 ♡ click below ↓",
    "₍ᐢ. .ᐢ₎♡ 18 | cute, clumsy & a little needy ☆ say hi ↓",
    "18 ⋆˙⟡ study breaks & cute thoughts ♡ all my secrets below ↓",
    "dorm room diaries 18 ☆ check out the link ↓",
    "₍ᐢ. .ᐢ₎ soft babygirl vibes 18 ♡ exclusively chatting here ↓",
    "18 ⋆ tired student, sweet sweetheart ♡ let's talk below ↓",
    "18 ☆ too shy for college, just right for you ♡ link ↓",
    "sweet & petite 18 ౨ৎ i'm waiting for you here ↓",
    "18 ⋆˙⟡ college girl by day, cute kitten by night ₍ᐢ. .ᐢ₎♡ ↓",
    "18 ☆ surviving finals on iced coffee and attention ♡ click below ↓",
    "soft spoken 18yo college girl ♡ your favorite distraction ↓",
    "18 ⋆ sweet smiles & cozy dorm nights ☆ reply here ↓",
    "₍ᐢ. .ᐢ₎♡ 18 | sweet little secret ↓",
    "18 ⋆ dorm room angel ౨ৎ tap the link below ↓",
    "just 18 ☆ soft blankets & sweet dreams ♡ chat with me ↓"
]

def load_female_names():
    if os.path.exists(NAMES_VAULT_FILE):
        try:
            with open(NAMES_VAULT_FILE, "r") as f:
                data = json.load(f)
                if isinstance(data, list) and data:
                    return data
        except Exception:
            pass
    # Save default if missing
    save_female_names(DEFAULT_FEMALE_NAMES)
    return list(DEFAULT_FEMALE_NAMES)

def save_female_names(names):
    with open(NAMES_VAULT_FILE, "w") as f:
        json.dump(names, f, indent=4)

def load_female_bios():
    if os.path.exists(BIOS_VAULT_FILE):
        try:
            with open(BIOS_VAULT_FILE, "r") as f:
                data = json.load(f)
                if isinstance(data, list) and data:
                    return data
        except Exception:
            pass
    # Save default if missing
    save_female_bios(DEFAULT_FEMALE_BIOS)
    return list(DEFAULT_FEMALE_BIOS)

def save_female_bios(bios):
    with open(BIOS_VAULT_FILE, "w") as f:
        json.dump(bios, f, indent=4)

def get_random_female_name():
    names = load_female_names()
    return random.choice(names) if names else "Chloe"

def get_random_female_bio():
    bios = load_female_bios()
    return random.choice(bios) if bios else "18 ☆ college is ruining me"
