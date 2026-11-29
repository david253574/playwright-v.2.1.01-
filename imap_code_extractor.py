import imaplib
import email
from email.header import decode_header
import re
import time
import email.utils
import datetime

def decode_mime_header(header_value):
    if not header_value:
        return ""
    decoded_fragments = decode_header(header_value)
    result = []
    for fragment, encoding in decoded_fragments:
        if isinstance(fragment, bytes):
            result.append(fragment.decode(encoding or "utf-8", errors="ignore"))
        else:
            result.append(str(fragment))
    return "".join(result)

def check_mailbox_folder(mail, folder_name, clean_alias, log_fn=print):
    """Checks a specific IMAP folder for Twitter/X verification codes."""
    try:
        res, _ = mail.select(folder_name)
        if res != "OK":
            return None
    except Exception:
        return None

    # Collect candidate message IDs:
    # 1. Any unread messages
    # 2. Latest 25 messages from ALL (to catch auto-read / synced messages)
    cand_ids = set()
    try:
        status_unseen, unseen_msgs = mail.search(None, '(UNSEEN)')
        if status_unseen == "OK" and unseen_msgs and unseen_msgs[0]:
            cand_ids.update(unseen_msgs[0].split())
    except Exception:
        pass

    try:
        status_all, all_msgs = mail.search(None, 'ALL')
        if status_all == "OK" and all_msgs and all_msgs[0]:
            cand_ids.update(all_msgs[0].split()[-25:])
    except Exception:
        pass

    if not cand_ids:
        return None

    # Sort numerically so we inspect from newest to oldest
    sorted_ids = sorted(list(cand_ids), key=lambda x: int(x))

    for msg_id in reversed(sorted_ids):
        try:
            status, data = mail.fetch(msg_id, "(RFC822)")
            if status != "OK" or not data or not data[0]:
                continue

            raw_email = data[0][1]
            msg = email.message_from_bytes(raw_email)

            # Ensure message arrived recently (within last 20 minutes)
            try:
                date_str = msg.get("Date", "")
                if date_str:
                    msg_dt = email.utils.parsedate_to_datetime(date_str)
                    if msg_dt:
                        if msg_dt.tzinfo is None:
                            msg_dt = msg_dt.replace(tzinfo=datetime.timezone.utc)
                        diff = (datetime.datetime.now(datetime.timezone.utc) - msg_dt).total_seconds()
                        if diff > 1200: # older than 20 minutes
                            continue
            except Exception:
                pass

            from_header = decode_mime_header(msg.get("From", "")).lower()
            subject_header = decode_mime_header(msg.get("Subject", "")).lower()
            to_header = decode_mime_header(msg.get("To", "")).lower()
            delivered_to = decode_mime_header(msg.get("Delivered-To", "")).lower()
            x_original_to = decode_mime_header(msg.get("X-Original-To", "")).lower()

            is_from_twitter = any(dom in from_header for dom in ["x.com", "twitter.com", "verify@", "info@x.com", "notify@x.com"]) or "twitter" in from_header or "x " in from_header or " x" in from_header
            is_code_subject = any(w in subject_header for w in ["code", "confirmation", "confirm", "verification", "verify"])

            if not (is_from_twitter or is_code_subject):
                continue

            # If alias is specified, check recipient headers
            recipient_matches = True
            if clean_alias:
                clean_alias_core = clean_alias.replace(".", "").split("+")[0]
                all_recipients = f"{to_header} {delivered_to} {x_original_to}".lower()
                # Allow exact alias match, or if recipient contains target alias
                if clean_alias not in all_recipients:
                    # For gmail plus/dot aliases, check if stripped user matches
                    if "@gmail.com" in clean_alias:
                        all_recipients_clean = all_recipients.replace(".", "")
                        recipient_matches = clean_alias_core in all_recipients_clean
                    else:
                        recipient_matches = False

            if not recipient_matches:
                continue

            # Extract body content
            body = ""
            if msg.is_multipart():
                for part in msg.walk():
                    content_type = part.get_content_type()
                    content_disposition = str(part.get("Content-Disposition"))
                    if content_type in ["text/plain", "text/html"] and "attachment" not in content_disposition:
                        payload = part.get_payload(decode=True)
                        if payload:
                            body += payload.decode(errors="ignore") + "\n"
            else:
                payload = msg.get_payload(decode=True)
                if payload:
                    body = payload.decode(errors="ignore")

            # Look for 6-digit verification code
            code_matches = re.findall(r'\b(\d{6})\b', f"{subject_header}\n{body}")
            if code_matches:
                chosen_code = code_matches[0]
                log_fn(f"[IMAP] SUCCESS! Retrieved Twitter verification code for {clean_alias}: {chosen_code} (Folder: {folder_name})")

                # Mark email as read so it won't be re-read
                try:
                    mail.store(msg_id, '+FLAGS', '\\Seen')
                except Exception:
                    pass

                return chosen_code

        except Exception:
            continue

    return None

def fetch_twitter_verification_code(
    master_email,
    app_password,
    target_alias,
    imap_server="imap.gmail.com",
    imap_port=993,
    timeout_seconds=90,
    poll_interval=3,
    log_fn=print
):
    """
    Connects to the master mailbox via IMAP SSL and polls for the incoming Twitter/X 6-digit verification code.
    Checks INBOX first, then [Gmail]/All Mail and [Gmail]/Spam as fallbacks.
    Inspects both unread and recent messages arriving within the last 20 minutes.
    """
    start_time = time.time()
    clean_master = master_email.strip()
    clean_pass = app_password.strip()
    clean_alias = target_alias.strip().lower()

    log_fn(f"[IMAP] Connecting to {imap_server}:{imap_port} for {clean_master} (Target Alias: {clean_alias})...")

    # Folders to check in order
    folders_to_try = ["INBOX"]
    if "gmail.com" in imap_server.lower():
        folders_to_try.extend(['"[Gmail]/All Mail"', '"[Gmail]/Spam"'])

    while time.time() - start_time < timeout_seconds:
        elapsed = int(time.time() - start_time)
        mail = None
        try:
            mail = imaplib.IMAP4_SSL(imap_server, imap_port)
            mail.login(clean_master, clean_pass)

            for folder in folders_to_try:
                code = check_mailbox_folder(mail, folder, clean_alias, log_fn=log_fn)
                if code:
                    try:
                        mail.logout()
                    except Exception:
                        pass
                    return code

            try:
                mail.logout()
            except Exception:
                pass

        except imaplib.IMAP4.error as auth_err:
            log_fn(f"[IMAP Auth Error] Failed login for {clean_master}: {auth_err}")
            return None
        except Exception:
            pass

        time.sleep(poll_interval)

    log_fn(f"[IMAP] Timeout ({timeout_seconds}s) reached without receiving verification code for {clean_alias}.")
    return None
