import json
import os
import time
from datetime import datetime
from dotenv import load_dotenv
import requests
from playwright.sync_api import sync_playwright
import ai_intelligence

load_dotenv()
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")

LEADS_FILE = "creator_leads.json"
JOBS_FILE = "discovery_jobs.json"
SETTINGS_FILE = "leads_settings.json"
PROFILES_FILE = "profiles.json"
CAMPAIGNS_FILE = "campaigns.json"
HISTORY_FILE = "creator_history.json"
WATCHLIST_FILE = "watchlist.json"

def load_json(filepath, default_val):
    if os.path.exists(filepath):
        try:
            with open(filepath, "r") as f:
                return json.load(f)
        except: return default_val
    return default_val

def save_json(filepath, data):
    with open(filepath, "w") as f:
        json.dump(data, f, indent=4)

def parse_followers(text):
    if not text: return 0
    text = text.replace(',', '').strip().upper()
    multiplier = 1
    if 'K' in text: multiplier = 1000; text = text.replace('K', '')
    elif 'M' in text: multiplier = 1000000; text = text.replace('M', '')
    try: return int(float(text) * multiplier)
    except: return 0

def scrape_profile(platform, username, user_data_dir=None, scrape_engagement=True):
    if platform != "x.com":
        return {"bio": f"Profile on {platform}", "followers": 1000, "recent_posts": []}
        
    print(f"Scraping {platform}/{username}")
    with sync_playwright() as p:
        try:
            if user_data_dir and os.path.exists(user_data_dir):
                browser = p.chromium.launch_persistent_context(user_data_dir=user_data_dir, headless=True, args=["--disable-blink-features=AutomationControlled", "--enable-unsafe-webgpu", "--ignore-gpu-blocklist", "--enable-features=Vulkan", "--use-angle=swiftshader", "--use-vulkan=swiftshader", "--use-gl=swiftshader"])
                page = browser.pages[0] if browser.pages else browser.new_page()
            else:
                browser = p.chromium.launch(headless=True, args=["--disable-blink-features=AutomationControlled", "--enable-unsafe-webgpu", "--ignore-gpu-blocklist", "--enable-features=Vulkan", "--use-angle=swiftshader", "--use-vulkan=swiftshader", "--use-gl=swiftshader"])
                page = browser.new_page()
                
            page.goto(f"https://x.com/{username}", wait_until="domcontentloaded", timeout=30000)
            page.wait_for_selector('[data-testid="UserDescription"]', timeout=20000)
            bio = page.locator('[data-testid="UserDescription"]').inner_text()
            
            # Find links in bio
            links = []
            try:
                link_locs = page.locator('[data-testid="UserUrl"] a').all()
                links = [l.get_attribute("href") for l in link_locs]
            except: pass
            
            followers_text = "0"
            try:
                locators = page.locator('a[href$="/verified_followers"] span, a[href$="/followers"] span')
                if locators.count() > 0:
                    followers_text = locators.first.inner_text()
            except: pass
            
            recent_posts = []
            if scrape_engagement:
                try:
                    tweets = page.locator('[data-testid="tweet"]').all()[:3]
                    for t in tweets:
                        text = t.inner_text()
                        recent_posts.append(text[:200].replace('\n', ' '))
                except: pass
                
            browser.close()
            return {"bio": bio, "followers": parse_followers(followers_text), "recent_posts": recent_posts, "links": links}
        except Exception as e:
            print(f"Scraping error: {e}")
            if 'browser' in locals():
                try: browser.close()
                except: pass
            return {"bio": "Failed to scrape.", "followers": 0, "recent_posts": [], "links": []}

def scrape_search(platform, query, user_data_dir=None, max_profiles=5):
    if platform != "x.com": return []
    print(f"Scraping Search for '{query}'")
    with sync_playwright() as p:
        try:
            if user_data_dir and os.path.exists(user_data_dir):
                browser = p.chromium.launch_persistent_context(user_data_dir=user_data_dir, headless=True, args=["--disable-blink-features=AutomationControlled", "--enable-unsafe-webgpu", "--ignore-gpu-blocklist", "--enable-features=Vulkan", "--use-angle=swiftshader", "--use-vulkan=swiftshader", "--use-gl=swiftshader"])
                page = browser.pages[0] if browser.pages else browser.new_page()
            else:
                browser = p.chromium.launch(headless=True, args=["--disable-blink-features=AutomationControlled", "--enable-unsafe-webgpu", "--ignore-gpu-blocklist", "--enable-features=Vulkan", "--use-angle=swiftshader", "--use-vulkan=swiftshader", "--use-gl=swiftshader"])
                page = browser.new_page()
                
            encoded_query = query.replace('#', '%23').replace(' ', '%20')
            url = f"https://x.com/search?q={encoded_query}&src=typed_query&f=user"
            page.goto(url, wait_until="domcontentloaded", timeout=30000)
            page.wait_for_selector('[data-testid="UserCell"]', timeout=20000)
            
            usernames = set()
            scrolls = 0
            while len(usernames) < max_profiles and scrolls < 4:
                cells = page.locator('[data-testid="UserCell"]').all()
                for cell in cells:
                    try:
                        href = cell.locator('a[role="link"]').first.get_attribute("href")
                        if href:
                            un = href.strip('/')
                            if un not in usernames and "search" not in un:
                                usernames.add(un)
                    except: pass
                if len(usernames) >= max_profiles: break
                page.mouse.wheel(0, 1500)
                time.sleep(2)
                scrolls += 1
                
            browser.close()
            return list(usernames)[:max_profiles]
        except Exception as e:
            print(f"Search error: {e}")
            if 'browser' in locals():
                try: browser.close()
                except: pass
            return []

def call_gemini_score(profile_data, settings):
    if not GEMINI_API_KEY or GEMINI_API_KEY == "YOUR_NEW_GEMINI_API_KEY":
        return None
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{settings.get('ai_model', 'gemini-2.5-pro')}:generateContent?key={GEMINI_API_KEY}"
    prompt = f"""
    Analyze this creator profile based on criteria:
    Min Followers: {settings.get('min_followers')}
    Max Followers: {settings.get('max_followers')}
    Weights: {json.dumps(settings.get('weights'))}
    
    Profile Data:
    {json.dumps(profile_data, indent=2)}
    
    Return ONLY a valid JSON object matching:
    {{
        "score": (integer 0-100),
        "engagement_score": (integer 0-100, based on recent posts activity),
        "classification": (string "high_match", "low_match", "review"),
        "scoreReasons": [(array of strings)],
        "strengths": [(array of strings)],
        "concerns": [(array of strings)],
        "confidence": (float 0.0-1.0)
    }}
    """
    payload = {"contents": [{"parts": [{"text": prompt}]}], "generationConfig": {"response_mime_type": "application/json"}}
    try:
        resp = requests.post(url, json=payload, headers={'Content-Type': 'application/json'}, timeout=15)
        data = resp.json()
        if "candidates" in data:
            return json.loads(data['candidates'][0]['content']['parts'][0]['text'])
    except Exception as e:
        print(f"Gemini API error: {e}")
    return None

def process_discovery_job(job, leads, jobs, user_data_dir, settings):
    query = job['query']
    platform = job.get('platform', 'x.com')
    
    target_usernames = []
    if " " in query or "#" in query:
        target_usernames = scrape_search(platform, query, user_data_dir, max_profiles=5)
    else:
        un = query.replace("https://", "").replace("/", "").split("?")[0]
        target_usernames = [un]
    
    for un in target_usernames:
        scraped_data = scrape_profile(platform, un, user_data_dir)
        
        # Fast rule filtering
        if scraped_data["followers"] < settings.get('min_followers', 0) and settings.get('min_followers', 0) > 0:
            print(f"Skipping {un}: Only {scraped_data['followers']} followers (Below min).")
            continue
            
        new_lead = {
            "id": f"{platform}_{un}",
            "platform": platform,
            "username": un,
            "profileUrl": f"https://{platform}/{un}",
            "followers": scraped_data["followers"],
            "bio": scraped_data["bio"],
            "links": scraped_data.get("links", []),
            "recent_posts": scraped_data.get("recent_posts", []),
            "status": "New",
            "needs_recalc": True
        }
        
        exists = False
        for i, lead in enumerate(leads):
            if lead['id'] == new_lead['id']:
                leads[i].update({
                    "followers": new_lead["followers"],
                    "bio": new_lead["bio"],
                    "links": new_lead["links"],
                    "recent_posts": new_lead["recent_posts"],
                    "needs_recalc": True
                })
                exists = True
                break
                
        if not exists:
            leads.append(new_lead)
            
        job['profiles_found'] = job.get('profiles_found', 0) + 1
        save_json(LEADS_FILE, leads)
        
    job['status'] = 'completed'
    save_json(JOBS_FILE, jobs)

def process_campaign_job(job, leads, jobs, campaigns, user_data_dir, settings):
    campaign_id = job.get('campaign_id')
    campaign = next((c for c in campaigns if c['id'] == campaign_id), None)
    if not campaign:
        job['status'] = 'failed'
        job['error'] = 'Campaign not found'
        return
        
    print(f"Running Campaign: {campaign['name']}")
    platform = campaign.get('platform', 'x.com')
    
    for term in campaign.get('searchTerms', []):
        usernames = scrape_search(platform, term, user_data_dir, max_profiles=5)
        for un in usernames:
            scraped_data = scrape_profile(platform, un, user_data_dir)
            
            # Campaign specific filters
            if scraped_data["followers"] < campaign.get('min_followers', 0): continue
            if campaign.get('max_followers', 0) > 0 and scraped_data["followers"] > campaign.get('max_followers', 0): continue
            
            new_lead = {
                "id": f"{platform}_{un}",
                "platform": platform,
                "username": un,
                "profileUrl": f"https://{platform}/{un}",
                "followers": scraped_data["followers"],
                "bio": scraped_data["bio"],
                "links": scraped_data.get("links", []),
                "recent_posts": scraped_data.get("recent_posts", []),
                "status": "New",
                "campaign_id": campaign_id,
                "needs_recalc": True
            }
            
            exists = False
            for i, lead in enumerate(leads):
                if lead['id'] == new_lead['id']:
                    leads[i].update({
                        "followers": new_lead["followers"],
                        "bio": new_lead["bio"],
                        "recent_posts": new_lead["recent_posts"],
                        "needs_recalc": True
                    })
                    exists = True
                    break
            if not exists:
                leads.append(new_lead)
            
            campaign['profiles_discovered'] = campaign.get('profiles_discovered', 0) + 1
            save_json(LEADS_FILE, leads)
            save_json(CAMPAIGNS_FILE, campaigns)
            
    job['status'] = 'completed'

def record_history_snapshot(lead, history_data):
    lead_id = lead['id']
    if lead_id not in history_data:
        history_data[lead_id] = []
        
    snapshot = {
        "date": datetime.now().isoformat(),
        "followers": lead.get('followers', 0),
        "score": lead.get('score', 0)
    }
    
    # Check if we already have a snapshot today
    today_str = datetime.now().strftime("%Y-%m-%d")
    if not any(s['date'].startswith(today_str) for s in history_data[lead_id]):
        history_data[lead_id].append(snapshot)
        save_json(HISTORY_FILE, history_data)

def main_loop():
    print("Starting Advanced Discovery Worker Loop...")
    while True:
        jobs = load_json(JOBS_FILE, [])
        settings = load_json(SETTINGS_FILE, {})
        leads = load_json(LEADS_FILE, [])
        profiles = load_json(PROFILES_FILE, [])
        campaigns = load_json(CAMPAIGNS_FILE, [])
        history = load_json(HISTORY_FILE, {})
        watchlist = load_json(WATCHLIST_FILE, [])
        
        acc_id = settings.get("discovery_account_id")
        user_data_dir = next((p.get('user_data_dir') for p in profiles if p['id'] == acc_id), None)
        
        # 1. Process Jobs (Discovery, Campaign)
        for job in jobs:
            if job['status'] == 'queued':
                job['status'] = 'running'
                save_json(JOBS_FILE, jobs)
                
                if job.get('type') == 'campaign':
                    process_campaign_job(job, leads, jobs, campaigns, user_data_dir, settings)
                else:
                    process_discovery_job(job, leads, jobs, user_data_dir, settings)
                
                save_json(JOBS_FILE, jobs)
                
        # 2. Process AI Recalculations & Agency Detection
        for lead in leads:
            if lead.get('needs_recalc', False):
                print(f"Running AI Analysis for {lead['username']}")
                ai_result = call_gemini_score(lead, settings)
                
                if ai_result:
                    lead.update(ai_result)
                    if 'reasons' in lead and 'scoreReasons' not in lead:
                        lead['scoreReasons'] = lead['reasons']
                else:
                    lead['score'] = 50
                    lead['classification'] = "review"
                    lead['scoreReasons'] = ["Fallback score used."]
                
                # Feature 5: Advanced Agency Detection
                agency_data = ai_intelligence.detect_agency(lead.get('bio', ''), lead.get('links', []), GEMINI_API_KEY)
                lead['agency_status'] = agency_data.get('status', 'Unknown')
                lead['agency_probability'] = agency_data.get('agency_probability', 0.0)
                
                lead['needs_recalc'] = False
                lead['aiAnalyzedAt'] = datetime.now().isoformat()
                
                # Snapshot History (Feature 4)
                record_history_snapshot(lead, history)
                
                save_json(LEADS_FILE, leads)
                
                for job in jobs:
                    if job['status'] in ['running', 'completed']:
                        job['ai_analyzed'] = job.get('ai_analyzed', 0) + 1
                save_json(JOBS_FILE, jobs)
                
        # 3. Watchlist Monitoring (Feature 9)
        # Check watchlist periodically (e.g., if last checked > 24 hours ago)
        for item in watchlist:
            last_checked = item.get('last_checked')
            if not last_checked or (datetime.now() - datetime.fromisoformat(last_checked)).days >= 1:
                print(f"Monitoring Watchlist Creator: {item['creator_id']}")
                # Re-scrape
                platform, un = item['creator_id'].split('_', 1)
                scraped_data = scrape_profile(platform, un, user_data_dir)
                
                # Update lead
                for i, lead in enumerate(leads):
                    if lead['id'] == item['creator_id']:
                        leads[i].update({
                            "followers": scraped_data["followers"],
                            "bio": scraped_data["bio"],
                            "needs_recalc": True
                        })
                        record_history_snapshot(leads[i], history)
                        break
                
                item['last_checked'] = datetime.now().isoformat()
                save_json(LEADS_FILE, leads)
                save_json(WATCHLIST_FILE, watchlist)
                
        time.sleep(5)

if __name__ == "__main__":
    main_loop()
