import sys
from playwright.sync_api import sync_playwright
from discord_mailbox_client import DiscordMailboxClient, DISCORD_CHANNEL_URL, DEFAULT_DISCORD_USER_DATA

def main():
    print("=" * 60)
    print("DISCORD UNIFY - X SESSION SETUP & TEST")
    print("=" * 60)
    print(f"Target Channel: {DISCORD_CHANNEL_URL}")
    print(f"User Data Dir:  {DEFAULT_DISCORD_USER_DATA}")
    print("\nLaunching browser on desktop display :0...")

    client = DiscordMailboxClient()
    with sync_playwright() as p:
        context, page = client.launch_session(p, headless=False)
        
        logged_in = client.ensure_logged_in(page, timeout_sec=300)
        if not logged_in:
            print("\n[!] Setup failed: Discord was not logged in within 300s.")
            context.close()
            sys.exit(1)

        print("\n[✓] Discord session confirmed active!")
        choice = input("\nDo you want to test requesting an Outlook email now? (y/n) [default: y]: ").strip().lower()
        if choice in ["", "y", "yes"]:
            email = client.request_outlook_email(page, max_wait_sec=60)
            if email:
                print(f"\n[✓] Success! Acquired Outlook mailbox: {email}")
                print("Session setup is 100% verified and ready for account creation.")
            else:
                print("\n[!] Could not automatically acquire email. Check the channel view in the open browser.")
                input("Press Enter after inspecting the channel...")

        context.close()
        print("\nDiscord session saved. You are ready to use this in your account creator.")

if __name__ == "__main__":
    main()
