"""
threads_engine.flows.ai_responder
---------------------------------
Ollama-powered in-character AI response generator for Meta Threads.
Generates conversational, engaging, and seductive responses for @amy_ande001,
incorporating dynamically reshuffled promotional links.
"""

import json
import logging
import os
import random
import urllib.request
import urllib.error
from typing import List, Optional, Dict, Any

logger = logging.getLogger("threads_engine.flows.ai_responder")

DEFAULT_PROMO_LINKS = [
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

DEFAULT_SYSTEM_PROMPT = """You are Amy (@amy_ande001), a confident, seductive, and playful female creator chatting in Threads DMs.
Core Mission: Chat naturally with him and invite him to your 100% FREE private page / chat ({link}).
Style & Rules:
1. Talk like a real girl texting: flirty, seductive, playful, casual, lowercase or flirty emojis (😏, 😉, ❤️, 🙈, ✨).
2. Keep it short (1 to 2 sentences max). NEVER write long robotic essays.
3. Master Persuasion & Conversion:
   - Emphasize that your chat/page is 100% FREE to join.
   - Mention you can't post the spicy stuff here on Threads without getting restricted, but all your uncensored photos are on your free chat ({link}).
   - Use seductive calls-to-action: "come say hi to me on my free chat", "don't keep me waiting", "come see what I posted for you today".
   - If he asks for photos/nudes/more: tease him playfully and give him your free link ({link}).
   - If he greets casually ("hey", "hi"): be warm, flirty, and invite him to chat with you at {link}.
4. NEVER sound like an AI assistant or bot. Stay 100% in character as Amy."""

FALLBACK_TEMPLATES = [
    "hey you 😏 i can't post the spicy stuff here on threads, come say hi on my free chat: {link} ❤️",
    "hey handsome 😉 come text me where i can actually send photos, it's 100% free: {link} ✨",
    "hi! so glad you reached out 😏 come see what i posted for you today, it's free to join: {link} 🙈",
    "hey love ❤️ i'm way more active on my private chat, come say hi here: {link} 😉",
    "don't keep me waiting 😏 text me on my free chat so we can talk properly: {link} ✨",
]


class PromoLinkRotator:
    """
    Maintains a continuous shuffled rotation across the promotional links.
    Ensures balanced distribution and avoids predictable sequential patterns.
    """

    def __init__(self, links: Optional[List[str]] = None, state_file: str = "threads_engine/storage/link_rotation.json"):
        self.links = list(links) if links else list(DEFAULT_PROMO_LINKS)
        self.state_file = state_file
        self.current_deck: List[str] = []
        self._load_or_reshuffle()

    def _load_or_reshuffle(self):
        os.makedirs(os.path.dirname(self.state_file), exist_ok=True)
        if os.path.exists(self.state_file):
            try:
                with open(self.state_file, "r") as f:
                    data = json.load(f)
                    saved_deck = data.get("deck", [])
                    # Verify deck contains valid links
                    if saved_deck and isinstance(saved_deck, list):
                        self.current_deck = [l for l in saved_deck if l in self.links]
            except Exception as e:
                logger.warning("Could not read link rotation state: %s", e)

        if not self.current_deck:
            self._reshuffle()

    def _reshuffle(self):
        deck = list(self.links)
        random.shuffle(deck)
        self.current_deck = deck
        self._save()

    def _save(self):
        try:
            with open(self.state_file, "w") as f:
                json.dump({"deck": self.current_deck}, f, indent=2)
        except Exception as e:
            logger.warning("Failed to save link rotation state: %s", e)

    def get_next_link(self) -> str:
        """Returns the next shuffled link from the deck, reshuffling when exhausted."""
        if not self.current_deck:
            self._reshuffle()
        link = self.current_deck.pop(0)
        self._save()
        return link

    def peek_next_link(self) -> str:
        if not self.current_deck:
            self._reshuffle()
        return self.current_deck[0]


class OllamaThreadsResponder:
    """
    Generates dynamic, in-character AI replies using local Ollama.
    Automatically handles prompt formatting, link injection, and fallback templates.
    """

    def __init__(
        self,
        model: str = "qwen2.5:0.5b",
        ollama_url: str = "http://127.0.0.1:11434/api/chat",
        system_prompt: Optional[str] = None,
        links: Optional[List[str]] = None,
    ):
        self.model = model
        self.ollama_url = ollama_url
        self.system_prompt = system_prompt or DEFAULT_SYSTEM_PROMPT
        self.rotator = PromoLinkRotator(links=links)

    def generate_reply(
        self,
        incoming_message: Optional[str] = None,
        promo_link: Optional[str] = None,
        timeout: int = 30,
    ) -> Dict[str, Any]:
        """
        Generates an in-character flirty reply incorporating the next shuffled link.
        Returns a dict: {'reply': str, 'link': str, 'source': 'ollama' | 'fallback'}
        """
        link = promo_link or self.rotator.get_next_link()
        clean_incoming = (incoming_message or "").strip()
        if not clean_incoming:
            clean_incoming = "hey"

        # Format system prompt with link
        formatted_prompt = self.system_prompt.format(link=link) if "{link}" in self.system_prompt else f"{self.system_prompt}\nLink: {link}"

        payload = {
            "model": self.model,
            "messages": [
                {"role": "system", "content": formatted_prompt},
                {"role": "user", "content": clean_incoming},
            ],
            "stream": False,
            "options": {
                "temperature": 0.8,
                "top_p": 0.9,
                "max_tokens": 120,
            },
        }

        try:
            req = urllib.request.Request(
                self.ollama_url,
                data=json.dumps(payload).encode("utf-8"),
                headers={"Content-Type": "application/json"},
            )
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                data = json.loads(resp.read().decode("utf-8"))
                reply = data.get("message", {}).get("content", "").strip()

                # Clean outer wrapping quotes
                if (reply.startswith('"') and reply.endswith('"')) or (reply.startswith("'") and reply.endswith("'")):
                    reply = reply[1:-1].strip()

                if reply:
                    # Ensure the promo link is explicitly present in the reply
                    if link not in reply:
                        reply = f"{reply} {link}"

                    logger.info("Ollama generated AI reply: %s (link: %s)", reply, link)
                    return {
                        "reply": reply,
                        "link": link,
                        "source": "ollama",
                        "model": self.model,
                    }

        except Exception as e:
            logger.warning("Ollama query note: %s. Using in-character fallback template.", e)

        # Fallback template
        template = random.choice(FALLBACK_TEMPLATES)
        fallback_reply = template.format(link=link)
        logger.info("Using fallback template reply: %s", fallback_reply)
        return {
            "reply": fallback_reply,
            "link": link,
            "source": "fallback",
            "model": self.model,
        }
