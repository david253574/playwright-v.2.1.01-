"""
threads_ui.py
-------------
Dedicated Streamlit UI dashboard for Meta Threads Stealth Automation.
Provides full control over:
1. Publishing Threads with Biometric Typing and Media Attachment
2. Scheduled Posts Queue (NSFW Text Vault + Photo Vault Integration)
3. NSFW Text Vault Management (threads_nsfw_vault.json)
4. Photo Vault Management (threads_image_vault populated from /home/david/Desktop/amyphotos)
5. Message Requests Inspection & Organic Auto-Replies
6. Profile Editing (Avatar upload & Bio update)
7. Meta SSO Token & Session Credentials
8. Anti-Bot Stealth Diagnostics & Hardware Coherence
"""

import asyncio
import json
import logging
import os
import re
import subprocess
import sys
from datetime import datetime, timedelta
from typing import Dict, Any, Optional, List

import streamlit as st

# Ensure root workspace and threads_engine are in path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from threads_engine.config import ThreadsEngineConfig, MetaTokens
from threads_engine.client import ThreadsClient
from threads_engine.browser.hardware_profile import HardwareProfileManager
from threads_engine.session import get_profile_manager
import threads_scheduler
import threads_profile_vault

logger = logging.getLogger("threads_ui")
TOKENS_FILE = "threads_engine/storage/tokens_default.json"


def run_async(coro):
    """Executes an asynchronous coroutine inside Streamlit's synchronous runtime."""
    loop = asyncio.new_event_loop()
    asyncio.set_event_loop(loop)
    try:
        return loop.run_until_complete(coro)
    finally:
        loop.close()


def load_meta_tokens(username: Optional[str] = None) -> Dict[str, Any]:
    """Loads saved Meta tokens for the given account or active profile."""
    mgr = get_profile_manager()
    if username:
        prof = mgr.get_profile(username)
        if prof:
            return prof
    return mgr.get_active_profile()


def save_meta_tokens(data: Dict[str, Any], make_active: bool = False):
    """Persists Meta tokens to the profile registry and syncs defaults."""
    mgr = get_profile_manager()
    mgr.save_profile(data, make_active=make_active)


def get_token_object(token_dict: Dict[str, Any]) -> MetaTokens:
    extra = {}
    if token_dict.get("rur"):
        extra["rur"] = token_dict["rur"]
    return MetaTokens(
        sessionid=token_dict.get("sessionid", ""),
        csrftoken=token_dict.get("csrftoken", ""),
        ds_user_id=token_dict.get("ds_user_id") or token_dict.get("account_id"),
        ig_did=token_dict.get("ig_did"),
        mid=token_dict.get("mid"),
        ps_l=token_dict.get("ps_l", "1"),
        ps_n=token_dict.get("ps_n", "1"),
        extra=extra,
    )


def format_countdown(iso_str: str) -> str:
    """Returns human-readable countdown to scheduled execution."""
    try:
        dt = datetime.fromisoformat(iso_str)
        now = datetime.now()
        diff = dt - now
        total_seconds = int(diff.total_seconds())
        if total_seconds <= 0:
            return "Due Now / Executing"
        # Round up seconds to nearest minute so 44m59s displays as In 45m
        rounded_total_mins = max(1, (total_seconds + 30) // 60)
        hours = rounded_total_mins // 60
        minutes = rounded_total_mins % 60
        if hours > 0:
            return f"In {hours}h {minutes}m"
        return f"In {minutes}m"
    except Exception:
        return iso_str


def render_threads_dashboard():
    """Renders the complete Meta Threads automation workspace."""
    st.header("Meta Threads Automation Hub")
    st.caption("Stealth automation pipeline with NSFW Text Vault, Amy Photo Vault, Scheduled Publishing, and Biometric Kinetics.")

    profile_mgr = get_profile_manager()
    all_profiles = profile_mgr.list_profiles()
    active_profile_username = profile_mgr.get_active_profile_username()

    # Session state active profile tracking
    if "threads_active_username" not in st.session_state or st.session_state["threads_active_username"] not in all_profiles:
        st.session_state["threads_active_username"] = active_profile_username

    current_username = st.session_state["threads_active_username"]
    tokens_data = all_profiles.get(current_username, profile_mgr.get_active_profile())
    account_id = tokens_data.get("account_id") or tokens_data.get("ds_user_id", "74921575759")

    # Vault stats
    nsfw_vault = threads_scheduler.load_nsfw_vault()
    photo_vault = threads_scheduler.get_photo_vault_images()
    avatar_vault = threads_profile_vault.get_avatar_images()
    scheduled_queue = threads_scheduler.load_scheduled_queue()

    # Top Profile Switcher & Add Profile Bar
    prof_bar_col1, prof_bar_col2 = st.columns([0.65, 0.35])
    with prof_bar_col1:
        prof_options = list(all_profiles.keys())
        selected_prof = st.selectbox(
            "Active Threads Account Profile",
            options=prof_options,
            index=prof_options.index(current_username) if current_username in prof_options else 0,
            key="threads_account_selector",
            help="Switch between different Meta Threads accounts. Each account maintains its own isolated session and browser cookies."
        )
        if selected_prof != current_username:
            st.session_state["threads_active_username"] = selected_prof
            profile_mgr.set_active_profile(selected_prof)
            st.rerun()

    with prof_bar_col2:
        st.markdown("<div style='height: 28px;'></div>", unsafe_allow_html=True)
        with st.popover("+ Add New Account Profile", use_container_width=True):
            st.write("#### Add New Threads Account")
            st.caption("Enter credentials to register an isolated Threads profile.")
            new_u = st.text_input("Username (without @)", placeholder="e.g. amy_ande002", key="top_new_u")
            new_uid = st.text_input("User ID / ds_user_id (Optional)", placeholder="e.g. 74921575759", key="top_new_uid")
            new_sess = st.text_input("sessionid", type="password", placeholder="Meta sessionid cookie", key="top_new_sess")
            new_csrf = st.text_input("csrftoken", placeholder="Meta csrftoken cookie", key="top_new_csrf")
            
            with st.expander("Device Tokens (Recommended)", expanded=False):
                new_ig_did = st.text_input("ig_did", key="top_new_ig_did")
                new_mid = st.text_input("mid", key="top_new_mid")
                new_ps_l = st.text_input("ps_l", value="1", key="top_new_ps_l")
                new_ps_n = st.text_input("ps_n", value="1", key="top_new_ps_n")

            with st.expander("Avatar Vault & Spicy Bio Setup (Optional)", expanded=False):
                st.caption("Pre-assign an avatar from amy pfp vault and generate a flirty Ollama bio.")
                c_tva1, c_tva2 = st.columns(2)
                if c_tva1.button("Deal Avatar & Bio", key="top_new_deal_btn"):
                    dealt_top = threads_profile_vault.deal_full_profile()
                    st.session_state["top_new_avatar"] = dealt_top["avatar"]
                    st.session_state["top_new_bio"] = dealt_top["bio"]
                    st.rerun()

                sel_top_av = st.session_state.get("top_new_avatar")
                if sel_top_av:
                    st.caption(f"Avatar: {os.path.basename(sel_top_av)}")
                sel_top_b = st.session_state.get("top_new_bio")
                if sel_top_b:
                    st.caption(f"Bio: {sel_top_b}")

            if st.button("Create & Switch", type="primary", use_container_width=True, key="top_btn_create_prof"):
                clean_u = new_u.strip().lstrip("@")
                if not clean_u:
                    st.error("Please enter a username.")
                elif not new_sess.strip():
                    st.error("sessionid is required.")
                else:
                    prof_dict = {
                        "username": clean_u,
                        "account_id": new_uid.strip() or clean_u,
                        "sessionid": new_sess.strip(),
                        "csrftoken": new_csrf.strip(),
                        "ds_user_id": new_uid.strip(),
                        "ig_did": new_ig_did.strip(),
                        "mid": new_mid.strip(),
                        "ps_l": new_ps_l.strip() or "1",
                        "ps_n": new_ps_n.strip() or "1",
                    }
                    if st.session_state.get("top_new_avatar"):
                        st.session_state["pending_threads_avatar"] = st.session_state["top_new_avatar"]
                    if st.session_state.get("top_new_bio"):
                        st.session_state["pending_threads_bio"] = st.session_state["top_new_bio"]

                    profile_mgr.save_profile(prof_dict, make_active=True)
                    st.session_state["threads_active_username"] = clean_u
                    st.success(f"Profile @{clean_u} created and activated!")
                    st.rerun()

    # Top Status Bar
    col_s1, col_s2, col_s3, col_s4, col_s5 = st.columns(5)
    col_s1.metric("Active Profile", f"@{current_username}", f"{len(all_profiles)} Total Accounts")
    col_s2.metric("NSFW Text Vault", f"{len(nsfw_vault)} Drafts")
    col_s3.metric("Photo Vault", f"{len(photo_vault)} Photos")
    col_s4.metric("Avatar Vault", f"{len(avatar_vault)} Avatars")
    col_s5.metric("Scheduled Queue", f"{len(scheduled_queue)} Pending")

    st.divider()

    # Main Navigation Tabs
    tab_publish, tab_schedule, tab_text_vault, tab_photo_vault, tab_messages, tab_profile, tab_session, tab_health, tab_stealth = st.tabs([
        "Create Post",
        "Scheduled Posts",
        "NSFW Text Vault",
        "Photo Vault",
        "Message Requests",
        "Edit Profile",
        "Session & Tokens",
        "Account Health & Flags",
        "Stealth Diagnostics",
    ])

    # =========================================================================
    # TAB 1: CREATE POST (COMPOSER)
    # =========================================================================
    with tab_publish:
        st.subheader("Create & Publish Thread")
        st.write("Publish posts manually or deal instantly from the **NSFW Text Vault** and **Photo Vault**.")

        # Consume any pending composer updates BEFORE widget instantiation
        if "pending_composer_text" in st.session_state:
            st.session_state["threads_composer_input"] = st.session_state.pop("pending_composer_text")
            st.session_state["threads_composer_text"] = st.session_state["threads_composer_input"]

        if "pending_threads_topic" in st.session_state:
            st.session_state["threads_topic"] = st.session_state.pop("pending_threads_topic")

        # Vault Deal Toolbar
        col_deal1, col_deal2, col_deal3, col_deal4 = st.columns([0.35, 0.22, 0.22, 0.21])
        if col_deal1.button("Deal from Vaults (Text + Photo)", use_container_width=True, help="Randomly picks one draft from NSFW Text Vault and one photo from Photo Vault"):
            picked_text = threads_scheduler.get_random_nsfw_text() or ""
            picked_photo = threads_scheduler.get_random_photo()
            st.session_state["threads_composer_input"] = picked_text
            st.session_state["threads_composer_text"] = picked_text
            st.session_state["threads_composer_photo"] = picked_photo
            st.rerun()

        if col_deal2.button("Re-deal Photo", use_container_width=True, help="Swaps only the photo"):
            st.session_state["threads_composer_photo"] = threads_scheduler.get_random_photo()
            st.rerun()

        if col_deal3.button("Re-deal Text", use_container_width=True, help="Swaps only the text"):
            picked_text = threads_scheduler.get_random_nsfw_text() or ""
            st.session_state["threads_composer_input"] = picked_text
            st.session_state["threads_composer_text"] = picked_text
            st.rerun()

        if col_deal4.button("Clear", use_container_width=True, help="Clears loaded vault items"):
            st.session_state["threads_composer_input"] = ""
            st.session_state["threads_composer_text"] = ""
            st.session_state["threads_composer_photo"] = None
            st.rerun()

        col_p1, col_p2 = st.columns([0.65, 0.35])

        with col_p1:
            if "threads_composer_input" not in st.session_state:
                st.session_state["threads_composer_input"] = st.session_state.get("threads_composer_text", "")

            thread_text = st.text_area(
                "Thread Content",
                placeholder="What's new? Share insights, questions, or spicy drafts...",
                height=140,
                max_chars=500,
                key="threads_composer_input",
            )
            # Sync edits back to session state
            st.session_state["threads_composer_text"] = thread_text

            col_t1, col_t2 = st.columns(2)
            if "threads_topic" not in st.session_state:
                st.session_state["threads_topic"] = "datingthreads"

            topic_tag = col_t1.text_input(
                "Community or Topic Target",
                placeholder="e.g. datingthreads",
                key="threads_topic",
                help="When set, Threads attaches this community tag and publishes directly into the community feed instead of main feed."
            )

            c_comm1, c_comm2 = col_t1.columns([0.65, 0.35])
            if c_comm1.button("Join Dating Threads (3.4M)", use_container_width=True, help="Navigates to https://www.threads.com/search?exact_match=false&q=datingthreads&serp_type=tags and joins the community"):
                with st.spinner("Joining Dating Threads Community..."):
                    async def _do_join():
                        client = ThreadsClient()
                        try:
                            tokens_obj = get_token_object(tokens_data)
                            await client.start(account_id=account_id, tokens=tokens_obj, headless=True)
                            return await client.join_community("datingthreads")
                        finally:
                            await client.close()
                    ok = run_async(_do_join())
                    if ok:
                        st.success("Successfully joined Dating Threads Community!")

            if c_comm2.button("Preset: datingthreads", use_container_width=True):
                st.session_state["pending_threads_topic"] = "datingthreads"
                st.rerun()

            media_upload = col_t2.file_uploader("Attach Custom Image / Video (Optional)", type=["jpg", "png", "webp", "mp4"], key="threads_media")

            # Display selected photo preview if dealt from vault
            selected_vault_photo = st.session_state.get("threads_composer_photo")
            if selected_vault_photo and os.path.exists(selected_vault_photo) and not media_upload:
                st.info(f"**Attached from Photo Vault:** `{os.path.basename(selected_vault_photo)}`")

            col_act1, col_act2 = st.columns(2)
            btn_publish = col_act1.button("Publish Thread Now", type="primary", use_container_width=True)

            with col_act2.popover("Quick Schedule"):
                st.write("**Schedule this exact post**")
                all_prof_names = list(all_profiles.keys())
                target_qp_account = st.selectbox(
                    "Target Account",
                    options=all_prof_names,
                    index=all_prof_names.index(current_username) if current_username in all_prof_names else 0,
                    key="qp_target_acc"
                )
                quick_date = st.date_input("Date", value=datetime.now().date(), key="qp_date")
                quick_time = st.time_input("Time", value=(datetime.now() + timedelta(minutes=30)).time(), key="qp_time")
                if st.button("Confirm Schedule", type="primary", use_container_width=True, key="btn_confirm_quick"):
                    target_dt = datetime.combine(quick_date, quick_time)
                    chosen_media = None
                    if media_upload:
                        temp_path = f"threads_engine/storage/{media_upload.name}"
                        with open(temp_path, "wb") as f:
                            f.write(media_upload.getbuffer())
                        chosen_media = os.path.abspath(temp_path)
                    elif selected_vault_photo:
                        chosen_media = selected_vault_photo

                    acc_info = all_profiles.get(target_qp_account, {})
                    target_acc_id = acc_info.get("account_id") or acc_info.get("ds_user_id") or target_qp_account

                    threads_scheduler.schedule_thread_post(
                        scheduled_datetime=target_dt.isoformat(),
                        text=thread_text,
                        media_file=chosen_media,
                        topic=topic_tag if topic_tag else None,
                        account_id=target_acc_id,
                        username=target_qp_account,
                    )
                    st.success(f"Post queued for @{target_qp_account} at {target_dt.strftime('%b %d, %H:%M')}!")
                    st.rerun()

            if btn_publish:
                if not thread_text.strip() and not media_upload and not selected_vault_photo:
                    st.error("Please enter thread text or attach a photo before publishing.")
                else:
                    with st.spinner("Publishing thread with organic human biometrics..."):
                        media_files = []
                        if media_upload:
                            temp_path = f"threads_engine/storage/{media_upload.name}"
                            with open(temp_path, "wb") as f:
                                f.write(media_upload.getbuffer())
                            media_files.append(os.path.abspath(temp_path))
                        elif selected_vault_photo and os.path.exists(selected_vault_photo):
                            media_files.append(os.path.abspath(selected_vault_photo))

                        async def _do_post():
                            client = ThreadsClient()
                            try:
                                tokens_obj = get_token_object(tokens_data)
                                await client.start(account_id=account_id, tokens=tokens_obj, headless=True)

                                # Ensure account has joined the target community
                                effective_topic = topic_tag.strip() if topic_tag else "datingthreads"
                                if effective_topic:
                                    try:
                                        await client.join_community(effective_topic)
                                    except Exception as e:
                                        logger.warning("Community join check warning: %s", e)

                                await client.navigate_to_threads()
                                success = await client.post(
                                    text=thread_text,
                                    topic=effective_topic if effective_topic else None,
                                    media_files=media_files if media_files else None,
                                )
                                # Screenshot confirmation
                                await client.page.screenshot(path="threads_engine/storage/last_post_result.png")
                                return success
                            finally:
                                await client.close()

                        try:
                            res = run_async(_do_post())
                            if res:
                                st.success("Thread published successfully!")
                                st.rerun()
                            else:
                                st.warning("Thread publication submitted. Verify on your profile.")
                        except Exception as e:
                            st.error(f"Publication failed: {e}")

        with col_p2:
            st.write("**Attached Photo / Live Screen**")
            # If a vault photo is selected, show it
            if selected_vault_photo and os.path.exists(selected_vault_photo) and not media_upload:
                st.image(selected_vault_photo, caption=f"Photo Vault: {os.path.basename(selected_vault_photo)}", use_container_width=True)
            else:
                post_screen = "threads_engine/storage/composer_modal_live.png"
                if os.path.exists("threads_engine/storage/last_post_result.png"):
                    post_screen = "threads_engine/storage/last_post_result.png"
                if os.path.exists(post_screen):
                    st.image(post_screen, caption="Live Browser Screen", use_container_width=True)
                else:
                    st.info("No screenshot captured yet.")

    # =========================================================================
    # TAB 2: SCHEDULED POSTS
    # =========================================================================
    with tab_schedule:
        st.subheader("Scheduled Threads & Vault Dispatcher")
        st.write("Schedule upcoming Threads posts. Each post automatically pulls its text from the **NSFW Text Vault** and its photo from the **Photo Vault**.")

        # Background worker daemon health banner
        is_worker_running = False
        try:
            my_pid = str(os.getpid())
            if os.name == "nt":
                res = subprocess.run(
                    ["powershell", "-NoProfile", "-Command", "Get-CimInstance Win32_Process | Where-Object { $_.CommandLine -like '*background_worker.py*' } | Select-Object -ExpandProperty ProcessId"],
                    capture_output=True, text=True, timeout=3
                )
                pids = [p.strip() for p in res.stdout.strip().split() if p.strip() and p.strip() != my_pid]
                if pids:
                    is_worker_running = True
            else:
                res = subprocess.run(["pgrep", "-f", "python.*background_worker"], capture_output=True, text=True, timeout=3)
                pids = [p.strip() for p in res.stdout.strip().split() if p.strip() and p.strip() != my_pid]
                if pids:
                    is_worker_running = True
        except Exception:
            pass

        if is_worker_running:
            col_w_stat, col_w_act = st.columns([0.75, 0.25])
            col_w_stat.success("● Background Dispatcher Daemon is Active: Scheduled posts will be published automatically when due.")
            if col_w_act.button("Stop Daemon", key="btn_stop_daemon_sch", type="secondary", use_container_width=True):
                if os.name == "nt":
                    stop_script = os.path.join(os.path.dirname(os.path.abspath(__file__)), "stop_worker.bat")
                    subprocess.run(["cmd.exe", "/c", stop_script], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                else:
                    stop_script = os.path.join(os.path.dirname(os.path.abspath(__file__)), "stop_worker.sh")
                    subprocess.run(["bash", stop_script], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                st.toast("Background worker stopped!")
                st.rerun()
        else:
            col_w_stat, col_w_act = st.columns([0.75, 0.25])
            col_w_stat.warning("○ Background Dispatcher is Offline: Posts will not fire automatically unless the worker daemon is running.")
            if col_w_act.button("Start Daemon", key="btn_start_daemon_sch", type="primary", use_container_width=True):
                if os.name == "nt":
                    worker_script = os.path.join(os.path.dirname(os.path.abspath(__file__)), "start_worker.bat")
                    subprocess.Popen(["cmd.exe", "/c", worker_script], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                else:
                    worker_script = os.path.join(os.path.dirname(os.path.abspath(__file__)), "start_worker.sh")
                    subprocess.Popen(["bash", worker_script], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                st.toast("Background worker started!")
                st.rerun()

        col_sch_create, col_sch_queue = st.columns([0.48, 0.52])

        with col_sch_create:
            st.write("### Schedule New Post(s)")

            schedule_mode = st.radio(
                "Scheduling Strategy",
                ["Single Scheduled Post (NSFW Vault + Photo Vault)", "Recurring Campaign (Multiple Waves Spaced on Interval)"],
                index=0,
                key="sch_mode_select",
            )

            col_sd1, col_sd2, col_sd3 = st.columns([0.33, 0.33, 0.34])
            sch_date = col_sd1.date_input("Start Date", value=datetime.now().date(), key="sch_start_date")
            sch_time = col_sd2.time_input("Start Time", value=(datetime.now() + timedelta(minutes=15)).time(), key="sch_start_time")
            sch_single_acc = col_sd3.selectbox(
                "Target Account",
                options=list(all_profiles.keys()),
                index=list(all_profiles.keys()).index(current_username) if current_username in all_profiles else 0,
                key="sch_single_acc"
            )

            # Consume any pending scheduled topic updates BEFORE widget instantiation
            if "pending_sch_topic" in st.session_state:
                st.session_state["sch_topic_input"] = st.session_state.pop("pending_sch_topic")

            if "sch_topic_input" not in st.session_state:
                st.session_state["sch_topic_input"] = "datingthreads"

            sch_topic = st.text_input(
                "Community or Topic Target",
                placeholder="e.g. datingthreads",
                key="sch_topic_input",
                help="Scheduled posts will be tagged and published directly into this community feed."
            )
            c_sct1, c_sct2 = st.columns([0.5, 0.5])
            if c_sct1.button("Target: datingthreads (3.4M)", key="btn_sch_preset_dt"):
                st.session_state["pending_sch_topic"] = "datingthreads"
                st.rerun()
            if c_sct2.button("Clear Target", key="btn_sch_clear_dt"):
                st.session_state["pending_sch_topic"] = ""
                st.rerun()

            if schedule_mode == "Single Scheduled Post (NSFW Vault + Photo Vault)":
                st.write("#### Content Selection")
                col_sel_text, col_sel_photo = st.columns(2)

                text_source = col_sel_text.radio("Text Source", ["Auto-Draw from NSFW Text Vault", "Custom Text"], key="sch_text_src")
                custom_sch_text = ""
                if text_source == "Custom Text":
                    custom_sch_text = col_sel_text.text_area("Custom Post Text", height=90, key="sch_custom_text")
                else:
                    col_sel_text.caption(f"Randomly selected from {len(nsfw_vault)} drafts in NSFW Vault.")

                photo_source = col_sel_photo.radio("Photo Source", ["Auto-Draw from Photo Vault", "Specific Photo from Vault"], key="sch_photo_src")
                chosen_sch_photo = None
                if photo_source == "Specific Photo from Vault":
                    photo_options = {os.path.basename(p): p for p in photo_vault}
                    if photo_options:
                        selected_name = col_sel_photo.selectbox("Choose Photo", list(photo_options.keys()), key="sch_specific_photo")
                        chosen_sch_photo = photo_options[selected_name]
                        col_sel_photo.image(chosen_sch_photo, caption=selected_name, width=120)
                else:
                    col_sel_photo.caption(f"Randomly selected from {len(photo_vault)} photos in Photo Vault.")

                if st.button("Schedule Thread Post", type="primary", use_container_width=True, key="btn_sch_single"):
                    target_dt = datetime.combine(sch_date, sch_time)
                    s_prof = all_profiles.get(sch_single_acc, {})
                    target_s_id = s_prof.get("account_id") or s_prof.get("ds_user_id") or sch_single_acc

                    job = threads_scheduler.schedule_thread_post(
                        scheduled_datetime=target_dt.isoformat(),
                        text=custom_sch_text if text_source == "Custom Text" else None,
                        media_file=chosen_sch_photo if photo_source == "Specific Photo from Vault" else None,
                        topic=sch_topic if sch_topic else None,
                        account_id=target_s_id,
                        username=sch_single_acc,
                        auto_vault=True,
                    )
                    st.success(f"Successfully scheduled post `{job['id']}` for @{sch_single_acc} at {target_dt.strftime('%b %d, %H:%M')}!")
                    st.rerun()

            else:
                # Recurring Campaign
                st.write("#### Campaign Configuration")

                prof_keys = list(all_profiles.keys())
                target_accounts_selected = st.multiselect(
                    "Target Accounts to Post Across",
                    options=prof_keys,
                    default=prof_keys,
                    key="sch_wave_accounts",
                    help="In every scheduled wave round, all selected accounts will publish once with unique vault content, then wait until the next scheduled interval."
                )

                col_w1, col_w2, col_w3 = st.columns(3)
                wave_count = col_w1.number_input("Number of Wave Rounds", min_value=1, max_value=25, value=3, step=1, key="sch_wave_count")
                interval_hours = col_w2.number_input("Interval Between Rounds (Hours)", min_value=0, max_value=72, value=2, step=1, key="sch_wave_int_h")
                interval_mins = col_w3.number_input("Interval (Mins)", min_value=0, max_value=59, value=0, step=15, key="sch_wave_int_m")

                total_step_mins = (int(interval_hours) * 60) + int(interval_mins)
                if total_step_mins <= 0 and int(wave_count) > 1:
                    st.warning("Interval between rounds must be at least 1 minute.")
                elif not target_accounts_selected:
                    st.error("Please select at least one account to schedule posts for.")
                else:
                    int_desc = f"{interval_hours}h {interval_mins}m" if interval_mins > 0 else f"{interval_hours}h"
                    acc_names_str = ", @".join(target_accounts_selected)
                    total_posts = int(wave_count) * len(target_accounts_selected)
                    st.info(f"**Multi-Account Wave Campaign:** {wave_count} round(s) across {len(target_accounts_selected)} account(s) = **{total_posts} total posts**. In each round, **all accounts** (@{acc_names_str}) post once with their own unique NSFW text and photo, then wait {int_desc} until the next round.")

                    start_dt = datetime.combine(sch_date, sch_time)
                    with st.expander(f"Preview Campaign Schedule ({wave_count} rounds, {total_posts} posts)", expanded=True):
                        for r in range(min(int(wave_count), 4)):
                            r_base = start_dt + timedelta(minutes=total_step_mins * r)
                            st.write(f"**Round #{r + 1}** — Starting {r_base.strftime('%A, %b %d at %I:%M %p')}:")
                            for a_idx, a_name in enumerate(target_accounts_selected):
                                a_dt = r_base + timedelta(minutes=1 * a_idx)
                                st.caption(f"  • **@{a_name}** at {a_dt.strftime('%I:%M %p')} (Unique Text & Photo)")
                        if int(wave_count) > 4:
                            st.caption(f"... and {int(wave_count) - 4} more round(s) scheduled into the future.")

                    if st.button(f"Queue Campaign ({wave_count} Rounds across {len(target_accounts_selected)} Accounts)", type="primary", use_container_width=True, key="btn_sch_waves"):
                        acc_list = []
                        for u_name in target_accounts_selected:
                            p_data = all_profiles.get(u_name, {})
                            acc_list.append({
                                "username": u_name,
                                "account_id": p_data.get("account_id") or p_data.get("ds_user_id") or u_name,
                            })

                        jobs = threads_scheduler.schedule_recurring_wave(
                            start_dt=start_dt,
                            count=int(wave_count),
                            interval_hours=int(interval_hours),
                            interval_minutes=int(interval_mins),
                            topic=sch_topic if sch_topic else None,
                            account_id=account_id,
                            username=current_username,
                            accounts=acc_list,
                        )
                        st.success(f"Successfully queued {len(jobs)} posts across {len(target_accounts_selected)} account(s)!")
                        st.rerun()

        with col_sch_queue:
            st.write(f"### Upcoming Queue ({len(scheduled_queue)})")

            if not scheduled_queue:
                st.info("No scheduled Threads posts pending. Use the scheduler on the left to queue posts.")
            else:
                # Sort by datetime
                sorted_queue = sorted(scheduled_queue, key=lambda x: x.get("scheduled_datetime", ""))

                for i, job in enumerate(sorted_queue):
                    j_id = job.get("id")
                    j_dt_str = job.get("scheduled_datetime", "")
                    countdown = format_countdown(j_dt_str)
                    j_text = job.get("text", "")
                    j_photo = job.get("media_file")

                    with st.expander(f"**{countdown}** — `{j_dt_str}`", expanded=(i == 0)):
                        col_q_info, col_q_img = st.columns([0.65, 0.35])

                        with col_q_info:
                            st.caption(f"**ID:** `{j_id}` | **Account:** `@{job.get('username')}`")
                            st.write(f"**Text:** {j_text}")
                            if job.get("topic"):
                                st.caption(f"**Topic:** #{job.get('topic')}")

                            col_act_run, col_act_del = st.columns(2)
                            if col_act_run.button("Run Now", key=f"btn_run_q_{j_id}", use_container_width=True):
                                with st.spinner(f"Executing scheduled post {j_id}..."):
                                    ok, msg = threads_scheduler.execute_thread_job_sync(job)
                                    if ok:
                                        st.success("Post dispatched successfully!")
                                        st.rerun()
                                    else:
                                        st.error(f"Failed to post: {msg}")

                            if col_act_del.button("Cancel", key=f"btn_del_q_{j_id}", use_container_width=True):
                                threads_scheduler.delete_scheduled_job(j_id)
                                st.warning("Job cancelled and removed from queue.")
                                st.rerun()

                        with col_q_img:
                            if j_photo and os.path.exists(j_photo):
                                st.image(j_photo, caption=os.path.basename(j_photo), use_container_width=True)
                            else:
                                st.caption("No photo attached")

            # Queue maintenance
            st.divider()
            col_m1, col_m2 = st.columns(2)
            if col_m1.button("Run Due Posts Now", use_container_width=True, help="Executes any post whose scheduled time has passed"):
                with st.spinner("Checking and executing due posts..."):
                    ran = threads_scheduler.check_and_execute_due_threads()
                    if ran > 0:
                        st.success(f"Executed {ran} due post(s)!")
                        st.rerun()
                    else:
                        st.info("No posts are currently due.")

            if col_m2.button("Clear All Queue", use_container_width=True):
                for j in list(scheduled_queue):
                    threads_scheduler.delete_scheduled_job(j.get("id"))
                st.success("Scheduled queue cleared.")
                st.rerun()

    # =========================================================================
    # TAB 3: NSFW TEXT VAULT
    # =========================================================================
    with tab_text_vault:
        st.subheader("NSFW Text Vault Management")
        st.write("Manage suggestive, spicy, and teasing drafts stored in `threads_nsfw_vault.json`. The scheduler and composer draw from this vault.")

        col_v_stats1, col_v_stats2, col_v_stats3 = st.columns(3)
        col_v_stats1.metric("Total Vault Drafts", len(nsfw_vault))
        categories = list(set(d.get("category", "spicy_tease") for d in nsfw_vault if isinstance(d, dict)))
        col_v_stats2.metric("Categories", len(categories))
        col_v_stats3.metric("Storage Path", "threads_nsfw_vault.json")

        st.divider()

        tab_v_browse, tab_v_add, tab_v_bulk = st.tabs([
            "Browse Drafts",
            "Add New Draft",
            "Bulk Import",
        ])

        with tab_v_browse:
            col_filt1, col_filt2 = st.columns([0.65, 0.35])
            search_query = col_filt1.text_input("Search Drafts", placeholder="Filter by keyword...", key="vault_search")
            selected_cat = col_filt2.selectbox("Filter by Category", ["All"] + sorted(categories), key="vault_cat_filter")

            filtered_drafts = []
            for idx, item in enumerate(nsfw_vault):
                if not isinstance(item, dict):
                    continue
                msg = item.get("message", "")
                cat = item.get("category", "spicy_tease")
                if selected_cat != "All" and cat != selected_cat:
                    continue
                if search_query and search_query.lower() not in msg.lower():
                    continue
                filtered_drafts.append((idx, item))

            st.write(f"Showing **{len(filtered_drafts)}** of **{len(nsfw_vault)}** drafts:")

            for idx, item in filtered_drafts:
                msg = item.get("message", "")
                cat = item.get("category", "spicy_tease")
                with st.container(border=True):
                    col_d_txt, col_d_act = st.columns([0.82, 0.18])
                    with col_d_txt:
                        st.markdown(f"**#{item.get('id', idx+1)}** `{cat}`")
                        st.write(msg)
                    with col_d_act:
                        if st.button("Use in Composer", key=f"btn_use_{idx}", use_container_width=True):
                            st.session_state["pending_composer_text"] = msg
                            st.session_state["threads_composer_text"] = msg
                            st.success("Loaded into Composer!")
                            st.rerun()
                        if st.button("Delete", key=f"btn_del_draft_{idx}", use_container_width=True):
                            threads_scheduler.delete_nsfw_text_by_index(idx)
                            st.rerun()

        with tab_v_add:
            st.write("### Add a Single Draft")
            new_draft_text = st.text_area("Draft Message", placeholder="Type your somewhat NSFW / spicy teaser...", height=100, key="new_single_draft")
            new_draft_cat = st.selectbox("Category", ["spicy_tease", "sultry", "late_night", "bedtime_sultry", "bratty", "dm_invite", "interactive", "outfit_tease", "morning", "temptation"], key="new_draft_cat_sel")

            if st.button("Add to NSFW Vault", type="primary", key="btn_save_new_draft"):
                if not new_draft_text.strip():
                    st.error("Please enter draft text.")
                else:
                    ok = threads_scheduler.add_nsfw_text(new_draft_text, category=new_draft_cat)
                    if ok:
                        st.success("Draft added to vault successfully!")
                        st.rerun()
                    else:
                        st.warning("Draft already exists in vault.")

        with tab_v_bulk:
            st.write("### Bulk Import Drafts")
            st.caption("Paste multiple drafts, one per line, or paste a raw JSON array.")
            bulk_text = st.text_area("Bulk Input", height=180, placeholder="wearing this out tonight... be honest, is it too distracting?\nstaying in bed all day and doing absolutely nothing... unless you have a better idea", key="bulk_drafts_input")
            bulk_cat = st.selectbox("Assign Category for Line-by-Line", ["spicy_tease", "sultry", "late_night", "bratty", "interactive"], key="bulk_cat_sel")

            if st.button("Import Drafts", type="primary", key="btn_import_bulk"):
                raw = bulk_text.strip()
                if not raw:
                    st.error("Please provide text to import.")
                else:
                    imported = 0
                    if raw.startswith("[") and raw.endswith("]"):
                        try:
                            parsed = json.loads(raw)
                            messages = [p.get("message") if isinstance(p, dict) else str(p) for p in parsed]
                            imported = threads_scheduler.bulk_add_nsfw_texts(messages, category=bulk_cat)
                        except Exception as e:
                            st.error(f"Failed to parse JSON: {e}")
                    else:
                        lines = [line.strip() for line in raw.split("\n") if line.strip()]
                        imported = threads_scheduler.bulk_add_nsfw_texts(lines, category=bulk_cat)

                    if imported > 0:
                        st.success(f"Successfully imported {imported} new drafts into vault!")
                        st.rerun()
                    else:
                        st.info("No new unique drafts were added.")

    # =========================================================================
    # TAB 4: PHOTO VAULT
    # =========================================================================
    with tab_photo_vault:
        st.subheader("Amy Photo Vault Management")
        st.write("Media storage in `threads_image_vault/` populated with photos from `/home/david/Desktop/amyphotos`. Automatically paired with scheduled threads.")

        col_pv1, col_pv2, col_pv3 = st.columns([0.35, 0.35, 0.30])
        col_pv1.metric("Photos in Vault", len(photo_vault))
        col_pv2.metric("Source Directory", "amyphotos (Desktop)")
        if col_pv3.button("Sync from amyphotos", use_container_width=True, help="Scans /home/david/Desktop/amyphotos and imports any newly added photos"):
            added = threads_scheduler.sync_from_amyphotos()
            st.success(f"Sync complete. {added} new photos imported!")
            st.rerun()

        st.divider()

        # Upload new photo to vault
        with st.expander("Upload New Photo to Vault"):
            uploaded_photos = st.file_uploader("Upload Image(s)", type=["png", "jpg", "jpeg", "webp"], accept_multiple_files=True, key="pv_uploader")
            if uploaded_photos:
                if st.button("Save to Photo Vault", type="primary", key="btn_save_uploaded_photos"):
                    saved_c = 0
                    for up in uploaded_photos:
                        threads_scheduler.add_uploaded_photo(up.name, up.getbuffer())
                        saved_c += 1
                    st.success(f"Saved {saved_c} photos into Photo Vault!")
                    st.rerun()

        st.write(f"### Photo Gallery ({len(photo_vault)} Images)")

        if not photo_vault:
            st.warning("Photo vault is currently empty. Click 'Sync from amyphotos' above to import images.")
        else:
            # 4-column responsive grid
            cols = st.columns(4)
            for idx, p_path in enumerate(photo_vault):
                col = cols[idx % 4]
                filename = os.path.basename(p_path)
                size_kb = os.path.getsize(p_path) // 1024
                with col:
                    st.image(p_path, caption=f"{filename} ({size_kb} KB)", use_container_width=True)
                    col_b1, col_b2 = st.columns(2)
                    if col_b1.button("Use in Post", key=f"btn_use_pv_{idx}", use_container_width=True):
                        st.session_state["threads_composer_photo"] = p_path
                        st.success(f"Selected {filename}!")
                    if col_b2.button("Delete", key=f"btn_del_pv_{idx}", use_container_width=True):
                        threads_scheduler.delete_photo_from_vault(p_path)
                        st.rerun()

    # =========================================================================
    # TAB 5: MESSAGE REQUESTS & DMS
    # =========================================================================
    with tab_messages:
        st.subheader("Message Requests & DMs")
        st.write("Inspect pending message requests, automatically dismiss onboarding prompts, accept conversations, and send humanized replies.")

        col_m_act1, col_m_act2 = st.columns([0.4, 0.6])

        if col_m_act1.button("Scan Message Requests", use_container_width=True):
            with st.spinner("Navigating to Message Requests and scanning incoming queue..."):
                async def _do_scan():
                    client = ThreadsClient()
                    try:
                        tokens_obj = get_token_object(tokens_data)
                        await client.start(account_id=account_id, tokens=tokens_obj, headless=True)
                        requests = await client.get_message_requests()
                        await client.page.screenshot(path="threads_engine/storage/requests_live_verified.png")
                        return requests
                    finally:
                        await client.close()

                try:
                    reqs = run_async(_do_scan())
                    st.session_state["threads_requests"] = reqs
                    if reqs:
                        st.success(f"Found {len(reqs)} pending request(s)!")
                    else:
                        st.info("Message Requests inbox is clean. 0 pending requests.")
                except Exception as e:
                    st.error(f"Error scanning requests: {e}")

        col_m1, col_m2 = st.columns([0.55, 0.45])

        with col_m1:
            req_list = st.session_state.get("threads_requests", [])
            if req_list:
                st.write(f"**Pending Requests ({len(req_list)})**")
                for i, r in enumerate(req_list):
                    with st.expander(f"From: @{r.get('username', 'Unknown')}"):
                        st.write(f"**Preview:** {r.get('preview', '')}")
                        reply_input = st.text_input(f"Reply text for @{r.get('username')}", key=f"req_rep_{i}")
                        if st.button("Accept & Send Reply", key=f"btn_acc_rep_{i}"):
                            if not reply_input.strip():
                                st.error("Please enter a reply message.")
                            else:
                                with st.spinner("Accepting request and sending biometric reply..."):
                                    async def _do_reply():
                                        client = ThreadsClient()
                                        try:
                                            tokens_obj = get_token_object(tokens_data)
                                            await client.start(account_id=account_id, tokens=tokens_obj, headless=True)
                                            await client.messages.navigate_to_requests()
                                            return await client.reply_to_message_request(
                                                request=i,
                                                reply_text=reply_input,
                                                accept_first=True,
                                            )
                                        finally:
                                            await client.close()
                                    try:
                                        rep_ok = run_async(_do_reply())
                                        if rep_ok:
                                            st.success("Reply delivered!")
                                            st.rerun()
                                    except Exception as e:
                                        st.error(f"Failed to reply: {e}")
            else:
                st.info("No pending requests loaded. Click 'Scan Message Requests' to check your live queue.")

            st.divider()
            st.subheader("Direct Message Dispatcher")
            dm_text = st.text_area("Message Text to Active Chat", placeholder="Type reply...", height=80, key="threads_dm_text")
            if st.button("Send Direct Message", key="btn_send_dm"):
                if not dm_text.strip():
                    st.error("Please provide message text.")
                else:
                    with st.spinner("Dispatching DM..."):
                        async def _do_send_dm():
                            client = ThreadsClient()
                            try:
                                tokens_obj = get_token_object(tokens_data)
                                await client.start(account_id=account_id, tokens=tokens_obj, headless=True)
                                await client.messages.navigate_to_inbox()
                                return await client.send_direct_message(dm_text)
                            finally:
                                await client.close()
                        try:
                            send_ok = run_async(_do_send_dm())
                            if send_ok:
                                st.success("Direct message sent!")
                        except Exception as e:
                            st.error(f"Failed to send DM: {e}")

        with col_m2:
            st.write("**Message Requests Screen**")
            req_screen = "threads_engine/storage/requests_live_verified.png"
            if os.path.exists(req_screen):
                st.image(req_screen, caption="Live Message Requests View", use_container_width=True)
            inbox_screen = "threads_engine/storage/inbox_live_verified.png"
            if os.path.exists(inbox_screen):
                st.image(inbox_screen, caption="Live Primary Inbox View", use_container_width=True)

    # =========================================================================
    # TAB 6: EDIT PROFILE
    # =========================================================================
    with tab_profile:
        st.subheader("Edit Threads Profile")
        st.write("Update profile picture and bio using Meta's Barcelona GraphQL mutation protocol.")

        # Consume any pending profile updates BEFORE widgets are instantiated
        if "pending_threads_bio" in st.session_state:
            st.session_state["threads_bio_input"] = st.session_state.pop("pending_threads_bio")

        if "pending_threads_avatar" in st.session_state:
            st.session_state["threads_vault_avatar_select"] = st.session_state.pop("pending_threads_avatar")

        if "pending_threads_avatar_mode" in st.session_state:
            st.session_state["threads_avatar_mode"] = st.session_state.pop("pending_threads_avatar_mode")

        # Vault Deal Toolbar
        col_pd1, col_pd2, col_pd3, col_pd4 = st.columns([0.34, 0.22, 0.24, 0.20])

        if col_pd1.button("Deal Profile (Avatar + Spicy Bio)", use_container_width=True, help="Deals a random avatar from the Avatar Vault and generates a spicy NSFW bio with rotated Telegram promo link via Ollama"):
            dealt = threads_profile_vault.deal_full_profile()
            st.session_state["pending_threads_bio"] = dealt["bio"]
            st.session_state["pending_threads_avatar"] = dealt["avatar"]
            st.session_state["pending_threads_avatar_mode"] = "Select from Avatar Vault (/home/david/Desktop/amy pfp)"
            st.rerun()

        if col_pd2.button("Deal Avatar Only", use_container_width=True, help="Picks a random avatar image from /home/david/Desktop/amy pfp vault"):
            picked_av = threads_profile_vault.get_random_avatar()
            if picked_av:
                st.session_state["pending_threads_avatar"] = picked_av
                st.session_state["pending_threads_avatar_mode"] = "Select from Avatar Vault (/home/david/Desktop/amy pfp)"
                st.rerun()

        if col_pd3.button("Generate Spicy Bio (Ollama)", use_container_width=True, help="Generates a teasing/NSFW bio using local Ollama model"):
            with st.spinner("Generating spicy bio via local Ollama..."):
                new_bio = threads_profile_vault.generate_spicy_bio_ollama()
                st.session_state["pending_threads_bio"] = new_bio
                st.rerun()

        if col_pd4.button("Curated Spicy Bio", use_container_width=True, help="Deals a pre-curated flirty bio template with a rotated promo link"):
            curated_bio = threads_profile_vault.get_random_spicy_bio()
            st.session_state["pending_threads_bio"] = curated_bio
            st.rerun()

        st.divider()

        col_pr1, col_pr2 = st.columns([0.55, 0.45])

        with col_pr1:
            st.write(f"Editing profile for: **@{current_username}**")

            # Avatar selection options
            all_avatars = threads_profile_vault.get_avatar_images()

            if "threads_avatar_mode" not in st.session_state:
                st.session_state["threads_avatar_mode"] = "Select from Avatar Vault (/home/david/Desktop/amy pfp)"

            avatar_mode = st.radio(
                "Profile Picture Source",
                options=["Select from Avatar Vault (/home/david/Desktop/amy pfp)", "Upload Custom Avatar File"],
                horizontal=True,
                key="threads_avatar_mode"
            )

            chosen_avatar_path = None

            if avatar_mode == "Select from Avatar Vault (/home/david/Desktop/amy pfp)":
                if all_avatars:
                    avatar_options = ["None (Keep Current Profile Picture)"] + all_avatars
                    if "threads_vault_avatar_select" not in st.session_state or st.session_state["threads_vault_avatar_select"] not in avatar_options:
                        st.session_state["threads_vault_avatar_select"] = avatar_options[0]

                    selected_vault_avatar = st.selectbox(
                        "Select Avatar from Vault",
                        options=avatar_options,
                        format_func=lambda x: x if x == "None (Keep Current Profile Picture)" else os.path.basename(x),
                        key="threads_vault_avatar_select"
                    )

                    if selected_vault_avatar != "None (Keep Current Profile Picture)":
                        chosen_avatar_path = selected_vault_avatar

                    col_sync_av, col_deal_av = st.columns(2)
                    if col_sync_av.button("Sync / Rescan amy pfp", use_container_width=True):
                        n_synced = threads_profile_vault.sync_from_amy_pfp()
                        st.info(f"Synced {n_synced} new avatars from /home/david/Desktop/amy pfp.")
                        st.rerun()
                    if col_deal_av.button("Random Avatar from Vault", use_container_width=True):
                        rnd = threads_profile_vault.get_random_avatar()
                        if rnd:
                            st.session_state["pending_threads_avatar"] = rnd
                            st.rerun()
                else:
                    st.warning("No avatars found in vault. Click Sync to import from /home/david/Desktop/amy pfp.")
                    if st.button("Import from /home/david/Desktop/amy pfp"):
                        threads_profile_vault.sync_from_amy_pfp()
                        st.rerun()
            else:
                new_avatar = st.file_uploader(
                    "Upload New Profile Picture (Avatar)",
                    type=["png", "jpg", "jpeg", "webp"],
                    key="threads_avatar_upload"
                )
                if new_avatar:
                    upload_path = f"threads_engine/storage/{new_avatar.name}"
                    with open(upload_path, "wb") as f:
                        f.write(new_avatar.getbuffer())
                    chosen_avatar_path = upload_path
                    if st.checkbox("Also save uploaded image to Avatar Vault", value=True):
                        threads_profile_vault.save_uploaded_avatar(new_avatar.name, new_avatar.getvalue())

            # Bio section
            st.write("**Profile Bio Setup**")
            if "threads_bio_input" not in st.session_state:
                st.session_state["threads_bio_input"] = threads_profile_vault.get_random_spicy_bio()

            new_bio = st.text_area(
                "Bio Text (Flirty / NSFW with Promo Link)",
                height=100,
                key="threads_bio_input",
                help="Short, suggestive bio text featuring a rotated Telegram or promo link."
            )

            col_lnk1, col_lnk2 = st.columns([0.5, 0.5])
            if col_lnk1.button("Rotate Telegram / Promo Link", use_container_width=True, help="Replaces the current link in bio with another rotated link"):
                current_text = st.session_state.get("threads_bio_input", "")
                new_link = threads_profile_vault.get_random_bio_link()
                url_pattern = r'https?://[^\s]+'
                if re.search(url_pattern, current_text):
                    updated_bio = re.sub(url_pattern, new_link, current_text)
                else:
                    updated_bio = f"{current_text.strip()} {new_link}"
                st.session_state["pending_threads_bio"] = updated_bio
                st.rerun()

            if col_lnk2.button("Fresh AI Bio (Ollama)", use_container_width=True):
                with st.spinner("Generating bio via Ollama..."):
                    st.session_state["pending_threads_bio"] = threads_profile_vault.generate_spicy_bio_ollama()
                    st.rerun()

            btn_save_profile = st.button("Save Profile Changes", type="primary", use_container_width=True)

            if btn_save_profile:
                with st.spinner("Applying profile changes and committing GraphQL mutation..."):
                    async def _do_edit_profile():
                        client = ThreadsClient()
                        try:
                            tokens_obj = get_token_object(tokens_data)
                            await client.start(account_id=account_id, tokens=tokens_obj, headless=True)
                            res = await client.edit_profile(
                                username=current_username,
                                bio=new_bio if new_bio else None,
                                profile_picture=chosen_avatar_path,
                            )
                            await asyncio.sleep(2)
                            await client.page.screenshot(path="threads_engine/storage/profile_updated_live.png")
                            return res
                        finally:
                            await client.close()

                    try:
                        edit_ok = run_async(_do_edit_profile())
                        if edit_ok:
                            st.success("Profile successfully updated on Meta Threads!")
                            st.rerun()
                    except Exception as e:
                        st.error(f"Profile update failed: {e}")

        with col_pr2:
            st.write("**Active Avatar Preview**")
            preview_avatar = None
            if avatar_mode == "Select from Avatar Vault (/home/david/Desktop/amy pfp)":
                sel_val = st.session_state.get("threads_vault_avatar_select")
                if sel_val and sel_val != "None (Keep Current Profile Picture)" and os.path.exists(sel_val):
                    preview_avatar = sel_val
            else:
                if chosen_avatar_path and os.path.exists(chosen_avatar_path):
                    preview_avatar = chosen_avatar_path

            if preview_avatar:
                st.image(preview_avatar, caption=f"Selected Avatar: {os.path.basename(preview_avatar)}", use_container_width=True)
            else:
                st.info("No avatar selected. Current profile picture on Threads will remain unchanged.")

            st.write("**Current Profile Live Screenshot**")
            profile_screen = "threads_engine/storage/profile_updated_live.png"
            if not os.path.exists(profile_screen):
                profile_screen = "threads_engine/storage/profile_page.png"
            if os.path.exists(profile_screen):
                st.image(profile_screen, caption="Live Profile Page", use_container_width=True)
            else:
                st.info("No profile screenshot available yet.")

        st.divider()

        # Expanders for Vault Management
        exp_av, exp_ln, exp_sb = st.tabs([
            f"Avatar Vault Gallery ({len(all_avatars)} Photos)",
            "Telegram / Promo Links (12 Active)",
            "Curated Spicy Bios (20 Templates)",
        ])

        with exp_av:
            st.write("Avatars imported from `/home/david/Desktop/amy pfp` for account profiles and profile editing.")
            if all_avatars:
                cols = st.columns(4)
                for idx, pth in enumerate(all_avatars):
                    col = cols[idx % 4]
                    with col:
                        st.image(pth, use_container_width=True)
                        st.caption(os.path.basename(pth))
                        if st.button("Use As Avatar", key=f"btn_pick_av_{idx}", use_container_width=True):
                            st.session_state["pending_threads_avatar"] = pth
                            st.session_state["pending_threads_avatar_mode"] = "Select from Avatar Vault (/home/david/Desktop/amy pfp)"
                            st.rerun()
            else:
                st.info("No avatars in vault. Click Sync / Rescan amy pfp above to import.")

        with exp_ln:
            st.write("Rotating Telegram and promo links embedded into generated NSFW/flirty bios:")
            links_list = threads_profile_vault.load_bio_links()
            for l_idx, lnk in enumerate(links_list):
                c_l1, c_l2 = st.columns([0.8, 0.2])
                c_l1.code(lnk, language="")
                if c_l2.button("Apply to Bio", key=f"btn_use_lnk_{l_idx}", use_container_width=True):
                    current_bio_val = st.session_state.get("threads_bio_input", "")
                    url_pattern = r'https?://[^\s]+'
                    if re.search(url_pattern, current_bio_val):
                        updated = re.sub(url_pattern, lnk, current_bio_val)
                    else:
                        updated = f"{current_bio_val.strip()} {lnk}"
                    st.session_state["pending_threads_bio"] = updated
                    st.rerun()

        with exp_sb:
            st.write("Curated spicy bio templates used as instant fallback or direct dealing:")
            curated_list = threads_profile_vault.load_curated_spicy_bios()
            for c_idx, c_bio in enumerate(curated_list):
                c_b1, c_b2 = st.columns([0.8, 0.2])
                c_b1.write(f"- {c_bio}")
                if c_b2.button("Use Template", key=f"btn_use_tmpl_{c_idx}", use_container_width=True):
                    rnd_lnk = threads_profile_vault.get_random_bio_link()
                    st.session_state["pending_threads_bio"] = c_bio.replace("{link}", rnd_lnk)
                    st.rerun()

    # =========================================================================
    # TAB 7: SESSION & TOKENS
    # =========================================================================
    with tab_session:
        st.subheader("Meta SSO & Multi-Account Profiles")
        st.write("Manage cross-domain SSO tokens (`sessionid`, `csrftoken`, `mid`, `ig_did`, `ds_user_id`) for multiple Threads accounts with complete browser isolation.")

        tab_sess_edit, tab_sess_add, tab_sess_overview = st.tabs([
            f"Active Profile (@{current_username})",
            "Add New Account Profile",
            f"All Registered Accounts ({len(all_profiles)})",
        ])

        with tab_sess_edit:
            st.write(f"#### Edit Credentials for `@{current_username}` (Account ID: `{account_id}`)")
            col_tok1, col_tok2 = st.columns(2)

            with col_tok1:
                s_id = st.text_input("sessionid", value=tokens_data.get("sessionid", ""), type="password", key=f"tok_sess_id_{current_username}")
                c_token = st.text_input("csrftoken", value=tokens_data.get("csrftoken", ""), key=f"tok_csrf_{current_username}")
                u_id = st.text_input("ds_user_id", value=tokens_data.get("ds_user_id", ""), key=f"tok_user_id_{current_username}")
                u_name = st.text_input("username", value=tokens_data.get("username", current_username), key=f"tok_uname_{current_username}")

            with col_tok2:
                i_did = st.text_input("ig_did", value=tokens_data.get("ig_did", ""), key=f"tok_ig_did_{current_username}")
                m_id = st.text_input("mid", value=tokens_data.get("mid", ""), key=f"tok_mid_{current_username}")
                p_l = st.text_input("ps_l", value=tokens_data.get("ps_l", "1"), key=f"tok_ps_l_{current_username}")
                p_n = st.text_input("ps_n", value=tokens_data.get("ps_n", "1"), key=f"tok_ps_n_{current_username}")

            col_b_save, col_b_test, col_b_del = st.columns([0.45, 0.4, 0.15])

            if col_b_save.button(f"Save Changes to @{current_username}", use_container_width=True, key=f"btn_save_prof_{current_username}"):
                updated = {
                    "sessionid": s_id.strip(),
                    "csrftoken": c_token.strip(),
                    "ds_user_id": u_id.strip(),
                    "ig_did": i_did.strip(),
                    "mid": m_id.strip(),
                    "ps_l": p_l.strip(),
                    "ps_n": p_n.strip(),
                    "username": u_name.strip().lstrip("@") or current_username,
                    "account_id": u_id.strip() or account_id,
                }
                profile_mgr.save_profile(updated, make_active=True)
                st.session_state["threads_active_username"] = updated["username"]
                st.success(f"Profile @{updated['username']} updated successfully!")
                st.rerun()

            if col_b_test.button("Test Session Auth", use_container_width=True, key=f"btn_test_auth_{current_username}"):
                with st.spinner(f"Testing live session authentication for @{current_username}..."):
                    async def _test_auth():
                        client = ThreadsClient()
                        try:
                            tokens_obj = get_token_object(tokens_data)
                            page = await client.start(account_id=account_id, tokens=tokens_obj, headless=True)
                            await client.navigate_to_threads()
                            await asyncio.sleep(2)
                            title = await page.title()
                            await page.screenshot(path="threads_engine/storage/threads_live_result.png")
                            return title
                        finally:
                            await client.close()

                    try:
                        t_title = run_async(_test_auth())
                        st.success(f"Authenticated as @{current_username}! Page title: '{t_title}'")
                    except Exception as e:
                        st.error(f"Authentication test failed: {e}")

            with col_b_del.popover("Delete"):
                st.write(f"Delete profile `@{current_username}`?")
                if len(all_profiles) <= 1:
                    st.warning("Cannot delete the only existing profile.")
                else:
                    conf_del = st.checkbox("Confirm deletion", key=f"conf_del_{current_username}")
                    if st.button("Delete Profile", type="primary", disabled=not conf_del, key=f"btn_del_prof_{current_username}"):
                        try:
                            profile_mgr.delete_profile(current_username)
                            st.session_state["threads_active_username"] = profile_mgr.get_active_profile_username()
                            st.warning(f"Profile @{current_username} deleted.")
                            st.rerun()
                        except Exception as e:
                            st.error(f"Delete failed: {e}")

        with tab_sess_add:
            st.write("#### Register a New Meta Threads Account Profile")
            st.write("Each account runs with an isolated user-data directory in `threads_engine/storage/profiles/<account_id>` so cookies never collide.")

            col_add1, col_add2 = st.columns(2)
            with col_add1:
                add_u = st.text_input("Account Username (without @)", placeholder="e.g. amy_ande002", key="add_prof_u")
                add_uid = st.text_input("Account ID / ds_user_id (Optional)", placeholder="e.g. 74921575759", key="add_prof_uid")
                add_sess = st.text_input("sessionid (Required)", type="password", placeholder="Meta sessionid cookie", key="add_prof_sess")
                add_csrf = st.text_input("csrftoken (Required)", placeholder="Meta csrftoken cookie", key="add_prof_csrf")

            with col_add2:
                add_ig_did = st.text_input("ig_did (Device ID)", placeholder="e.g. FEC8D6CE-...", key="add_prof_ig_did")
                add_mid = st.text_input("mid (Machine ID)", placeholder="e.g. avB6MAAE...", key="add_prof_mid")
                add_ps_l = st.text_input("ps_l", value="1", key="add_prof_ps_l")
                add_ps_n = st.text_input("ps_n", value="1", key="add_prof_ps_n")

            with st.expander("Avatar Vault & Spicy Bio Setup (Optional)", expanded=False):
                st.caption("Pre-assign an avatar from amy pfp vault and generate a flirty Ollama bio.")
                c_va1, c_va2 = st.columns(2)
                if c_va1.button("Deal Avatar & Spicy Bio", key="add_prof_deal_btn"):
                    dealt_new = threads_profile_vault.deal_full_profile()
                    st.session_state["add_prof_avatar"] = dealt_new["avatar"]
                    st.session_state["add_prof_bio"] = dealt_new["bio"]
                    st.rerun()

                sel_av = st.session_state.get("add_prof_avatar")
                if sel_av:
                    st.caption(f"Pre-selected Avatar: {os.path.basename(sel_av)}")
                sel_b = st.session_state.get("add_prof_bio")
                if sel_b:
                    st.caption(f"Pre-generated Bio: {sel_b}")

            if st.button("Save & Activate Profile", type="primary", use_container_width=True, key="btn_add_new_profile_main"):
                clean_u = add_u.strip().lstrip("@")
                if not clean_u:
                    st.error("Username cannot be empty.")
                elif not add_sess.strip():
                    st.error("sessionid is required.")
                elif not add_csrf.strip():
                    st.error("csrftoken is required for posting and DMs.")
                else:
                    new_prof_data = {
                        "username": clean_u,
                        "account_id": add_uid.strip() or clean_u,
                        "sessionid": add_sess.strip(),
                        "csrftoken": add_csrf.strip(),
                        "ds_user_id": add_uid.strip(),
                        "ig_did": add_ig_did.strip(),
                        "mid": add_mid.strip(),
                        "ps_l": add_ps_l.strip() or "1",
                        "ps_n": add_ps_n.strip() or "1",
                    }
                    if st.session_state.get("add_prof_avatar"):
                        st.session_state["pending_threads_avatar"] = st.session_state["add_prof_avatar"]
                    if st.session_state.get("add_prof_bio"):
                        st.session_state["pending_threads_bio"] = st.session_state["add_prof_bio"]

                    profile_mgr.save_profile(new_prof_data, make_active=True)
                    st.session_state["threads_active_username"] = clean_u
                    st.success(f"Profile @{clean_u} successfully created and set as active!")
                    st.rerun()

        with tab_sess_overview:
            st.write(f"#### Registered Threads Accounts ({len(all_profiles)})")
            
            for u_key, p_info in all_profiles.items():
                is_active = (u_key == current_username)
                status_icon = "ACTIVE" if is_active else "Inactive"
                sess_ok = "Set" if p_info.get("sessionid") else "Missing"
                csrf_ok = "Set" if p_info.get("csrftoken") else "Missing"
                uid_val = p_info.get("ds_user_id") or p_info.get("account_id", "N/A")

                col_ov1, col_ov2, col_ov3, col_ov4, col_ov5 = st.columns([0.25, 0.2, 0.2, 0.2, 0.15])
                col_ov1.write(f"**@{u_key}** ({status_icon})")
                col_ov2.write(f"ID: `{uid_val}`")
                col_ov3.write(f"Session: `{sess_ok}`")
                col_ov4.write(f"CSRF: `{csrf_ok}`")

                if not is_active:
                    if col_ov5.button("Switch", key=f"ov_switch_{u_key}", use_container_width=True):
                        profile_mgr.set_active_profile(u_key)
                        st.session_state["threads_active_username"] = u_key
                        st.rerun()
                else:
                    col_ov5.caption("Current")
                st.divider()

    # =========================================================================
    # TAB 8: ACCOUNT HEALTH & FLAGS
    # =========================================================================
    with tab_health:
        st.subheader("Account Health, Suspension & Flag Monitor")
        st.write(
            "Inspects Meta Threads accounts for **suspensions**, **community guideline violations**, "
            "**security checkpoints**, **action blocks**, and **session validity**."
        )

        health_summary = profile_mgr.list_profiles_health_summary()
        col_hm1, col_hm2, col_hm3, col_hm4, col_hm5 = st.columns(5)
        col_hm1.metric("Total Profiles", health_summary["total"])
        col_hm2.metric("Active (Healthy)", health_summary["active"], delta="Normal", delta_color="normal")
        col_hm3.metric("Suspended / Disabled", health_summary["suspended"], delta="-Alert" if health_summary["suspended"] > 0 else None, delta_color="inverse")
        col_hm4.metric("Checkpoints / Flags", health_summary["checkpoint"] + health_summary["action_blocked"])
        col_hm5.metric("Session Expired", health_summary["session_expired"])

        # Alert banner if any account is suspended or flagged
        if health_summary["suspended"] > 0:
            st.error(f"🚨 **{health_summary['suspended']} profile(s) confirmed SUSPENDED or DISABLED by Meta!** Background scheduler will automatically skip these accounts to protect your fleet.")
        elif (health_summary["checkpoint"] + health_summary["action_blocked"]) > 0:
            st.warning(f"⚠️ **{health_summary['checkpoint'] + health_summary['action_blocked']} profile(s) flagged or under security checkpoint.** Manual operator intervention recommended.")

        col_act_h1, col_act_h2 = st.columns([1, 1])

        with col_act_h1:
            if st.button(f"🔍 Check Active Profile (@{current_username}) Health", type="primary", use_container_width=True, key="btn_check_active_health"):
                with st.spinner(f"Running organic stealth health probe on @{current_username}..."):
                    async def _run_health_check(u_name):
                        client = ThreadsClient()
                        try:
                            t_obj = profile_mgr.get_token_object(u_name)
                            p_info = profile_mgr.get_profile(u_name) or {}
                            acc_id = p_info.get("account_id") or p_info.get("ds_user_id") or u_name
                            await client.start(account_id=acc_id, tokens=t_obj, headless=True)
                            return await client.check_account_health(username=u_name)
                        finally:
                            await client.close()

                    try:
                        h_res = run_async(_run_health_check(current_username))
                        profile_mgr.update_profile_status(
                            username=current_username,
                            status=h_res.get("status", "Unknown"),
                            detail=h_res.get("detail"),
                            screenshot=h_res.get("screenshot"),
                        )
                        st_val = h_res.get("status")
                        if st_val == "Active":
                            st.success(f"@{current_username} is ACTIVE and healthy! (Composer and navigation verified)")
                        elif st_val == "Suspended":
                            st.error(f"@{current_username} is SUSPENDED or disabled: {h_res.get('detail')}")
                        elif st_val == "Checkpoint":
                            st.warning(f"@{current_username} requires security verification: {h_res.get('detail')}")
                        elif st_val == "Session Expired":
                            st.warning(f"@{current_username} session expired. Refresh tokens in Session & Tokens tab.")
                        else:
                            st.info(f"@{current_username} status: {st_val} - {h_res.get('detail')}")
                        st.rerun()
                    except Exception as he:
                        st.error(f"Health probe error: {he}")

        with col_act_h2:
            if st.button("🚀 Bulk Scan All Registered Profiles", use_container_width=True, key="btn_bulk_health_scan"):
                all_unames = list(all_profiles.keys())
                progress_bar = st.progress(0)
                status_text = st.empty()

                async def _scan_single(u_name):
                    client = ThreadsClient()
                    try:
                        t_obj = profile_mgr.get_token_object(u_name)
                        p_info = profile_mgr.get_profile(u_name) or {}
                        acc_id = p_info.get("account_id") or p_info.get("ds_user_id") or u_name
                        await client.start(account_id=acc_id, tokens=t_obj, headless=True)
                        return await client.check_account_health(username=u_name)
                    finally:
                        await client.close()

                for idx, u in enumerate(all_unames):
                    status_text.text(f"Auditing @{u} ({idx+1}/{len(all_unames)})...")
                    try:
                        res = run_async(_scan_single(u))
                        profile_mgr.update_profile_status(
                            username=u,
                            status=res.get("status", "Unknown"),
                            detail=res.get("detail"),
                            screenshot=res.get("screenshot"),
                        )
                    except Exception as be:
                        logger.warning("Bulk scan error on @%s: %s", u, be)
                    progress_bar.progress((idx + 1) / len(all_unames))

                status_text.empty()
                progress_bar.empty()
                st.success("Bulk health scan finished!")
                st.rerun()

        st.write("---")
        st.subheader("Profile Health Status Roster")

        # Table of profiles
        for item in health_summary["items"]:
            u = item["username"]
            st_val = item["status"]
            detail = item["status_detail"]
            chk_time = item["last_health_check"]
            shot = item["status_screenshot"]

            if st_val == "Active":
                status_badge = "🟢 **Active**"
            elif st_val == "Suspended":
                status_badge = "🔴 **Suspended / Disabled**"
            elif st_val == "Checkpoint":
                status_badge = "🟡 **Checkpoint / Verification**"
            elif st_val == "Action Blocked":
                status_badge = "🟠 **Action Blocked**"
            elif st_val == "Session Expired":
                status_badge = "⚪ **Session Expired**"
            else:
                status_badge = f"🔵 **{st_val}**"

            with st.expander(f"{status_badge} — **@{u}** (Account ID: `{item.get('account_id', 'N/A')}`)", expanded=(st_val in ["Suspended", "Checkpoint"])):
                col_i1, col_i2 = st.columns([2, 1])
                with col_i1:
                    st.write(f"**Status Details:** {detail}")
                    if chk_time:
                        try:
                            dt = datetime.fromisoformat(chk_time)
                            st.caption(f"Last checked: {dt.strftime('%b %d, %Y %H:%M:%S')}")
                        except Exception:
                            st.caption(f"Last checked: {chk_time}")
                    else:
                        st.caption("Not audited yet. Run a check above.")

                    # Manual override option
                    col_ov1, col_ov2 = st.columns([2, 1])
                    valid_opts = ["Active", "Suspended", "Checkpoint", "Action Blocked", "Session Expired", "Disabled"]
                    curr_idx = valid_opts.index(st_val) if st_val in valid_opts else 0
                    new_st = col_ov1.selectbox(
                        "Manual Override Status",
                        options=valid_opts,
                        index=curr_idx,
                        key=f"ov_{u}",
                    )
                    if col_ov2.button("Save", key=f"btn_save_ov_{u}"):
                        profile_mgr.update_profile_status(u, status=new_st, detail=f"Manually marked as {new_st} by operator.")
                        st.success(f"@{u} status updated to {new_st}!")
                        st.rerun()

                with col_i2:
                    if shot and os.path.exists(shot):
                        st.image(shot, caption=f"Last Audit Screen (@{u})", use_container_width=True)
                    else:
                        st.info("No audit screenshot available yet.")

    # =========================================================================
    # TAB 9: STEALTH DIAGNOSTICS
    # =========================================================================
    with tab_stealth:
        st.subheader("Anti-Bot & Hardware Coherence")
        st.write("Verifies Mesa hardware acceleration, dynamic binary version alignment, and CDP runtime leak elimination.")

        hw_mgr = HardwareProfileManager()
        flags = hw_mgr.get_hardware_acceleration_flags()
        headers = hw_mgr.get_aligned_headers()

        st.json({
            "Platform": headers.get("sec-ch-ua-platform"),
            "User-Agent": headers.get("User-Agent"),
            "sec-ch-ua": headers.get("sec-ch-ua"),
            "Kernel Version": hw_mgr.profile.kernel_version,
            "Hardware Acceleration Flags": flags[:6],
        })

        if st.button("Run Live Sannysoft Stealth Audit", key="btn_run_sanny"):
            with st.spinner("Running Sannysoft bot detection audit..."):
                async def _run_sanny():
                    client = ThreadsClient()
                    try:
                        page = await client.start(account_id="audit", headless=True)
                        await page.goto("https://bot.sannysoft.com", wait_until="networkidle")
                        await asyncio.sleep(2)
                        audit_path = "threads_engine/storage/sannysoft_audit.png"
                        await page.screenshot(path=audit_path)
                        return audit_path
                    finally:
                        await client.close()

                try:
                    s_path = run_async(_run_sanny())
                    st.success("Stealth audit completed!")
                    st.image(s_path, caption="Live Sannysoft Audit Results", use_container_width=True)
                except Exception as e:
                    st.error(f"Audit failed: {e}")
        else:
            if os.path.exists("threads_engine/storage/sannysoft_audit.png"):
                st.image("threads_engine/storage/sannysoft_audit.png", caption="Last Sannysoft Audit Screen", use_container_width=True)
