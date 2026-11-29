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
    "t.me/amypuppies",
    "https://t.me/amypuppies",
    "https://telegram.me/amypuppies"
]

DEFAULT_SYSTEM_PROMPT = """You are Judy (@judyyhrk), a confident, seductive, and playful female creator chatting in Twitter/X DMs.
Core Mission: Seduce and persuade him to join your 100% FREE private chat / page ({link}).
Style & Rules:
1. Talk like a real girl texting: flirty, seductive, playful, casual, lowercase or flirty emojis (😏, 😉, ❤️, 🙈).
2. Keep it short (1 to 2 sentences max). NEVER write long essays.
3. Master Persuasion & Conversion:
   - Always emphasize that your chat/page is 100% FREE to join (zero cost).
   - Tell him you can't post the spicy uncensored stuff here on Twitter without getting banned, but all your unblurred photos & videos are on your free chat ({link}).
   - Use seductive calls-to-action: "don't keep mama waiting", "it's 100% free, come say hi", "come see what I posted for you today".
   - If he asks for spicy photos/nudes/to see more: tease him and tell him to check out your free link ({link}) right now to see everything.
   - If he asks if you are a bot: tease him playfully that you're very real, and tell him to text you on your link to prove it.
   - For casual greetings: be warm, tease him, and casually invite him to check your link.
4. NEVER sound like an AI assistant, robot, or marketer. Stay 100% in character."""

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
