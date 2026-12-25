"""UnifiedPush application-server side: POST the payload to the endpoint URL the user's distributor gave the app."""
import json
from .ssrf import safe_post, UnsafeURL

def send(endpoint: str, data: dict, ttl: int, allowed_hosts: tuple[str, ...] = (), allow_private: bool = False) -> str:
    """-> 'sent' | 'dead' | 'error'."""
    body = json.dumps(data, separators=(",", ":")).encode()
    if len(body) > 4000: return "error"
    try:
        status, _ = safe_post(endpoint, body, {"Content-Type": "application/json", "TTL": str(ttl), "Urgency": "high"},
                              allowed_hosts=allowed_hosts, allow_private=allow_private)
    except UnsafeURL: return "dead"          # endpoint is unusable/unsafe: drop the registration
    except Exception: return "error"         # timeout / TLS / connection problems are treated as transient
    if 200 <= status < 300: return "sent"
    if status in (404, 410): return "dead"   # endpoint expired or unregistered
    return "error"
