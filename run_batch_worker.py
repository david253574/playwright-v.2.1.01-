import time
import sys
from batch_account_creator import BatchAccountRunner

def main():
    runner = BatchAccountRunner.get_instance()
    # Check if already active
    if runner.is_active():
        print("Runner already active. Waiting for it...")
    else:
        print("Starting batch runner...")
        runner.start_batch(
            count=6,
            base_interval_mins=60,
            jitter_mins=10,
            method='herosms',
            base_email='davidosili93@gmail.com',
            strategy='dot',
            use_female_vault=True,
            website_url='https://getmysocial.com/uwuscrettt'
        )

    # Keep alive while runner is running
    while True:
        status = runner.get_status()
        if not status.get("is_running", False):
            print("Batch runner finished.")
            break
        time.sleep(2)

if __name__ == "__main__":
    main()
