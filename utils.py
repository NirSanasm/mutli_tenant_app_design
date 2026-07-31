# utils/tokens.py
import secrets, hashlib

def generate_invite_token() -> tuple[str, str]:
    raw = secrets.token_urlsafe(32)
    return raw, hashlib.sha256(raw.encode()).hexdigest()

def hash_token(raw: str) -> str:
    return hashlib.sha256(raw.encode()).hexdigest()

def send_invite_email(email: str, raw_token: str):
    link = f"https://yourapp.com/accept-invite?token={raw_token}"
    print(f"[DEV] Would send email to {email}: {link}")  # swap SMTP/SES 