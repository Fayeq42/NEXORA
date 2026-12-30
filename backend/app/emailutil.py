"""E-mail address handling. stdlib only. ASCII addresses only (documented limitation); never trusts unverified input."""
import hashlib, hmac, re, unicodedata

_LOCAL = re.compile(r"^[a-z0-9!#$%&'*+/=?^_`{|}~.-]{1,64}$")
_LABEL = re.compile(r"^[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?$")

def normalize_email(s: str) -> str:
    return unicodedata.normalize("NFKC", s or "").strip().lower()

def valid_email(e: str) -> bool:
    if not e or len(e) > 254 or e.count("@") != 1 or e != e.strip() or any(c.isspace() or ord(c) > 126 for c in e): return False
    local, domain = e.split("@")
    if not _LOCAL.fullmatch(local) or local.startswith(".") or local.endswith(".") or ".." in local: return False
    labels = domain.split(".")
    return len(labels) >= 2 and all(_LABEL.fullmatch(l) for l in labels) and labels[-1].isalpha() and len(labels[-1]) >= 2

def mask_email(e: str) -> str:
    local, _, domain = e.partition("@")
    return (local[:1] + "***" if local else "***") + "@" + domain

def email_key(secret: str, e: str) -> str:
    """Stable pseudonym for rate-limit keys, so raw e-mail addresses never appear in Redis keys or logs."""
    return hmac.new(secret.encode(), normalize_email(e).encode(), hashlib.sha256).hexdigest()[:20]
