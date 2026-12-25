"""Log redaction (defence in depth): masks e-mail addresses, JWTs, bearer tokens, long opaque tokens and password/token fields."""
import re

_PATTERNS = [
    (re.compile(r"eyJ[A-Za-z0-9_-]{5,}\.[A-Za-z0-9_-]{5,}\.[A-Za-z0-9_-]*"), "[jwt]"),
    (re.compile(r"(?i)(bearer\s+)[A-Za-z0-9._~+/=-]{8,}"), r"\1[redacted]"),
    (re.compile(r"(?i)\b(password|passwd|pwd|new_password|current_password|token|id_token|refresh_token|access_token|ticket|secret|authorization|api[_-]?key)(\"?\s*[:=]\s*\"?)[^\s\"&,;}]+"), r"\1\2[redacted]"),
    (re.compile(r"[A-Za-z0-9._%+'-]+@[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)+"), "[email]"),
    (re.compile(r"\b[A-Za-z0-9_-]{32,}\b"), "[token]"),
]

def redact(text: str) -> str:
    for rx, rep in _PATTERNS: text = rx.sub(rep, text)
    return text
