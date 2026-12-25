"""Outbound-request safety for user-supplied push endpoints (UnifiedPush). stdlib only.
A UnifiedPush endpoint is a URL chosen by the client; the server will POST to it, so it must never reach internal networks."""
import http.client, ipaddress, socket, ssl
from urllib.parse import urlsplit

class UnsafeURL(ValueError): pass

def _addresses(host: str, port: int) -> list[str]:
    try: return list({a[4][0] for a in socket.getaddrinfo(host, port, type=socket.SOCK_STREAM)})
    except socket.gaierror as e: raise UnsafeURL(f"cannot resolve host: {e}")

def _public(ip: str) -> bool:
    a = ipaddress.ip_address(ip.split("%")[0])
    return a.is_global and not a.is_multicast

def host_allowed(host: str, allowed: tuple[str, ...]) -> bool:
    return not allowed or any(host == h or host.endswith("." + h.lstrip(".")) for h in allowed)

def validate_endpoint(url: str, allowed_hosts: tuple[str, ...] = (), allow_private: bool = False) -> tuple[str, str, int, str, list[str]]:
    """-> (scheme, host, port, path, public_ips). Raises UnsafeURL."""
    if len(url) > 500: raise UnsafeURL("url too long")
    u = urlsplit(url)
    if u.scheme not in (("https", "http") if allow_private else ("https",)): raise UnsafeURL("https required")
    if not u.hostname or u.username or u.password: raise UnsafeURL("bad host")
    port = u.port or (443 if u.scheme == "https" else 80)
    if not allow_private and port != 443 and port < 1024: raise UnsafeURL("port not allowed")
    if not host_allowed(u.hostname, allowed_hosts): raise UnsafeURL("host not allowed")
    ips = _addresses(u.hostname, port)
    if not allow_private:
        bad = [i for i in ips if not _public(i)]
        if bad or not ips: raise UnsafeURL("non-public address")
    return u.scheme, u.hostname, port, (u.path or "/") + (f"?{u.query}" if u.query else ""), ips

class _Pinned(http.client.HTTPSConnection):
    """Connects to an already validated IP (defeats DNS rebinding) while verifying the certificate for the hostname."""
    def __init__(self, host, ip, port, timeout):
        super().__init__(host, port, timeout=timeout, context=ssl.create_default_context()); self._ip = ip
    def connect(self):
        s = socket.create_connection((self._ip, self.port), self.timeout)
        self.sock = self._context.wrap_socket(s, server_hostname=self.host)

class _PinnedPlain(http.client.HTTPConnection):
    def __init__(self, host, ip, port, timeout): super().__init__(host, port, timeout=timeout); self._ip = ip
    def connect(self): self.sock = socket.create_connection((self._ip, self.port), self.timeout)

def safe_post(url: str, body: bytes, headers: dict | None = None, timeout: float = 5.0,
              allowed_hosts: tuple[str, ...] = (), allow_private: bool = False) -> tuple[int, bytes]:
    """POST without following redirects; response body capped at 4 KB."""
    scheme, host, port, path, ips = validate_endpoint(url, allowed_hosts, allow_private)
    conn = (_Pinned if scheme == "https" else _PinnedPlain)(host, ips[0], port, timeout)
    try:
        conn.request("POST", path, body=body, headers={"Host": host if port in (80, 443) else f"{host}:{port}", **(headers or {})})
        r = conn.getresponse(); return r.status, r.read(4096)
    finally:
        conn.close()
