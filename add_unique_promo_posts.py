import json
import random
import string

def generate_random_smash():
    chars = string.ascii_lowercase
    smashes = ["".join(random.choices(chars, k=5)) for _ in range(14)]
    return "---".join(smashes)

# Load existing vault to ensure zero repetitions
with open("promo_vault_drafts.json", "r") as f:
    existing_vault = json.load(f)

existing_messages = set(item["message"].strip() for item in existing_vault)

# 100 clean, diverse, high-converting promo drafts across distinct themes
new_post_templates = [
    # --- Theme 1: Behind-The-Scenes & Media Showcase ---
    "Behind the scenes from today's set 📸✨ The full uncut album is now live!\n\nCheck it out here 👉 exclusive.uwusocial.workers.dev",
    "Finally dropped the video everyone was asking for in my DMs 🎥👀 Don't miss out!\n\nWatch here ➡️ exclusive.uwusocial.workers.dev",
    "Recorded something super special this afternoon... the full clip is waiting for you 🎬💖\n\nUnlock it here 👇 exclusive.uwusocial.workers.dev",
    "Tired of just seeing short previews? The full unedited gallery is ready for you 🔓✨\n\nSee everything 👉 exclusive.uwusocial.workers.dev",
    "My camera roll from this week is completely out of control 🤭📸\n\nCome take a look ➡️ exclusive.uwusocial.workers.dev",
    "Sneak peek of today's favorite look ✨ Drop a comment if you want the full set!\n\nAll photos here 👇 exclusive.uwusocial.workers.dev",
    "Couldn't resist posting a teaser of this new video... full length version uploaded 🎬💫\n\nWatch now 👉 exclusive.uwusocial.workers.dev",
    "Just updated my private vault with 20+ new clips and high-res photos 📁✨\n\nAccess the vault ➡️ exclusive.uwusocial.workers.dev",
    "The lighting in this clip was way too perfect not to share with you all 💡✨\n\nFull reel here 👇 exclusive.uwusocial.workers.dev",
    "Proof that good things come in small packages 🎀 Tap below to see the full set!\n\nSee more 👉 exclusive.uwusocial.workers.dev",
    "A little preview before I sign off for the night... full post is on my page 🌙✨\n\nCome see ➡️ exclusive.uwusocial.workers.dev",
    "You asked for a closer look, so here it is! Unfiltered and uncut 🔍💖\n\nFind it here 👇 exclusive.uwusocial.workers.dev",
    "Spent all morning filming this new set just for you guys 🎬✨ Hope you love it!\n\nWatch here 👉 exclusive.uwusocial.workers.dev",
    "The camera definitely loved this angle today 📸 Don't miss the full high-res series!\n\nUnlock it ➡️ exclusive.uwusocial.workers.dev",
    "Raw, unedited, and straight from my personal camera roll 📱✨\n\nCheck it out 👇 exclusive.uwusocial.workers.dev",
    "This might be my absolute favorite video I've ever made... go see for yourself 🎬🔥\n\nWatch now 👉 exclusive.uwusocial.workers.dev",
    "Just uploaded the extended cut to my private gallery 🎞️ Access is open now!\n\nDirect link ➡️ exclusive.uwusocial.workers.dev",
    "Sharing an exclusive sneak peek today... tap below to see the full reveal 🎁✨\n\nSee it here 👇 exclusive.uwusocial.workers.dev",
    "Got a little carried away during today's photoshoot 🤭📸\n\nSee the full collection 👉 exclusive.uwusocial.workers.dev",
    "New favorite reel just went live! Tap the link to catch the full vibe 🎥✨\n\nWatch here ➡️ exclusive.uwusocial.workers.dev",

    # --- Theme 2: Interactive, Polls & Engagement Hooks ---
    "Be completely honest: what's the first thing you noticed about this clip? 👀💭\n\nTell me here 👉 exclusive.uwusocial.workers.dev",
    "Rate this outfit on a scale of 1 to 10... or just come see what's next 😉✨\n\nVote here ➡️ exclusive.uwusocial.workers.dev",
    "Are you an early bird or a late-night scroller? Either way, I'm waiting for you 🌙\n\nChat with me 👇 exclusive.uwusocial.workers.dev",
    "Drop an emoji if you're still awake right now! Checking out everyone who stops by 👀\n\nFind me here 👉 exclusive.uwusocial.workers.dev",
    "Help me settle a debate: should I keep this set or post something even bolder? 🙈\n\nLet me know ➡️ exclusive.uwusocial.workers.dev",
    "If you could ask me anything right now with zero filter, what would it be? 💬✨\n\nAsk me here 👇 exclusive.uwusocial.workers.dev",
    "Who else needs a quick distraction from work or studying today? 🙋‍♀️\n\nTake a break with me 👉 exclusive.uwusocial.workers.dev",
    "Guess what color set I'm wearing in the full shoot... win a surprise if you're right! 🎨✨\n\nGuess here ➡️ exclusive.uwusocial.workers.dev",
    "Would you let me pick out your favorite movie for tonight? 🍿🎬\n\nCome hang out 👇 exclusive.uwusocial.workers.dev",
    "What's your biggest guilty pleasure when you have the whole house to yourself? 🛋️✨\n\nConfess here 👉 exclusive.uwusocial.workers.dev",
    "One truth and one lie about me... come see if you can figure out which is which 🔍\n\nPlay along ➡️ exclusive.uwusocial.workers.dev",
    "Tell me your favorite song right now so I can add it to my private playlist 🎶🎧\n\nShare with me 👇 exclusive.uwusocial.workers.dev",
    "Are you more spontaneous or do you like having a solid plan? Let's find out 🎲✨\n\nChat here 👉 exclusive.uwusocial.workers.dev",
    "Quick question for the timeline: coffee, tea, or late-night drinks? ☕🍸\n\nTell me here ➡️ exclusive.uwusocial.workers.dev",
    "If we were trapped in an elevator together for an hour, what would we talk about? 🛗💭\n\nCome say hi 👇 exclusive.uwusocial.workers.dev",
    "Leave a like if this stopped your scroll! Come introduce yourself properly 💖\n\nMy link here 👉 exclusive.uwusocial.workers.dev",
    "What's one thing that never fails to put a smile on your face? 😊✨\n\nMake me smile ➡️ exclusive.uwusocial.workers.dev",
    "Should I post part 2 tomorrow or drop it right now? Let me know in my inbox 📥\n\nVote now 👇 exclusive.uwusocial.workers.dev",
    "Who's online and actually down to have a real conversation tonight? 💬🌙\n\nMessage me 👉 exclusive.uwusocial.workers.dev",
    "You looked twice, didn't you? Might as well come say hello 😉✨\n\nSay hi ➡️ exclusive.uwusocial.workers.dev",

    # --- Theme 3: VIP Membership, Exclusive Content & Direct CTAs ---
    "Private room is officially unlocked for tonight! Come see what everyone's raving about 🔑✨\n\nJoin here 👉 exclusive.uwusocial.workers.dev",
    "Direct 1-on-1 messaging is active for the next few hours! Come keep me company 💌\n\nSlide in here ➡️ exclusive.uwusocial.workers.dev",
    "Just released my monthly subscriber bundle with exclusive bonuses 🎁 Don't miss it!\n\nGet access 👇 exclusive.uwusocial.workers.dev",
    "Everything I can't share publicly on this timeline is waiting for you right here 🔒✨\n\nUnlock it all 👉 exclusive.uwusocial.workers.dev",
    "All new members this evening get instant access to my entire archive 📚💎\n\nJoin the club ➡️ exclusive.uwusocial.workers.dev",
    "My VIP channel is getting five brand-new exclusive posts today! Jump in now 🚀\n\nDirect access 👇 exclusive.uwusocial.workers.dev",
    "Looking for high-quality, authentic content updated every single day? You found it 💖\n\nExplore here 👉 exclusive.uwusocial.workers.dev",
    "No ads, no spam, just pure daily updates and personal messages with me 🥰✨\n\nConnect here ➡️ exclusive.uwusocial.workers.dev",
    "First 20 people who click through get a special welcome gift in their inbox 🎁💌\n\nClaim yours 👇 exclusive.uwusocial.workers.dev",
    "Curated especially for those who appreciate the finer details ✨ Step inside!\n\nAccess here 👉 exclusive.uwusocial.workers.dev",
    "Don't wait until this link expires! Tap below to join my private community ⏳✨\n\nJoin today ➡️ exclusive.uwusocial.workers.dev",
    "All my secret content, daily vlogs, and behind-the-scenes moments in one place 📱💫\n\nSee it all 👇 exclusive.uwusocial.workers.dev",
    "Your front-row seat to everything I'm creating this month 🎟️✨ Welcome inside!\n\nStep right in 👉 exclusive.uwusocial.workers.dev",
    "Fresh content dropped just 10 minutes ago! Go check the latest upload 👀🔥\n\nLatest post ➡️ exclusive.uwusocial.workers.dev",
    "The best way to support my creative journey and get closest to me 💕\n\nSupport here 👇 exclusive.uwusocial.workers.dev",
    "Exclusive sets, personalized notes, and daily interactive stories 🌟 Join me!\n\nSign up 👉 exclusive.uwusocial.workers.dev",
    "Unlock my complete media collection with just one click 🔓✨\n\nOpen collection ➡️ exclusive.uwusocial.workers.dev",
    "Where the real conversation happens! Say goodbye to crowded timelines 🤫💬\n\nFind me inside 👇 exclusive.uwusocial.workers.dev",
    "My private portfolio is fully updated for the week. Take a tour today! 🖼️✨\n\nEnter here 👉 exclusive.uwusocial.workers.dev",
    "Ready for the unfiltered version of me? Tap below and see what you've been missing 💖\n\nDiscover more ➡️ exclusive.uwusocial.workers.dev",

    # --- Theme 4: Playful, Witty & Flirty Teasers ---
    "Warning: clicking this link may cause a serious loss of productivity today ⚠️😉\n\nRisk it here 👉 exclusive.uwusocial.workers.dev",
    "I'm usually pretty shy, but today I'm feeling extra adventurous 😇✨\n\nSee why ➡️ exclusive.uwusocial.workers.dev",
    "They say good things take time, but this set was definitely worth the wait ⏳💋\n\nCheck it out 👇 exclusive.uwusocial.workers.dev",
    "Can't seem to focus on anything today... someone please come keep me entertained 🥺\n\nDistract me 👉 exclusive.uwusocial.workers.dev",
    "I promised myself I would be good today, but rules are meant to be bent a little 🤭✨\n\nSee the proof ➡️ exclusive.uwusocial.workers.dev",
    "Life is too short to miss out on cute distractions like this 🎀 Tap below!\n\nTreat yourself 👇 exclusive.uwusocial.workers.dev",
    "A little sweet, a little trouble, and completely unforgettable 🍭✨\n\nFind out more 👉 exclusive.uwusocial.workers.dev",
    "You caught me on a really good day... come say hi while I'm in such a great mood 🥰\n\nSay hello ➡️ exclusive.uwusocial.workers.dev",
    "Just a friendly reminder that you deserve a little treat today 🎁✨\n\nUnwrap it here 👇 exclusive.uwusocial.workers.dev",
    "I have a secret and I'm really bad at keeping them... want to hear? 🤫👂\n\nListen in 👉 exclusive.uwusocial.workers.dev",
    "Some people light up a room, I prefer to turn the lights down low 🕯️✨\n\nJoin the vibe ➡️ exclusive.uwusocial.workers.dev",
    "Caught daydreaming again... care to join my thoughts? 💭💖\n\nStep inside 👇 exclusive.uwusocial.workers.dev",
    "Not your average creator. Come see what makes my space so special 🌟✨\n\nExplore here 👉 exclusive.uwusocial.workers.dev",
    "If you're reading this, this is your official sign to take a 5-minute break with me ☕\n\nTake a break 👉 exclusive.uwusocial.workers.dev",
    "Cute face, playful personality, and always up for some fun conversation 🌸\n\nConnect here ➡️ exclusive.uwusocial.workers.dev",
    "I was told this outfit was a little too distracting... what do you think? 🙈✨\n\nJudge for yourself 👇 exclusive.uwusocial.workers.dev",
    "Don't worry, I won't bite... unless we're sharing snacks 🍓😋\n\nCome hang out 👉 exclusive.uwusocial.workers.dev",
    "My favorite part of the day is checking in with you guys! Come say what's up 💌\n\nChat now ➡️ exclusive.uwusocial.workers.dev",
    "Looking for someone to bring good energy and daily smiles to your feed? 💖\n\nRight here 👇 exclusive.uwusocial.workers.dev",
    "You've been scrolling for way too long... time to see something genuinely fun ✨\n\nClick here 👉 exclusive.uwusocial.workers.dev",

    # --- Theme 5: Late-Night, Cozy & Weekend Vibes ---
    "Late-night hours hit different when you've got good company 🌙✨ Come join the chat!\n\nJoin me 👉 exclusive.uwusocial.workers.dev",
    "Wide awake while the rest of the world is asleep 🌃 Who's keeping me company?\n\nTalk to me ➡️ exclusive.uwusocial.workers.dev",
    "Cozy blankets, quiet room, and lots of late-night thoughts 🕯️💭\n\nShare them with me 👇 exclusive.uwusocial.workers.dev",
    "Weekend plans: staying in, relaxing, and hanging out with you guys 🛋️✨\n\nSpend it with me 👉 exclusive.uwusocial.workers.dev",
    "Sunday morning routine: oversized hoodie, fresh coffee, and checking my messages ☕💖\n\nMessage me ➡️ exclusive.uwusocial.workers.dev",
    "The best conversations always happen after midnight 🕛 Come find out why!\n\nNight owl club 👇 exclusive.uwusocial.workers.dev",
    "All wrapped up and feeling super relaxed tonight 🧸 Come say goodnight!\n\nSay goodnight 👉 exclusive.uwusocial.workers.dev",
    "Rainy evening vibes... nothing better than staying indoors and chatting 🌧️🕯️\n\nStay warm with me ➡️ exclusive.uwusocial.workers.dev",
    "Midnight snack craving or just craving someone fun to talk to? 🌙✨\n\nCome chat 👇 exclusive.uwusocial.workers.dev",
    "Soft lights, chill music playing in the background, and my inbox is open 🎶✨\n\nDrop in 👉 exclusive.uwusocial.workers.dev",
    "Unwinding after a super busy week! Come relax with me on my private page 🧘‍♀️💖\n\nUnwind here ➡️ exclusive.uwusocial.workers.dev",
    "Who else does their best thinking at 2 AM? 🌙 Let's exchange stories!\n\nShare stories 👇 exclusive.uwusocial.workers.dev",
    "Friday night mood: zero plans and loving every second of it 🥂✨\n\nCelebrate with me 👉 exclusive.uwusocial.workers.dev",
    "Just got cozy in bed and decided to drop one more exclusive update before sleep 🛌💫\n\nCatch it here ➡️ exclusive.uwusocial.workers.dev",
    "Nothing beats a quiet evening with genuine mutuals and positive vibes 🌸\n\nBe mutuals 👇 exclusive.uwusocial.workers.dev",
    "Currently listening to my favorite playlist and feeling so inspired 🎧✨ Come vibe!\n\nVibe with me 👉 exclusive.uwusocial.workers.dev",
    "Saturday vibes are unmatched! Hope you're having an amazing weekend so far ☀️💖\n\nJoin the weekend fun ➡️ exclusive.uwusocial.workers.dev",
    "A quiet corner of the internet where we can just be ourselves without the noise 🌿✨\n\nStep into my world 👇 exclusive.uwusocial.workers.dev",
    "Late-night check-in: how was your day today? Tell me everything 🌙💬\n\nTell me here 👉 exclusive.uwusocial.workers.dev",
    "Signing off the public timeline, but the party continues on my private page 🎉✨\n\nKeep going ➡️ exclusive.uwusocial.workers.dev"
]

# Ensure zero repetition and build final promo list
added_promos = []
for template in new_post_templates:
    msg = template.strip()
    if msg not in existing_messages:
        added_promos.append({
            "message": msg,
            "comments": generate_random_smash()
        })
        existing_messages.add(msg)

print(f"Prepared {len(added_promos)} unique non-repeating promo posts.")

# Append to promo_vault_drafts.json
total_vault = existing_vault + added_promos

with open("promo_vault_drafts.json", "w") as f:
    json.dump(total_vault, f, indent=4)

print(f"Successfully saved! Vault count grew from {len(existing_vault)} to {len(total_vault)} posts.")
