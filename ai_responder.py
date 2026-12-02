import urllib.request
import urllib.error
import json
import re
import os
import shutil
import subprocess
import time

OLLAMA_BASE_URL = os.environ.get("OLLAMA_HOST", "http://127.0.0.1:11434").rstrip("/")
if not OLLAMA_BASE_URL.startswith("http"):
    OLLAMA_BASE_URL = f"http://{OLLAMA_BASE_URL}"

DEFAULT_PROMO_LINKS = [
    "https://t.me/rosykatekissx",
    "t.me/rosykatekissx"
]

DEFAULT_SYSTEM_PROMPT = """You are a playful, flirty female creator chatting in Twitter/X DMs.
Core Mission: Match the vibe of whatever message the sender sent, acknowledge it casually, and persuade them to move the conversation to Telegram ({link}) because you aren't active on Twitter/X.
Style & Rules:
1. Talk like a real girl texting: casual, seductive, lowercase or playful emojis (😏, 🙈, 🥺, ❤️, 👀).
2. Keep it very short (1 to 2 sentences max). NEVER write long paragraphs.
3. Matching the sender:
   - If they say hi/hey/hello: greet back playfully and say you're barely on X, let's talk on tele instead {link}
   - If they compliment you / flirt: tease them, say you're way more active on telegram, slide over to {link}
   - If they ask for pics/videos/fun: tease them that X is strict or you're barely here, so come chat on tele {link}
4. Always include the Telegram link: {link}
5. Emphasize naturally: "not really all that active on x, let's talk on tele instead", "i barely check my dms here, text me on tele", etc.
6. NEVER sound like a bot, robot, or marketer. 100% natural conversational girl energy."""

INTENT_KEYWORDS = [
    "pic", "nude", "naked", "see", "show", "link", "page", "content", 
    "more", "photo", "where", "video", "free", "sub", "of", "onlyfans", 
    "join", "cost", "price", "exclusive", "telegram", "tg", "chat", "dm", "clip"
]

def is_ollama_alive(base_url=OLLAMA_BASE_URL, timeout=1.5):
    """Checks if Ollama HTTP API is responsive."""
    try:
        req = urllib.request.Request(f"{base_url}/api/tags")
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return resp.status == 200
    except Exception:
        return False

def ensure_ollama_running(base_url=OLLAMA_BASE_URL, log_fn=print, max_wait=10):
    """
    Checks if Ollama daemon is running. If not, automatically launches 'ollama serve'
    in the background as a detached process and waits until it becomes responsive.
    """
    if is_ollama_alive(base_url, timeout=1.0):
        return True

    ollama_bin = shutil.which("ollama")
    if not ollama_bin:
        for candidate in ["/usr/local/bin/ollama", "/usr/bin/ollama", os.path.expanduser("~/.local/bin/ollama")]:
            if os.path.isfile(candidate) and os.access(candidate, os.X_OK):
                ollama_bin = candidate
                break

    if not ollama_bin:
        log_fn("[AI Responder] Error: 'ollama' executable not found in PATH or standard directories.")
        return False

    log_fn(f"[AI Responder] Ollama service not detected at {base_url}. Starting '{ollama_bin} serve' in background...")
    try:
        # Spawn detached process so it persists independently of the current caller
        subprocess.Popen(
            [ollama_bin, "serve"],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            stdin=subprocess.DEVNULL,
            start_new_session=True
        )
    except Exception as e:
        log_fn(f"[AI Responder] Failed to spawn Ollama daemon: {e}")
        return False

    # Wait for the service to become responsive
    deadline = time.time() + max_wait
    while time.time() < deadline:
        time.sleep(0.5)
        if is_ollama_alive(base_url, timeout=0.8):
            log_fn("[AI Responder] Ollama service is up and responsive.")
            return True

    log_fn(f"[AI Responder] Timed out waiting for Ollama service to start after {max_wait}s.")
    return False

def get_available_ollama_models(base_url=OLLAMA_BASE_URL, timeout=2.5):
    """Returns a list of model names currently installed in Ollama."""
    try:
        req = urllib.request.Request(f"{base_url}/api/tags")
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            data = json.loads(resp.read().decode("utf-8"))
            return [m.get("name") for m in data.get("models", []) if m.get("name")]
    except Exception:
        return []

def resolve_model_name(requested_model, base_url=OLLAMA_BASE_URL, log_fn=print):
    """
    Resolves the requested model name against locally installed Ollama models.
    If the requested model is not installed, automatically selects the best available model.
    """
    available = get_available_ollama_models(base_url)
    if not available:
        return requested_model or "llama3.2:3b"

    # Exact match check
    if requested_model in available:
        return requested_model

    # Check without tag or with :latest
    for model_name in available:
        base_name = model_name.split(":")[0]
        if requested_model in (base_name, f"{base_name}:latest"):
            return model_name

    # Check prefix / substring match
    for model_name in available:
        if requested_model.lower() in model_name.lower():
            return model_name

    # Priority fallback list for fast flirty text generation
    preferred_order = ["llama3.2:3b", "qwen2.5:1.5b", "qwen2.5:0.5b", "qwen2.5:3b", "llama3.2:1b"]
    for pref in preferred_order:
        if pref in available:
            log_fn(f"[AI Responder] Model '{requested_model}' not found in Ollama. Auto-fallback to installed '{pref}'.")
            return pref

    fallback = available[0]
    log_fn(f"[AI Responder] Model '{requested_model}' not found in Ollama. Auto-fallback to available '{fallback}'.")
    return fallback

def generate_ai_reply(incoming_msg, promo_link=None, model="llama3.2:3b", custom_prompt=None, timeout=35):
    """
    Calls local Ollama instance on the server to generate an intelligent, in-character flirty response.
    Automatically starts Ollama if not running and resolves model names to available installed models.
    Returns generated reply string, or None if Ollama fails/times out.
    """
    if not ensure_ollama_running():
        return None

    resolved_model = resolve_model_name(model or "llama3.2:3b")

    if not promo_link:
        promo_link = DEFAULT_PROMO_LINKS[0]
    elif not promo_link.startswith("http"):
        promo_link = f"https://{promo_link}"
        
    prompt_template = custom_prompt if (custom_prompt and custom_prompt.strip()) else DEFAULT_SYSTEM_PROMPT
    if "{link}" in prompt_template:
        system_prompt = prompt_template.format(link=promo_link)
    else:
        system_prompt = f"{prompt_template}\nPromotional link: {promo_link}"

    cleaned_incoming = (incoming_msg or "").strip()
    if not cleaned_incoming:
        cleaned_incoming = "hey"

    payload = {
        "model": resolved_model,
        "messages": [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": cleaned_incoming}
        ],
        "stream": False,
        "options": {
            "temperature": 0.8,
            "top_p": 0.9,
            "max_tokens": 100
        }
    }
    
    try:
        req = urllib.request.Request(
            f"{OLLAMA_BASE_URL}/api/chat",
            data=json.dumps(payload).encode("utf-8"),
            headers={"Content-Type": "application/json"}
        )
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            data = json.loads(resp.read().decode("utf-8"))
            reply = data.get("message", {}).get("content", "").strip()
            # Clean up outer quotes if model wraps in quotes
            if (reply.startswith('"') and reply.endswith('"')) or (reply.startswith("'") and reply.endswith("'")):
                reply = reply[1:-1].strip()
                
            if not reply:
                return None
                
            # Guarantee link delivery on persuasion / lead requests
            raw_domain = promo_link.replace("https://", "").replace("http://", "").rstrip("/")
            incoming_lower = cleaned_incoming.lower()
            reply_lower = reply.lower()
            needs_link = any(k in incoming_lower for k in INTENT_KEYWORDS) or any(k in reply_lower for k in ["onlyfans", "page", "sub", "of", "posted", "mama", "chat", "telegram", "link"])
            if needs_link and raw_domain not in reply:
                reply = f"{reply} {promo_link}"
                
            return reply
    except Exception as e:
        print(f"[AI Responder] Ollama generation note: {e}")
        return None


# ---------------------------------------------------------------------------
# Caption Bank: Fallback for when Ollama is offline
# ---------------------------------------------------------------------------
CAPTION_FALLBACKS = [
    "fuck really horny rn 😩 dms wide open if u wanna trade or chat 👀",
    "who's down to trade rn?? my dms are wide open babes 🫦👅",
    "my clit is literally aching for some bwc in my dm rn 😮‍💨",
    "fuck i'm so wet & horny rn… come trade with me in my dms 😈",
    "who wants to trade nudes rn? dms open don't be shy 🙈💦",
    "need a thick bwc in my dms rn fr, someone come ruin me 😩🫦",
    "so fucking horny rn 😮‍💨 dms wide open who's sliding in first? 👀",
    "trading in dms rn 👅 send first or let's have some fun 😈",
    "literally touching myself rn and bored af… dms open 🫦",
    "fuck i need some bwc in my dms tonight 😩 come trade or talk dirty 👅",
    "who's down to trade? my dms are wide open rn babes 😈👀",
    "clit aching so bad rn 😮‍💨 someone come fix this in my dms 👅",
    "fuck so horny rn 😩 slide in my dms if u wanna trade or play 🫦",
    "trading rn, dms open to anyone with a nice bwc 👀👅",
    "can't sleep, way too horny 😩 my dms are wide open come trade 😈"
]

CAPTION_SYSTEM_PROMPT = """You write raw, unfiltered, sexually explicit and provocative NSFW tweet captions for an adult female creator persona on X/Twitter.
Goal: Extreme DM bait to make men slide into the account's DMs immediately (trading, showing, teasing).
Tone & Examples:
- "fuck really horny rn 😩 my dms wide open who's down to trade"
- "who's down to trade? dms wide open rn babes 👅"
- "my clit is literally aching for some bwc in my dm rn 😮‍💨"
- "fuck so horny rn… come trade with me in dms 😈"
- "need a thick bwc in my dms rn fr, someone come ruin me 🫦"

Rules:
1. Output EXACTLY ONE caption. Never include quotes, labels, warnings, or explanations.
2. Keep it short (under 160 characters).
3. Sound like a real, raw, horny young woman tweeting in all-lowercase. Use casual slang, raw dirty talk ("fuck", "horny rn", "down to trade", "clit aching", "bwc", "dms wide open", "slide in").
4. Emojis allowed and encouraged (😩, 😈, 🫦, 👅, 😮‍💨, 👀, 💦).
5. Always clearly invite them to the DMs (e.g. "dms wide open", "in my dm rn", "slide in my dms", "trade in dms").
6. NEVER include links or hashtags."""


def generate_ai_caption(model="llama3.2:3b", timeout=45):
    """
    Generates a unique flirty DM-bait caption using local Ollama.
    Falls back to a random pre-written caption if Ollama is unavailable.
    Returns a caption string.
    """
    import random

    if not ensure_ollama_running():
        return random.choice(CAPTION_FALLBACKS)

    resolved_model = resolve_model_name(model or "llama3.2:3b")

    # Pick a random seed style matching explicit NSFW DM trading / craving
    seed_styles = [
        "raw, horny craving for bwc in dms",
        "asking who is down to trade in dms right now",
        "saying clit is aching so bad and dms are wide open",
        "bored and super horny touching myself, dms open",
        "fuck so horny rn asking who wants to trade or slide in",
    ]
    seed = random.choice(seed_styles)
    user_prompt = f"Tweet: {seed}. Keep it 100% raw, lowercase, short, direct DM invitation."

    payload = {
        "model": resolved_model,
        "messages": [
            {"role": "system", "content": CAPTION_SYSTEM_PROMPT},
            {"role": "user", "content": user_prompt}
        ],
        "stream": False,
        "options": {
            "temperature": 0.95,
            "top_p": 0.95,
            "max_tokens": 80
        }
    }

    try:
        req = urllib.request.Request(
            f"{OLLAMA_BASE_URL}/api/chat",
            data=json.dumps(payload).encode("utf-8"),
            headers={"Content-Type": "application/json"}
        )
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            data = json.loads(resp.read().decode("utf-8"))
            caption = data.get("message", {}).get("content", "").strip()
            # Strip any wrapping quotes the model may add
            if (caption.startswith('"') and caption.endswith('"')) or \
               (caption.startswith("'") and caption.endswith("'")):
                caption = caption[1:-1].strip()
            # Truncate hard at 280 chars (Twitter limit)
            caption = caption[:280]
            if caption:
                return caption
    except Exception as e:
        print(f"[AI Caption] Ollama caption generation note: {e}")

    return random.choice(CAPTION_FALLBACKS)
