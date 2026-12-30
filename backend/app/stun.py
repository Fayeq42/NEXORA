"""Minimal STUN/TURN client (RFC 5389 / RFC 8656) used by health checks and tests.
stdlib only. Checks reachability over UDP, TCP and TLS, and can perform an authenticated
TURN Allocate with the same short-lived credentials the app receives."""
import hashlib, hmac, os, socket, ssl, struct, time
from urllib.parse import urlsplit, parse_qs

MAGIC = 0x2112A442
BINDING_REQ, BINDING_OK = 0x0001, 0x0101
ALLOC_REQ, ALLOC_OK, ALLOC_ERR = 0x0003, 0x0103, 0x0113
REFRESH_REQ = 0x0004
A_MAPPED, A_USERNAME, A_MI, A_ERROR, A_LIFETIME = 0x0001, 0x0006, 0x0008, 0x0009, 0x000D
A_REALM, A_NONCE, A_XRELAYED, A_REQ_TRANSPORT, A_XMAPPED = 0x0014, 0x0015, 0x0016, 0x0019, 0x0020

def _pad(n): return (4 - n % 4) % 4
def attr(t: int, v: bytes) -> bytes: return struct.pack("!HH", t, len(v)) + v + b"\0" * _pad(len(v))
def build(mtype: int, txid: bytes, attrs: bytes = b"") -> bytes: return struct.pack("!HHI", mtype, len(attrs), MAGIC) + txid + attrs

def parse(data: bytes):
    """-> (type, txid, {attr_type: [values]}) ; raises ValueError on malformed input."""
    if len(data) < 20: raise ValueError("short message")
    mtype, length, magic = struct.unpack("!HHI", data[:8])
    if magic != MAGIC or len(data) < 20 + length: raise ValueError("bad header")
    txid, attrs, i = data[8:20], {}, 20
    while i + 4 <= 20 + length:
        t, l = struct.unpack("!HH", data[i:i + 4])
        if i + 4 + l > 20 + length: raise ValueError("bad attribute length")
        attrs.setdefault(t, []).append(data[i + 4:i + 4 + l])
        i += 4 + l + _pad(l)
    return mtype, txid, attrs

def decode_xor_address(v: bytes, txid: bytes) -> str:
    fam, port = v[1], struct.unpack("!H", v[2:4])[0] ^ (MAGIC >> 16)
    if fam == 1:
        return f"{socket.inet_ntoa(struct.pack('!I', struct.unpack('!I', v[4:8])[0] ^ MAGIC))}:{port}"
    mask = struct.pack("!I", MAGIC) + txid
    return f"[{socket.inet_ntop(socket.AF_INET6, bytes(a ^ b for a, b in zip(v[4:20], mask)))}]:{port}"

def parse_ice_url(url: str):
    """'turns:host:5349?transport=tcp' -> (scheme, host, port, proto) with proto in udp|tcp|tls."""
    scheme, _, rest = url.partition(":")
    u = urlsplit("//" + rest)
    host = u.hostname or ""
    port = u.port or (5349 if scheme == "turns" else 3478)
    transport = (parse_qs(u.query).get("transport", ["udp"])[0]).lower()
    return scheme, host, port, ("tls" if scheme == "turns" else transport)

class Channel:
    def __init__(self, proto, host, port, timeout=3.0, family=0, tls_verify=True):
        self.proto, self.timeout = proto, timeout
        fam_kind = socket.SOCK_DGRAM if proto == "udp" else socket.SOCK_STREAM
        af, _, _, _, addr = socket.getaddrinfo(host, port, family, fam_kind)[0]
        self.sock = socket.socket(af, fam_kind); self.sock.settimeout(timeout)
        self.sock.connect(addr)
        if proto == "tls":
            ctx = ssl.create_default_context()
            if not tls_verify: ctx.check_hostname = False; ctx.verify_mode = ssl.CERT_NONE
            self.sock = ctx.wrap_socket(self.sock, server_hostname=host)
    def send(self, b: bytes): self.sock.sendall(b)
    def recv(self) -> bytes:
        if self.proto == "udp": return self.sock.recv(2048)
        hdr = self._exact(20)
        return hdr + self._exact(struct.unpack("!H", hdr[2:4])[0])
    def _exact(self, n):
        buf = b""
        while len(buf) < n:
            c = self.sock.recv(n - len(buf))
            if not c: raise ConnectionError("closed")
            buf += c
        return buf
    def close(self):
        try: self.sock.close()
        except OSError: pass

def _result(t0, **kw): return {"ms": int((time.monotonic() - t0) * 1000), **kw}

def binding_check(url: str, timeout=3.0, family=0, tls_verify=True) -> dict:
    scheme, host, port, proto = parse_ice_url(url)
    t0, ch = time.monotonic(), None
    try:
        ch = Channel(proto, host, port, timeout, family, tls_verify)
        txid = os.urandom(12); ch.send(build(BINDING_REQ, txid))
        mtype, rtx, attrs = parse(ch.recv())
        if mtype != BINDING_OK or rtx != txid: return _result(t0, ok=False, error="unexpected response")
        mapped = decode_xor_address(attrs[A_XMAPPED][0], txid) if A_XMAPPED in attrs else None
        return _result(t0, ok=True, mapped=mapped)
    except Exception as e:
        return _result(t0, ok=False, error=f"{type(e).__name__}: {e}")
    finally:
        if ch: ch.close()

def _authed(mtype, attrs: bytes, user: str, realm: str, nonce: str, password: str) -> bytes:
    txid = os.urandom(12)
    body = attrs + attr(A_USERNAME, user.encode()) + attr(A_REALM, realm.encode()) + attr(A_NONCE, nonce.encode())
    key = hashlib.md5(f"{user}:{realm}:{password}".encode()).digest()
    pre = struct.pack("!HHI", mtype, len(body) + 24, MAGIC) + txid + body  # length already counts the MI attribute
    return pre + attr(A_MI, hmac.new(key, pre, hashlib.sha1).digest()), txid

def allocate_check(url: str, username: str, password: str, timeout=4.0, family=0, tls_verify=True) -> dict:
    """Unauthenticated Allocate -> 401 challenge -> authenticated Allocate -> release. Proves TURN credentials + relay work."""
    scheme, host, port, proto = parse_ice_url(url)
    t0, ch = time.monotonic(), None
    try:
        ch = Channel(proto, host, port, timeout, family, tls_verify)
        req = attr(A_REQ_TRANSPORT, struct.pack("!I", 17 << 24))
        ch.send(build(ALLOC_REQ, os.urandom(12), req))
        mtype, _, a = parse(ch.recv())
        if mtype != ALLOC_ERR or A_REALM not in a or A_NONCE not in a: return _result(t0, ok=False, error="no auth challenge")
        realm, nonce = a[A_REALM][0].decode(), a[A_NONCE][0].decode()
        msg, txid = _authed(ALLOC_REQ, req, username, realm, nonce, password)
        ch.send(msg); mtype, rtx, a = parse(ch.recv())
        if mtype == ALLOC_ERR:
            code = a.get(A_ERROR, [b"\0\0\0\0"])[0]; return _result(t0, ok=False, error=f"TURN error {code[2] * 100 + code[3]}")
        if mtype != ALLOC_OK or rtx != txid: return _result(t0, ok=False, error="unexpected response")
        relayed = decode_xor_address(a[A_XRELAYED][0], txid) if A_XRELAYED in a else None
        try:  # release the allocation (lifetime 0)
            rel, _ = _authed(REFRESH_REQ, attr(A_LIFETIME, struct.pack("!I", 0)), username, realm, nonce, password); ch.send(rel); ch.recv()
        except Exception: pass
        return _result(t0, ok=True, relayed=relayed)
    except Exception as e:
        return _result(t0, ok=False, error=f"{type(e).__name__}: {e}")
    finally:
        if ch: ch.close()
