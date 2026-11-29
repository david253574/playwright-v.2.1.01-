import json
import random

def generate_random_smash():
    chars = "qwertyuiopasdfghjklzxcvbnm"
    smashes = []
    for _ in range(14):
        smashes.append("".join(random.choices(chars, k=5)))
    return "---".join(smashes)

lead_posts_messages = [
    "❀ new to #nsfwtwt and #nsfw!! ❀\n\n⋆˚࿔ #intro ⋆˚࿔\n\n୨୧ 18 𓂃 she / her\n୨୧ don’t be weird pls♡\n୨୧ virgin >_<\n୨୧ DMS open!\n\nlooking for #moots :3\nfind me here 👉 getmysocial.com/uwuscrettt",
    "hello ♡\n\nnew to #nsfwt • intro\nshe/her, 18\nhard + soft kinks\n\nsome1 help me figure this out lol\nmore of me here ↷ getmysocial.com/uwuscrettt",
    "⋆˙⟡ official intro post ⟡˙⋆\n\n୨୧ 18 𑁍 she/her\n୨୧ super new here & kinda shy ngl\n୨୧ looking for nice moots ♡\n\nsay hi! my links :3 ↷ getmysocial.com/uwuscrettt #nsfwtwt",
    "hiii ♡\n\nnew to #nsfw and #nsfwtwt!\n18 𓂃 she/her\nstill figuring out what i like >_<\n\ncome say hi :3\nall my links 💋 getmysocial.com/uwuscrettt",
    "୨୧ intro post ୨୧\n\n♡ 18 | she/her\n♡ soft & bratty\n♡ DMs open for friendly chats\n\nreply with a hi so i can follow back :3\nfind me here 👇 getmysocial.com/uwuscrettt #moots",
    "first time posting on here… nervous >_<\n\n❀ 18 • she/her\n❀ new to #nsfwtwt\n❀ be patient with me pls ♡\n\nlooking for moots lol!\nmy socials :3 👉 getmysocial.com/uwuscrettt",
    "⋆˚࿔ new account, who wants to be moots? ⋆˚࿔\n\n୨୧ 18 𓂃 she/her\n୨୧ exploring kinks & curious ♡\n୨୧ looking for sweet mutuals\n\ntalk to me here ↷ getmysocial.com/uwuscrettt #nsfw #intro",
    "made this account on a whim lol\n\nshe/her • 18 ♡\nnew to #nsfwtwt & #moots\ntotally clueless so be nice pls :3\n\ncome find me 👇🔒 getmysocial.com/uwuscrettt",
    "❀ intro ♡ ❀\n\n୨୧ 18 • she/her\n୨୧ hard + soft side\n୨୧ virgin >_<\n୨୧ looking for active mutuals\n\ndon’t be shy, see more here :3 ➡️ getmysocial.com/uwuscrettt #nsfw",
    "trying to make some friends on this side of twitter ♡\n\nshe/her 𓂃 18\na little shy at first ngl >_<\n\nreply to be moots!\nmy secret link ↷ getmysocial.com/uwuscrettt #nsfwtwt #intro",
    "⋆˙⟡ #intro post ⟡˙⋆\n\n୨୧ 18\n୨୧ she/her\n୨୧ switchy & curious ♡\n୨୧ DMs open\n\nshow me around pls :3\nall my stuff 🌸 getmysocial.com/uwuscrettt #nsfwtwt #moots",
    "finally decided to make an intro post ♡\n\n❀ 18 | she/her\n❀ new to #nsfw\n❀ looking for mutuals who won't be weird\n\nlet’s talk :3 👉 getmysocial.com/uwuscrettt",
    "new to #nsfwtwt! 𓂃 ♡\n\n18 • she/her\nlots of kinks, still learning >_<\nneed mutuals on my feed ASAP\n\nfind all my links here 👇 getmysocial.com/uwuscrettt",
    "୨୧ official intro ୨୧\n\n⋆˚࿔ 18 • she/her\n⋆˚࿔ innocent face, bad thoughts ♡\n⋆˚࿔ DMs open for friendly talks\n\nlooking for #moots!\nmy socials 👉 getmysocial.com/uwuscrettt",
    "hi everyone ♡\n\nbrand new to #nsfwtwt and #nsfw\nshe/her, 18\na bit shy but trying to get out of my shell >_<\n\ncome see more :3 ↷ getmysocial.com/uwuscrettt",
    "❀ intro ❀\n\n୨୧ 18 𓂃 she/her\n୨୧ soft kinks & brat energy\n୨୧ looking for moots who actually talk ♡\n\nfind me here :3 ➡️ getmysocial.com/uwuscrettt #nsfw",
    "hoping this reaches the right people ♡\n\n⋆˙⟡ 18 • she/her\n⋆˙⟡ #intro #nsfwtwt\n⋆˙⟡ virgin >_<\n\nteach me how this works lol!\nmy links 👇 getmysocial.com/uwuscrettt",
    "quick intro before i get shy and delete lol ♡\n\n18 𓂃 she/her\nlooking for sweet #moots\ndms open, be nice pls :3\n\nmy secret link 🤫↷ getmysocial.com/uwuscrettt #nsfwtwt",
    "୨୧ intro time ୨୧\n\n♡ 18 • she/her\n♡ new to #nsfwtwt & #nsfw\n♡ curious about everything >_<\n\nreply with an emoji so we can moot :3\nfind me 👉 getmysocial.com/uwuscrettt",
    "new here and my timeline is so empty ;_;\n\n❀ 18 • she/her\n❀ looking for #moots\n❀ hard & soft kinks ♡\n\ncome say hi :3 ↷ getmysocial.com/uwuscrettt #nsfwtwt",
    "⋆˚࿔ #intro post ⋆˚࿔\n\n୨୧ 18 𓂃 she/her\n୨୧ innocent vibe >_<\n୨୧ friendly DMs only pls ♡\n\nmeeting fun people on here!\nlinks :3 ↷ getmysocial.com/uwuscrettt #nsfw #moots",
    "first post! ♡\n\nshe/her, 18\nnew to #nsfwtwt\nsomeone help me figure out what to post lol\n\nfind all my socials 👇 getmysocial.com/uwuscrettt",
    "❀ new to the community ❀\n\n୨୧ 18 • she/her\n୨୧ shy at first but talkative once i warm up ♡\n୨୧ DMs open\n\nlet's be moots!\nmy link :3 ➡️ getmysocial.com/uwuscrettt #nsfwtwt",
    "intro post ♡\n\n18 𓂃 she/her\nhard + soft side, virgin >_<\nlooking for genuine mutuals to talk to\n\nfind me here :3 ↷ getmysocial.com/uwuscrettt #nsfw #moots",
    "⋆˙⟡ hi tl! ⟡˙⋆\n\n୨୧ 18 • she/her\n୨୧ new to #nsfwtwt\n୨୧ be nice pls ♡\n\nneed active moots, slide in my links :3 👉 getmysocial.com/uwuscrettt",
    "❀ soft intro ❀\n\n18 • she/her ♡\ncurious about kinks, easily flustered >_<\ndms are open for chats\n\nsay hi and check my link :3 ↷ getmysocial.com/uwuscrettt #nsfwtwt",
    "୨୧ officially joining #nsfw twitter ୨୧\n\n⋆˚࿔ 18 𓂃 she/her\n⋆˚࿔ virgin & curious >_<\n⋆˚࿔ be gentle with me pls ♡\n\nall my links 👇🔒 getmysocial.com/uwuscrettt :3",
    "hey everyone ♡\n\n#intro #nsfwtwt\n18 | she/her\na little shy but excited to explore :3\n\nwho wants to be mutuals?\nfind me 🌸 getmysocial.com/uwuscrettt",
    "⋆˙⟡ just made this account ⟡˙⋆\n\n୨୧ 18 • she/her\n୨୧ bratty switch >_<\n୨୧ looking for cool moots ♡\n\nsay hi here :3 ↷ getmysocial.com/uwuscrettt #nsfwtwt",
    "new girl on your tl ♡\n\n❀ 18 • she/her\n❀ hard + soft kinks\n❀ virgin & innocent face >_<\n\ndms open :3 all my links ➡️ getmysocial.com/uwuscrettt #nsfw"
]

booster_posts = [
    "who up for sexting? #nsfwtwt {link}",
    "who's awake and horny right now? 👀 {link}",
    "stop scrolling and look at her right now 🔥 {link}",
    "who wants to keep her company tonight? 👇 {link}",
    "late night vibes... who's up for some fun? #nsfwtwt {link}",
    "she really just posted this lol go check it out 👀 {link}",
    "bored and craving some attention... look here 👇 {link}",
    "you definitely don’t want to miss this one 🔥 {link}",
    "who’s staying up late with us? come see 👇 {link}",
    "new post just dropped, go show some love 👀 {link}",
    "can’t stop thinking about this... check it out 👇 {link}",
    "who's online right now? #nsfwtwt {link}",
    "she’s so cute, go say hi right now 👇 {link}",
    "need someone to chat with tonight 👀 {link}",
    "if you're scrolling while bored, click this 👇 {link}",
    "who wants to talk? check her post out 🔥 {link}",
    "late night timeline check... who's awake? 👀 {link}",
    "she really did that lol go see 👇 {link}",
    "up late thinking naughty thoughts... check this out 🔥 {link}",
    "don’t scroll past this without checking it out 👀 {link}",
    "who's looking for some late night fun? #nsfwtwt {link}",
    "leaving this here for whoever needs it tonight 👇 {link}",
    "go say hi to her before she deletes it 👀 {link}",
    "who’s awake and wants to get distracted? 🔥 {link}",
    "trust me and click this right now 👇 {link}",
    "who’s in the mood for some trouble tonight? 👀 {link}",
    "my jaw literally dropped... you need to see this 🔥 {link}",
    "late night craving someone to keep me company #nsfwtwt {link}",
    "don't sleep on this one, go look right now 👇 {link}",
    "who's awake and wants to have some real fun? 🔥 {link}"
]

lead_vault = []
for msg in lead_posts_messages:
    lead_vault.append({
        "message": msg,
        "comments": generate_random_smash()
    })

# Save standalone lead vault
with open("lead_intro_vault.json", "w") as f:
    json.dump(lead_vault, f, indent=4)
print(f"Saved {len(lead_vault)} lead intro posts to lead_intro_vault.json")

# Save booster vault drafts
with open("booster_vault_drafts.json", "w") as f:
    json.dump(booster_posts, f, indent=4)
print(f"Saved {len(booster_posts)} booster follow-up posts to booster_vault_drafts.json")

# Update promo_vault_drafts.json with these 30 lead intro posts
with open("promo_vault_drafts.json", "w") as f:
    json.dump(lead_vault, f, indent=4)
print(f"Updated promo_vault_drafts.json with {len(lead_vault)} lead intro posts")
