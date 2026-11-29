import streamlit as st
import json
import os
import requests
from datetime import datetime
from dotenv import load_dotenv

load_dotenv()
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")

CONVERSATIONS_FILE = "creator_conversations.json"

def load_json(filepath, default_val):
    if os.path.exists(filepath):
        try:
            with open(filepath, "r") as f:
                return json.load(f)
        except:
            return default_val
    return default_val

def save_json(filepath, data):
    with open(filepath, "w") as f:
        json.dump(data, f, indent=4)

def call_gemini_chat(prompt, json_response=False):
    if not GEMINI_API_KEY:
        st.error("GEMINI_API_KEY is not set.")
        return None
        
    url = f"https://generativelanguage.googleapis.com/v1beta/models/gemini-1.5-pro:generateContent?key={GEMINI_API_KEY}"
    
    payload = {
        "contents": [{"parts": [{"text": prompt}]}]
    }
    if json_response:
        payload["generationConfig"] = {"response_mime_type": "application/json"}
    
    try:
        resp = requests.post(url, json=payload, headers={'Content-Type': 'application/json'})
        data = resp.json()
        if "candidates" in data:
            return data['candidates'][0]['content']['parts'][0]['text']
    except Exception as e:
        print(f"Gemini API error: {e}")
        
    return None

def analyze_conversation(conversation, creator_profile):
    prompt = f"""
    Analyze this conversation with a creator lead.
    
    Creator Profile:
    {json.dumps(creator_profile, indent=2)}
    
    Conversation History:
    {json.dumps(conversation.get('messages', []), indent=2)}
    
    Provide a JSON response with:
    - creator_interest_level: (string, e.g., "High", "Medium", "Low", "None") based only on conversation signals
    - common_questions: (list of strings)
    - objections_raised: (list of strings)
    - recommended_response_approach: (string)
    - conversation_summary: (string)
    - suggested_next_action: (string)
    - suggested_notes_update: (string - concise bullet points to append to CRM notes)
    
    Do not make assumptions about whether they will accept/sign, personal characteristics, or private info.
    """
    res = call_gemini_chat(prompt, json_response=True)
    if res:
        try:
            return json.loads(res)
        except:
            return None
    return None

def generate_reply(conversation, creator_profile):
    prompt = f"""
    Draft a personalized partnership outreach or reply message to this creator.
    
    Creator Profile:
    {json.dumps(creator_profile, indent=2)}
    
    Conversation History:
    {json.dumps(conversation.get('messages', []), indent=2)}
    
    Write the exact message body to send. Be concise, professional, and friendly.
    """
    return call_gemini_chat(prompt)

def get_or_create_conversation(creator_id, conversations):
    for conv in conversations:
        if conv.get("creator_id") == creator_id:
            return conv
    new_conv = {
        "conversation_id": f"conv_{int(datetime.now().timestamp())}",
        "creator_id": creator_id,
        "messages": [],
        "ai_summary": {},
        "generated_response_draft": "",
        "timestamp": datetime.now().isoformat(),
        "last_interaction_date": datetime.now().isoformat(),
        "ai_assistance_enabled": True,
        "notes": "",
        "tasks": "",
        "follow_up_reminders": ""
    }
    conversations.append(new_conv)
    return new_conv

def render_inbox(leads_data, update_lead_status_cb):
    st.header(":material/inbox: Creator Partnership Inbox")
    
    conversations = load_json(CONVERSATIONS_FILE, [])
    
    # Sidebar or top selectbox to pick a lead conversation
    lead_options = {lead['id']: f"{lead.get('username', lead['id'])} ({lead.get('status', 'New')})" for lead in leads_data if lead.get('status') not in ['New', 'Review', 'Low Match', 'Do Not Contact', 'Already Managed']}
    
    if not lead_options:
        st.info("No active leads ready for outreach. Change lead statuses to 'Ready For Outreach' or similar to see them here.")
        return
        
    selected_lead_id = st.selectbox("Select Conversation", options=list(lead_options.keys()), format_func=lambda x: lead_options[x])
    
    lead = next((l for l in leads_data if l['id'] == selected_lead_id), None)
    if not lead:
        return
        
    conv = get_or_create_conversation(selected_lead_id, conversations)
    
    col_main, col_sidebar = st.columns([2, 1])
    
    with col_sidebar:
        st.subheader("Creator Profile")
        st.write(f"**Username:** {lead.get('username')}")
        st.write(f"**Platform:** {lead.get('platform')}")
        st.metric("AI Match Score", f"{lead.get('score', 0)}")
        
        st.write("**Profile Analysis:**")
        st.write(f"Followers: {lead.get('followers')}")
        with st.expander("More details"):
            st.write(lead.get('bio'))
            st.write("**Strengths:**", lead.get('strengths', []))
            st.write("**Concerns:**", lead.get('concerns', []))
            
        st.subheader("Conversation Management")
        all_statuses = [
            "New", "Review", "High Match", "Low Match", 
            "Ready For Outreach", "Outreach Sent", "Conversation Started", 
            "Interested", "Call Scheduled", "Negotiation", 
            "Agreement Pending", "Partnered", "Declined", 
            "Do Not Contact", "Already Managed"
        ]
        curr_status = lead.get('status', 'New')
        if curr_status not in all_statuses:
            all_statuses.append(curr_status)
            
        new_status = st.selectbox("Status", all_statuses, index=all_statuses.index(curr_status), key=f"inbox_status_{lead['id']}")
        if new_status != curr_status:
            update_lead_status_cb(lead['id'], new_status)
            st.rerun()
            
        conv['ai_assistance_enabled'] = st.toggle("Enable AI Assistance", value=conv.get('ai_assistance_enabled', True))
        conv['notes'] = st.text_area("Notes", value=conv.get('notes', ''))
        conv['tasks'] = st.text_area("Tasks", value=conv.get('tasks', ''))
        conv['follow_up_reminders'] = st.text_input("Follow-up Reminders", value=conv.get('follow_up_reminders', ''))
        
        if st.button("Save Notes/Tasks"):
            save_json(CONVERSATIONS_FILE, conversations)
            st.success("Saved")
            
        if conv.get('ai_summary'):
            st.subheader("AI Intelligence")
            summary = conv['ai_summary']
            st.write(f"**Interest Level:** {summary.get('creator_interest_level')}")
            st.write(f"**Summary:** {summary.get('conversation_summary')}")
            st.write(f"**Next Action:** {summary.get('suggested_next_action')}")
            with st.expander("Details"):
                st.write("**Common Questions:**", summary.get('common_questions'))
                st.write("**Objections:**", summary.get('objections_raised'))
                st.write("**Recommended Approach:**", summary.get('recommended_response_approach'))
    
    with col_main:
        st.subheader("Message History")
        
        msg_container = st.container(height=400)
        with msg_container:
            if not conv.get('messages'):
                st.info("No messages yet.")
            else:
                for msg in conv['messages']:
                    is_user = msg['role'] == 'creator'
                    with st.chat_message("user" if is_user else "assistant"):
                        st.write(f"**{'Creator' if is_user else 'You'}** ({msg.get('timestamp', '')})")
                        st.write(msg['content'])
        
        st.subheader("Draft Message")
        
        if conv.get('ai_assistance_enabled'):
            if st.button(":material/auto_awesome: Generate AI Reply"):
                with st.spinner("Generating..."):
                    draft = generate_reply(conv, lead)
                    if draft:
                        conv['generated_response_draft'] = draft
                        save_json(CONVERSATIONS_FILE, conversations)
                        st.rerun()
        
        draft_text = st.text_area("Message Content", value=conv.get('generated_response_draft', ''), height=150)
        
        c1, c2, c3 = st.columns([1, 1, 2])
        if c1.button("Send Message", type="primary"):
            if draft_text.strip():
                conv['messages'].append({
                    "role": "crm",
                    "content": draft_text,
                    "timestamp": datetime.now().isoformat()
                })
                conv['generated_response_draft'] = ""
                conv['last_interaction_date'] = datetime.now().isoformat()
                
                if conv.get('ai_assistance_enabled') and len(conv['messages']) > 0:
                    summary = analyze_conversation(conv, lead)
                    if summary:
                        conv['ai_summary'] = summary
                        if summary.get('suggested_notes_update'):
                            conv['notes'] = conv.get('notes', '') + "\n" + summary['suggested_notes_update']
                        
                save_json(CONVERSATIONS_FILE, conversations)
                
                # Auto-update status based on sending first message
                if lead.get('status') == 'Ready For Outreach' and len(conv['messages']) == 1:
                    update_lead_status_cb(lead['id'], 'Outreach Sent')
                
                st.rerun()
                
        if c2.button("Simulate Reply"):
            # For demo purposes, simulate a reply from the creator
            st.info("Simulating reply...")
            conv['messages'].append({
                "role": "creator",
                "content": "Thanks for reaching out! I might be interested. What are the rates?",
                "timestamp": datetime.now().isoformat()
            })
            conv['last_interaction_date'] = datetime.now().isoformat()
            
            if conv.get('ai_assistance_enabled'):
                summary = analyze_conversation(conv, lead)
                if summary:
                    conv['ai_summary'] = summary
                    if summary.get('suggested_notes_update'):
                        conv['notes'] = conv.get('notes', '') + "\n" + summary['suggested_notes_update']
                    
            save_json(CONVERSATIONS_FILE, conversations)
            
            # Auto-update status based on reply
            if lead.get('status') == 'Outreach Sent':
                update_lead_status_cb(lead['id'], 'Conversation Started')
                
            st.rerun()
