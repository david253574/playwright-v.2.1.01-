import requests
import json

def call_gemini(prompt, api_key, model="gemini-2.5-pro", expect_json=False):
    if not api_key or api_key == "YOUR_NEW_GEMINI_API_KEY":
        return None
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={api_key}"
    payload = {"contents": [{"parts": [{"text": prompt}]}]}
    if expect_json:
        payload["generationConfig"] = {"response_mime_type": "application/json"}
    try:
        resp = requests.post(url, json=payload, headers={'Content-Type': 'application/json'}, timeout=15)
        data = resp.json()
        if "candidates" in data:
            result_str = data['candidates'][0]['content']['parts'][0]['text']
            return json.loads(result_str) if expect_json else result_str
    except Exception as e:
        print(f"Gemini API Error: {e}")
    return None

def generate_search_ideas(query, api_key, model="gemini-2.5-pro"):
    prompt = f"""
    You are an AI Search Builder for a creator discovery bot.
    The user wants to find creators matching: "{query}"
    
    Generate 6 highly effective search terms (keywords, hashtags, or phrases) that would yield good results on Twitter/X to find these types of creators.
    Return ONLY a valid JSON array of strings.
    Example: ["fitness influencer", "#fitnessmodel", "personal trainer"]
    """
    return call_gemini(prompt, api_key, model, expect_json=True)

def detect_agency(bio, links, api_key, model="gemini-2.5-pro"):
    prompt = f"""
    Analyze this creator's bio and links to determine if they are managed by an agency.
    Bio: {bio}
    Links: {links}
    
    Look for keywords like management, agency, bookings, represented by, business inquiries, etc.
    Return ONLY a valid JSON object matching this schema:
    {{
        "agency_probability": (float 0.0-1.0),
        "status": (string "Independent", "Possible Management", or "Likely Managed"),
        "reasons": [(array of strings explaining why)]
    }}
    """
    res = call_gemini(prompt, api_key, model, expect_json=True)
    if not res:
        return {"agency_probability": 0.0, "status": "Unknown", "reasons": ["AI check failed"]}
    return res

def generate_outreach_notes(creator_data, recent_posts, api_key, model="gemini-2.5-pro"):
    prompt = f"""
    You are a Personalization Assistant. Read this creator's profile and their recent posts, and generate outreach research notes to help a human write a highly personalized DM.
    
    Creator Profile: {json.dumps(creator_data)}
    Recent Posts: {json.dumps(recent_posts)}
    
    Return ONLY a valid JSON object:
    {{
        "recent_content_summary": "Summary of what they've been posting lately",
        "mention": ["List of 2-3 specific things to mention in the DM"],
        "avoid": ["List of 1-2 generic or bad things to avoid saying"]
    }}
    """
    return call_gemini(prompt, api_key, model, expect_json=True)

def chat_with_crm(query, creator_context, api_key, model="gemini-2.5-pro"):
    prompt = f"""
    You are an AI Research Assistant inside a Creator CRM.
    The user is asking a question about a specific creator.
    
    Creator Data Context:
    {json.dumps(creator_context, indent=2)}
    
    User Query: "{query}"
    
    Provide a helpful, professional, and concise answer based ONLY on the provided creator context.
    """
    return call_gemini(prompt, api_key, model, expect_json=False)
