import os
import json
import time
import random
import string
import datetime

def create_40_jobs():
    base_job_id = str(int(time.time()))
    now = datetime.datetime.now()
    # Start first job 5 minutes from now, aligned to clean minute
    start_time = (now + datetime.timedelta(minutes=5)).replace(second=0, microsecond=0)
    
    # Load profiles
    with open("profiles.json", "r", encoding="utf-8") as f:
        profiles = json.load(f)
    active_accounts = [p["id"] for p in profiles if p.get("status") == "Active"]
    
    # Load community assignments
    comm_assignments = {}
    if os.path.exists("community_assignments.json"):
        with open("community_assignments.json", "r", encoding="utf-8") as f:
            comm_assignments = json.load(f)
            
    # Load drafts
    with open("saved_drafts.json", "r", encoding="utf-8") as f:
        drafts_data = json.load(f)
        if isinstance(drafts_data, dict):
            vault_drafts = [v.get("message", "") for v in drafts_data.values() if isinstance(v, dict)]
        else:
            vault_drafts = [v.get("message", "") for v in drafts_data if isinstance(v, dict)]
            
    if not vault_drafts:
        vault_drafts = ["dms wide open if u wanna trade or chat"]

    queue_data = []
    
    for i in range(40):
        job_dt = start_time + datetime.timedelta(minutes=29 * i)
        
        job_active_drafts = {}
        job_active_comments = {}
        job_pool_selections = {}
        
        for acc_id in active_accounts:
            # Pick a draft
            chosen_msg = random.choice(vault_drafts)
            job_active_drafts[acc_id] = chosen_msg
            
            # Anti-detect random comment hash block
            job_active_comments[acc_id] = "---".join("".join(random.choices(string.ascii_lowercase, k=5)) for _ in range(14))
            
            # Communities
            assigned = comm_assignments.get(acc_id, ["/i/communities/1944294809918685272"])
            job_pool_selections[acc_id] = assigned

        job = {
            "id": f"{base_job_id}_vault_{i}",
            "scheduled_datetime": job_dt.isoformat(),
            "job_type": "standard_post",
            "amy_only": False,
            "pin_post": False,
            "clean_links": False,
            "multi_links": [],
            "active_drafts": job_active_drafts,
            "active_comments": job_active_comments,
            "pool_selections": job_pool_selections,
            "bulk_json_drafts": vault_drafts,
            "uploaded_images": {}
        }
        queue_data.append(job)

    with open("scheduled_queue.json", "w", encoding="utf-8") as f:
        json.dump(queue_data, f, indent=4)

    print(f"Successfully generated {len(queue_data)} jobs in scheduled_queue.json!")
    print(f"First job: {queue_data[0]['scheduled_datetime']}")
    print(f"Last job: {queue_data[-1]['scheduled_datetime']}")
    print(f"Target accounts: {active_accounts}")

if __name__ == "__main__":
    create_40_jobs()
