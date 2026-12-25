"""Huawei Push Kit server client (REST). stdlib only. Endpoint/field names follow Huawei's published
'Sending Downlink Messages' API; verify against the current docs before production (see PUSH_PROVIDER_COMPATIBILITY.md)."""
import json, time, urllib.error, urllib.parse, urllib.request

OAUTH_URL = "https://oauth-login.cloud.huawei.com/oauth2/v3/token"
PUSH_URL = "https://push-api.cloud.huawei.com/v1/{app_id}/messages:send"
OK, INVALID_TOKEN = "80000000", {"80300007"}
AUTH_ERRORS = {"80200001", "80200003"}   # missing/expired access token -> refresh once

class HmsClient:
    def __init__(self, app_id: str, client_id: str, client_secret: str, oauth_url: str = OAUTH_URL, push_url: str = PUSH_URL, timeout: float = 6.0):
        self.app_id, self.cid, self.secret, self.oauth_url, self.push_url, self.timeout = app_id, client_id, client_secret, oauth_url, push_url, timeout
        self._tok, self._exp = None, 0.0

    @property
    def configured(self) -> bool: return bool(self.app_id and self.cid and self.secret)

    def _post(self, url, data: bytes, headers: dict) -> dict:
        req = urllib.request.Request(url, data=data, headers=headers, method="POST")
        try:
            with urllib.request.urlopen(req, timeout=self.timeout) as r: return json.loads(r.read(65536) or b"{}")
        except urllib.error.HTTPError as e:
            try: return json.loads(e.read(65536) or b"{}") | {"_http": e.code}
            except ValueError: return {"_http": e.code}

    def _token(self, force=False) -> str:
        if self._tok and not force and time.time() < self._exp - 60: return self._tok
        r = self._post(self.oauth_url, urllib.parse.urlencode({"grant_type": "client_credentials", "client_id": self.cid, "client_secret": self.secret}).encode(),
                       {"Content-Type": "application/x-www-form-urlencoded"})
        if "access_token" not in r: raise RuntimeError(f"HMS auth failed: {r.get('error') or r.get('_http')}")
        self._tok, self._exp = r["access_token"], time.time() + int(r.get("expires_in", 3600)); return self._tok

    def send(self, token: str, data: dict, ttl: int) -> str:
        """-> 'sent' | 'dead' | 'error'."""
        body = {"validate_only": False, "message": {"data": json.dumps(data, separators=(",", ":")), "android": {"urgency": "HIGH", "ttl": f"{ttl}s"}, "token": [token]}}
        raw = json.dumps(body).encode()
        if len(raw) > 4000: return "error"
        for attempt in (0, 1):
            try:
                r = self._post(self.push_url.format(app_id=self.app_id), raw, {"Content-Type": "application/json;charset=UTF-8", "Authorization": f"Bearer {self._token(force=attempt == 1)}"})
            except Exception: return "error"
            code = str(r.get("code", ""))
            if code == OK: return "sent"
            if code in INVALID_TOKEN: return "dead"
            if code in AUTH_ERRORS and attempt == 0: continue
            return "error"
        return "error"
