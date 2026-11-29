import streamlit as st
import json
import os
import pandas as pd
from datetime import datetime
import ai_intelligence

LEADS_FILE = "creator_leads.json"
JOBS_FILE = "discovery_jobs.json"
SETTINGS_FILE = "leads_settings.json"
CONVERSATIONS_FILE = "conversations.json"
PROFILES_FILE = "profiles.json"
CAMPAIGNS_FILE = "campaigns.json"
HISTORY_FILE = "creator_history.json"
WATCHLIST_FILE = "watchlist.json"

PIPELINE_STATUSES = [
    "Review", "Shortlisted", 
    "Ready For Outreach", "Outreach Sent", "Conversation Started", 
    "Interested", "Call Scheduled", "Negotiation", 
    "Agreement Pending", "Partnered", "Declined"
]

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

def render_lead_card(lead, leads_data, history_data, conversations_data, watchlist_data, col_obj=st):
    lead_id = lead['id']
    username = lead.get('username', 'Unknown')
    score = lead.get('score', 0)
    
    with col_obj.expander(f"@{username} | Score: {score} | F: {lead.get('followers', 0)}"):
        t_prof, t_ai, t_inbox, t_assist = st.tabs(["Profile & CRM", "AI Analysis", "Inbox", "AI Assistant"])
        
        with t_prof:
            st.markdown(f"**Bio:** {lead.get('bio', '')}")
            st.markdown(f"[Open Public Profile]({lead.get('profileUrl', '#')})")
            
            c_stat, c_act = st.columns(2)
            current_stat = lead.get('status', 'Review')
            if current_stat not in PIPELINE_STATUSES: current_stat = 'Review'
            stat_idx = PIPELINE_STATUSES.index(current_stat)
            
            # Kanban pseudo-buttons
            if stat_idx > 0:
                if c_stat.button(":material/arrow_back_ios: Move Back", key=f"kb_b_{lead_id}"):
                    lead['status'] = PIPELINE_STATUSES[stat_idx-1]
                    save_json(LEADS_FILE, leads_data)
                    st.rerun()
            if stat_idx < len(PIPELINE_STATUSES) - 1:
                if c_act.button("Move Next :material/arrow_forward_ios:", key=f"kb_n_{lead_id}"):
                    lead['status'] = PIPELINE_STATUSES[stat_idx+1]
                    save_json(LEADS_FILE, leads_data)
                    st.rerun()
                    
            st.write(f"**Current Status:** {lead.get('status', 'Review')}")
            
            # Watchlist toggle
            is_watched = any(w['creator_id'] == lead_id for w in watchlist_data)
            if st.checkbox("Watch Creator (Monitor Growth)", value=is_watched, key=f"watch_{lead_id}"):
                if not is_watched:
                    watchlist_data.append({"creator_id": lead_id, "last_checked": ""})
                    save_json(WATCHLIST_FILE, watchlist_data)
            else:
                if is_watched:
                    watchlist_data[:] = [w for w in watchlist_data if w['creator_id'] != lead_id]
                    save_json(WATCHLIST_FILE, watchlist_data)
                    
            # Growth Chart
            if lead_id in history_data and len(history_data[lead_id]) > 0:
                st.write("**Growth Trend:**")
                df_hist = pd.DataFrame(history_data[lead_id])
                df_hist['date'] = pd.to_datetime(df_hist['date']).dt.date
                df_hist = df_hist.set_index('date')
                st.line_chart(df_hist['followers'])

        with t_ai:
            st.subheader("AI Lead Analysis")
            st.metric("Match Score", f"{score}/100")
            ag_prob = lead.get('agency_probability', 0.0)
            st.progress(ag_prob, text=f"Agency Probability: {int(ag_prob*100)}% ({lead.get('agency_status', 'Unknown')})")
            
            st.write("**Positive Signals:**")
            if lead.get('strengths'):
                st.markdown(" ".join([f"<span style='background:#064e3b;color:#34d399;padding:4px 10px;border-radius:12px;font-size:0.8rem;margin-right:5px;display:inline-flex;align-items:center;gap:4px;'><span class='material-symbols-rounded' style='font-size:1rem;'>check_circle</span> {s}</span>" for s in lead.get('strengths')]), unsafe_allow_html=True)
            st.write("**Concerns:**")
            if lead.get('concerns'):
                st.markdown(" ".join([f"<span style='background:#7f1d1d;color:#f87171;padding:4px 10px;border-radius:12px;font-size:0.8rem;margin-right:5px;display:inline-flex;align-items:center;gap:4px;'><span class='material-symbols-rounded' style='font-size:1rem;'>warning</span> {c}</span>" for c in lead.get('concerns')]), unsafe_allow_html=True)
            
        with t_inbox:
            st.write("Partnership Inbox UI goes here (simplified for space)")
            # (In a real app we'd inject the inbox logic from earlier here)
            
        with t_assist:
            st.subheader("AI Research & Prep Assistant")
            if st.button("Generate Outreach Prep Notes", key=f"prep_{lead_id}"):
                with st.spinner("Analyzing recent posts..."):
                    notes = ai_intelligence.generate_outreach_notes(lead, lead.get('recent_posts', []), os.getenv("GEMINI_API_KEY"))
                    if notes:
                        st.write(f"**Recent Content:** {notes.get('recent_content_summary')}")
                        st.write("**Mention:**")
                        for m in notes.get('mention', []): st.write(f"- {m}")
                        st.write("**Avoid:**")
                        for a in notes.get('avoid', []): st.write(f"- {a}")
                        
            st.write("---")
            q = st.text_input("Ask a question about this creator:", key=f"q_{lead_id}")
            if st.button("Ask", key=f"ask_{lead_id}"):
                ans = ai_intelligence.chat_with_crm(q, lead, os.getenv("GEMINI_API_KEY"))
                st.info(ans)

def render_leads_dashboard():
    st.header(":material/search: AI Creator Intelligence CRM")
    
    leads_data = load_json(LEADS_FILE, [])
    jobs_data = load_json(JOBS_FILE, [])
    conversations_data = load_json(CONVERSATIONS_FILE, {})
    profiles_data = load_json(PROFILES_FILE, [])
    campaigns_data = load_json(CAMPAIGNS_FILE, [])
    history_data = load_json(HISTORY_FILE, {})
    watchlist_data = load_json(WATCHLIST_FILE, [])
    settings = load_json(SETTINGS_FILE, {"min_followers": 5000, "max_followers": 1000000})
    
    t_board, t_queue, t_camp, t_watch, t_analytics, t_settings = st.tabs([
        "Pipeline Board", "Review Queue", "Campaigns", "Watchlist", "Analytics", "Settings"
    ])
    
    with t_board:
        st.subheader("CRM Pipeline")
        # Multi-column Kanban
        cols = st.columns(len(PIPELINE_STATUSES[1:5])) # Showing 4 active stages for UI space
        stages_to_show = PIPELINE_STATUSES[1:5] # Shortlisted, Ready, Sent, Conv Started
        
        for idx, stage in enumerate(stages_to_show):
            with cols[idx]:
                st.markdown(f"### {stage}")
                stage_leads = [l for l in leads_data if l.get('status') == stage]
                st.write(f"{len(stage_leads)} leads")
                for l in stage_leads:
                    render_lead_card(l, leads_data, history_data, conversations_data, watchlist_data, cols[idx])
                    
    with t_queue:
        st.subheader("Manual Review Queue")
        st.write("Quickly approve or reject new qualified leads discovered by campaigns.")
        new_leads = [l for l in leads_data if l.get('status', 'New') in ['New', 'Review']]
        st.write(f"**{len(new_leads)} Leads pending review.**")
        
        for l in new_leads[:10]: # Batch of 10
            c1, c2 = st.columns([0.8, 0.2])
            with c1:
                render_lead_card(l, leads_data, history_data, conversations_data, watchlist_data, c1)
            with c2:
                if st.button(":material/thumb_up: Approve", key=f"app_{l['id']}"):
                    l['status'] = "Shortlisted"
                    save_json(LEADS_FILE, leads_data)
                    st.rerun()
                if st.button(":material/thumb_down: Reject", key=f"rej_{l['id']}"):
                    l['status'] = "Declined"
                    save_json(LEADS_FILE, leads_data)
                    st.rerun()

    with t_camp:
        st.subheader("Discovery Campaigns")
        with st.expander("Create New Campaign"):
            c_name = st.text_input("Campaign Name")
            c_plat = st.selectbox("Platform", ["x.com"])
            
            st.write("AI Search Builder")
            s_idea = st.text_input("Describe who you want to find (e.g. 'Fitness creators in UK')")
            if st.button("Generate Keywords"):
                ideas = ai_intelligence.generate_search_ideas(s_idea, os.getenv("GEMINI_API_KEY"))
                if ideas: st.session_state['gen_keywords'] = "\n".join(ideas)
                
            c_terms = st.text_area("Search Terms (one per line)", value=st.session_state.get('gen_keywords', ''))
            
            if st.button("Save & Start Campaign"):
                new_camp = {
                    "id": f"camp_{datetime.now().strftime('%Y%m%d%H%M%S')}",
                    "name": c_name,
                    "platform": c_plat,
                    "searchTerms": [t.strip() for t in c_terms.split('\n') if t.strip()],
                    "min_followers": settings.get("min_followers", 5000),
                    "max_followers": settings.get("max_followers", 100000),
                    "status": "Active",
                    "profiles_discovered": 0
                }
                campaigns_data.append(new_camp)
                save_json(CAMPAIGNS_FILE, campaigns_data)
                
                # Queue a job
                jobs_data.append({
                    "id": f"job_{datetime.now().strftime('%Y%m%d%H%M%S')}",
                    "type": "campaign",
                    "campaign_id": new_camp['id'],
                    "status": "queued",
                    "query": "",
                    "platform": c_plat
                })
                save_json(JOBS_FILE, jobs_data)
                st.success("Campaign created and job queued!")
                st.rerun()
                
        st.write("### Active Campaigns")
        for c in campaigns_data:
            st.write(f"**{c['name']}** | Discovered: {c.get('profiles_discovered', 0)} | Status: {c['status']}")
            
    with t_watch:
        st.subheader("Creator Watchlist")
        if not watchlist_data:
            st.info("No creators on watchlist. Add them from the profile card.")
        for w in watchlist_data:
            lead = next((l for l in leads_data if l['id'] == w['creator_id']), None)
            if lead:
                st.write(f"**@{lead.get('username')}** - Last Checked: {w.get('last_checked', 'Never')}")
                if w['creator_id'] in history_data:
                    df_h = pd.DataFrame(history_data[w['creator_id']])
                    if not df_h.empty:
                        df_h['date'] = pd.to_datetime(df_h['date']).dt.date
                        df_h = df_h.set_index('date')
                        st.line_chart(df_h['followers'])
                st.divider()

    with t_analytics:
        st.subheader("Discovery Analytics")
        if leads_data:
            df = pd.DataFrame(leads_data)
            c1, c2, c3 = st.columns(3)
            c1.metric("Total Scanned", len(df))
            c2.metric("High Match", len(df[df.get('classification') == 'high_match']))
            c3.metric("Contacted", len(df[df.get('status').isin(['Outreach Sent', 'Conversation Started'])]))
            
            st.write("Pipeline Funnel")
            status_counts = df['status'].value_counts()
            st.bar_chart(status_counts)
        else:
            st.info("Not enough data for analytics.")
            
    with t_settings:
        st.header("Settings")
        
        st.subheader("Discovery Account Selector")
        st.write("Select which of your saved Chrome sessions the background discovery worker should use.")
        profile_options = {p['id']: p for p in profiles_data}
        if profile_options:
            selected_acc_id = st.selectbox(
                "Playwright Discovery Account", 
                [""] + list(profile_options.keys()), 
                index=list(profile_options.keys()).index(settings.get("discovery_account_id")) + 1 if settings.get("discovery_account_id") in profile_options else 0
            )
        else:
            st.warning("No profiles found in profiles.json.")
            selected_acc_id = ""
        
        st.write("---")
        st.subheader("Scoring Weights")
        s_min_f = st.number_input("Minimum Followers", value=settings.get("min_followers", 5000))
        s_max_f = st.number_input("Maximum Followers", value=settings.get("max_followers", 1000000))
        
        if 'weights' not in settings: settings['weights'] = {"Audience Fit": 25, "Activity": 20, "Profile Completeness": 15}
        w_aud = st.slider("Audience Fit", 0, 100, settings["weights"].get("Audience Fit", 25))
        w_act = st.slider("Activity", 0, 100, settings["weights"].get("Activity", 20))
        w_prof = st.slider("Profile Completeness", 0, 100, settings["weights"].get("Profile Completeness", 15))
        
        if st.button("Save Settings"):
            settings["min_followers"] = s_min_f
            settings["max_followers"] = s_max_f
            settings["discovery_account_id"] = selected_acc_id
            settings["weights"]["Audience Fit"] = w_aud
            settings["weights"]["Activity"] = w_act
            settings["weights"]["Profile Completeness"] = w_prof
            save_json(SETTINGS_FILE, settings)
            st.success("Settings saved!")
