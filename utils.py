# utils/tokens.py
import secrets
import hashlib
import logging
from datetime import datetime
from config import settings

logger = logging.getLogger(__name__)

def generate_invite_token() -> tuple[str, str]:
    raw = secrets.token_urlsafe(32)
    return raw, hashlib.sha256(raw.encode()).hexdigest()

def hash_token(raw: str) -> str:
    return hashlib.sha256(raw.encode()).hexdigest()

def send_invite_email(email: str, raw_token: str):
    link = f"{settings.APP_BASE_URL}/invitation/accept?token={raw_token}"
    timestamp = datetime.utcnow().strftime("%Y-%m-%d %H:%M:%S UTC")
    
    log_message = (
        f"\n{'='*60}\n"
        f"[LOCAL DEV EMAIL]\n"
        f"Timestamp : {timestamp}\n"
        f"To        : {email}\n"
        f"Subject   : You have been invited to join!\n"
        f"Token     : {raw_token}\n"
        f"Accept Link: {link}\n"
        f"{'='*60}\n"
    )
    
    # Print to console for immediate visibility during local runs
    print(log_message)
    logger.info(f"Invite email sent to {email}: {link}")
    
    # Write to local log file sent_emails.log for convenient inspection
    try:
        with open("sent_emails.log", "a", encoding="utf-8") as f:
            f.write(log_message)
    except Exception as e:
        logger.error(f"Failed to log email to file: {e}")