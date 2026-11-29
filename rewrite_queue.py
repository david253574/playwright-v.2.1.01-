import re

with open("app.py", "r") as f:
    content = f.read()

start_marker = 'st.subheader(":material/list_alt: Scheduled Queue")'
end_marker = '# --- PHASE 3: SEQUENTIAL EXECUTION (Index-Based Distribution) ---'

idx1 = content.find(start_marker)
idx2 = content.find(end_marker, idx1)

if idx1 == -1 or idx2 == -1:
    print("Could not find queue block")
    exit(1)
    
old_block = content[idx1:idx2]

new_block = '''st.subheader(":material/event: Scheduled Queue")
            st.write("Manage upcoming publishing jobs, recurring runs, and execution schedules.")
            
            queue_data = []
            if os.path.exists("scheduled_queue.json"):
                for attempt in range(5):
                    try:
                        with open("scheduled_queue.json", "r") as f:
                            c = f.read().strip()
                            if not c:
                                raise Exception("File temporarily empty")
                            queue_data = json.loads(c)
                        break
                    except Exception:
                        import time
                        time.sleep(0.5)
            
            if queue_data:
                import datetime
                now = datetime.datetime.now()
                
                # Parse times and sort
                for job in queue_data:
                    try:
                        job['dt'] = datetime.datetime.fromisoformat(job['scheduled_datetime'])
                    except:
                        job['dt'] = now
                queue_data = sorted(queue_data, key=lambda x: x['dt'])
                
                # Metrics calculation
                total_posts = sum(len(job.get('active_drafts', {})) for job in queue_data)
                
                # Unique accounts mapped across all jobs
                unique_accounts = set()
                for job in queue_data:
                    unique_accounts.update(job.get('active_drafts', {}).keys())
                
                # Next run calculation
                next_job = next((j for j in queue_data if j['dt'] > now), queue_data[0])
                time_diff = next_job['dt'] - now
                if time_diff.total_seconds() > 0:
                    minutes = int(time_diff.total_seconds() / 60)
                    if minutes > 1440:
                        relative_time = f"in {minutes // 1440} days"
                    elif minutes > 60:
                        relative_time = f"in {minutes // 60} hrs {minutes % 60} mins"
                    else:
                        relative_time = f"in {minutes} mins"
                else:
                    relative_time = "Running / Overdue"
                    
                col_m1, col_m2, col_m3, col_m4 = st.columns(4)
                col_m1.metric("Queued Jobs", len(queue_data))
                col_m2.metric("Total Posts", total_posts)
                col_m3.metric("Accounts", len(unique_accounts))
                col_m4.metric("Next Run", next_job['dt'].strftime("%H:%M"), relative_time)
                
                st.divider()
                
                # Highlight Next Run
                st.write("**NEXT RUN**")
                with st.container(border=True):
                    c_n1, c_n2, c_n3 = st.columns([2, 2, 1])
                    try:
                        batch_id, run_idx = next_job['id'].split('_')
                        c_n1.write(f"### Batch #{batch_id[-4:]}")
                        c_n1.write(f"Run {run_idx}")
                    except:
                        c_n1.write(f"### Job {next_job['id'][-6:]}")
                        
                    c_n2.write(f"**{next_job['dt'].strftime('%H:%M')}** ({relative_time})")
                    c_n2.write(f"{len(next_job.get('active_drafts', {}))} posts queued")
                    
                    c_n3.markdown("<span style='background:#1e3a8a;color:#93c5fd;padding:4px 12px;border-radius:12px;font-size:0.85rem;font-weight:600;'>Queued</span>", unsafe_allow_html=True)
                
                st.write("")
                st.write("**UPCOMING JOBS**")
                
                # Group by Batch
                batches = {}
                for job in queue_data:
                    parts = job['id'].split('_')
                    b_id = parts[0] if len(parts) == 2 else job['id']
                    if b_id not in batches: batches[b_id] = []
                    batches[b_id].append(job)
                    
                for b_id, jobs in batches.items():
                    with st.expander(f":material/layers: BATCH #{b_id[-6:]} ({len(jobs)} scheduled runs)", expanded=True):
                        # Table Header
                        col_h1, col_h2, col_h3, col_h4, col_h5 = st.columns([1, 2, 2, 1.5, 1])
                        col_h1.caption("RUN")
                        col_h2.caption("SCHEDULED TIME")
                        col_h3.caption("VOLUME")
                        col_h4.caption("STATUS")
                        col_h5.caption("ACTIONS")
                        st.write("")
                        
                        for job in jobs:
                            col_q1, col_q2, col_q3, col_q4, col_q5 = st.columns([1, 2, 2, 1.5, 1])
                            
                            try:
                                run_idx = job['id'].split('_')[1]
                                col_q1.write(f"Run {run_idx}")
                            except:
                                col_q1.write(f"Single")
                                
                            dt = job['dt']
                            diff = dt - now
                            if diff.total_seconds() > 0:
                                mins = int(diff.total_seconds() / 60)
                                if mins > 1440: rel = f"in {mins // 1440} days"
                                elif mins > 60: rel = f"in {mins // 60} hrs"
                                else: rel = f"in {mins} mins"
                            else:
                                rel = "Processing"
                                
                            col_q2.markdown(f"**{dt.strftime('%H:%M')}**<br><span style='color:#71717a;font-size:0.8rem;'>{dt.strftime('%b %d, %Y')} ({rel})</span>", unsafe_allow_html=True)
                            
                            num_posts = len(job.get('active_drafts', {}))
                            col_q3.write(f"{num_posts} posts")
                            
                            if rel == "Processing":
                                col_q4.markdown("<span style='color:#fbbf24;font-weight:600;'>Running</span>", unsafe_allow_html=True)
                            else:
                                col_q4.markdown("<span style='color:#94a3b8;'>Queued</span>", unsafe_allow_html=True)
                            
                            if col_q5.button(f":material/close:", key=f"del_job_{job['id']}", help="Cancel Job"):
                                # Ensure we load fresh queue to avoid race conditions
                                fresh_q = []
                                for attempt in range(5):
                                    try:
                                        with open("scheduled_queue.json", "r") as f:
                                            c = f.read().strip()
                                            if not c:
                                                raise Exception("File temporarily empty")
                                            fresh_q = json.loads(c)
                                        break
                                    except Exception:
                                        import time
                                        time.sleep(0.5)
                                
                                if fresh_q:
                                    fresh_q = [j for j in fresh_q if j['id'] != job['id']]
                                    with open("scheduled_queue.json", "w") as f:
                                        json.dump(fresh_q, f, indent=4)
                                st.rerun()
                                
                        st.write("")
            else:
                st.info("There are currently no publishing jobs waiting in the queue.")
            
            '''

content = content[:idx1] + new_block + content[idx2:]

with open("app.py", "w") as f:
    f.write(content)
