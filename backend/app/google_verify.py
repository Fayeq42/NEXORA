"""Google ID-token verification with certificate caching and clear error classes. The cache serves stale signing keys
for up to 24 h when Google's certificate endpoint is unreachable from the server, so a brief outage does not block
sign-in. It never skips signature, audience, issuer or expiry validation."""
import time

class GoogleVerifyError(Exception): pass
class GoogleUnavailable(GoogleVerifyError): pass     # could not reach Google (our server's network problem)
class InvalidGoogleToken(GoogleVerifyError): pass    # token rejected

class _Resp:
    def __init__(self, status, data, headers=None): self.status, self.data, self.headers = status, data, headers or {}

class CachingRequest:
    def __init__(self, inner, ttl=3600, stale=86400, clock=time.time):
        self.inner, self.ttl, self.stale, self.clock, self._c = inner, ttl, stale, clock, {}
    def __call__(self, url, method="GET", body=None, headers=None, timeout=5, **kw):
        if method != "GET": return self.inner(url, method=method, body=body, headers=headers, timeout=timeout, **kw)
        now, hit = self.clock(), self._c.get(url)
        if hit and now - hit[0] < self.ttl: return hit[1]
        try:
            r = self.inner(url, method="GET", body=body, headers=headers, timeout=timeout, **kw)
            if r.status != 200: raise ConnectionError(f"certs endpoint returned {r.status}")
            resp = _Resp(r.status, bytes(r.data), dict(getattr(r, "headers", {}) or {}))
            self._c[url] = (now, resp); return resp
        except Exception:
            if hit and now - hit[0] < self.stale: return hit[1]
            raise

def classify(exc: Exception) -> GoogleVerifyError:
    if type(exc).__name__ in ("TransportError", "RefreshError") or isinstance(exc, (OSError, TimeoutError)):
        return GoogleUnavailable(str(exc))
    return InvalidGoogleToken(str(exc))

def verify(token: str, client_id: str, request, verify_fn) -> dict:
    try: return verify_fn(token, request, client_id)
    except Exception as e: raise classify(e) from e

_default_request = None
def default_verify(token: str, client_id: str) -> dict:
    global _default_request
    from google.oauth2 import id_token
    from google.auth.transport import requests as g_req
    if _default_request is None: _default_request = CachingRequest(g_req.Request())
    return verify(token, client_id, _default_request, id_token.verify_oauth2_token)
