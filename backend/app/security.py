import base64, hashlib, hmac, secrets, time
from datetime import datetime, timedelta, timezone
from jose import jwt, JWTError
from .config import settings

ALGO = "HS256"

def make_access_token(user_id: str, sid: str | None = None) -> str:
    """sid = session family id: lets the server revoke access immediately on logout / password change."""
    exp = datetime.now(timezone.utc) + timedelta(minutes=settings.access_minutes)
    return jwt.encode({"sub": user_id, "exp": exp, "typ": "access", **({"sid": sid} if sid else {})}, settings.jwt_secret, ALGO)

def decode_access_token(token: str) -> str | None:
    try:
        p = jwt.decode(token, settings.jwt_secret, algorithms=[ALGO])
        return p["sub"] if p.get("typ") == "access" else None
    except (JWTError, KeyError):
        return None

def decode_access_claims(token: str) -> tuple[str, str | None] | None:
    try:
        p = jwt.decode(token, settings.jwt_secret, algorithms=[ALGO])
        return (p["sub"], p.get("sid")) if p.get("typ") == "access" else None
    except (JWTError, KeyError):
        return None

def new_refresh_token() -> tuple[str, str]:
    raw = secrets.token_urlsafe(48)
    return raw, hash_token(raw)

def hash_token(raw: str) -> str:
    return hashlib.sha256(raw.encode()).hexdigest()

def turn_credentials(user_id: str, now: int | None = None) -> dict:
    """coturn 'use-auth-secret' REST scheme (see turn_auth.py)."""
    from .turn_auth import turn_rest_credentials
    return turn_rest_credentials(settings.turn_secret, user_id, settings.turn_ttl_seconds, now)

def make_call_action_token(user_id: str, call_id: str, seconds: int = 90) -> str:
    """Short-lived token embedded in the FCM payload so the native Decline button can reject
    a call without the Flutter app (or the user's access token) being available."""
    exp = datetime.now(timezone.utc) + timedelta(seconds=seconds)
    return jwt.encode({"sub": user_id, "cid": call_id, "exp": exp, "typ": "call_action"}, settings.jwt_secret, ALGO)

def decode_call_action_token(token: str) -> tuple[str, str] | None:
    try:
        p = jwt.decode(token, settings.jwt_secret, algorithms=[ALGO])
        return (p["sub"], p["cid"]) if p.get("typ") == "call_action" else None
    except (JWTError, KeyError):
        return None
