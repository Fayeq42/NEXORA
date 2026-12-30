"""coturn 'use-auth-secret' (TURN REST) credentials. stdlib only so it can be tested anywhere."""
import base64, hashlib, hmac, time

def turn_rest_credentials(secret: str, user_id: str, ttl: int, now: int | None = None) -> dict:
    expiry = (now if now is not None else int(time.time())) + ttl
    username = f"{expiry}:{user_id}"
    digest = hmac.new(secret.encode(), username.encode(), hashlib.sha1).digest()
    return {"username": username, "credential": base64.b64encode(digest).decode(), "ttl": ttl}
