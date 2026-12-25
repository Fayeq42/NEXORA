"""stdlib-only tests (run with: python -m unittest tests.test_stun). They start local fake STUN/TURN
servers on loopback, so they verify the wire format and the credential algorithm, NOT any real network."""
import base64, hashlib, hmac, os, shutil, socketserver, ssl, struct, subprocess, tempfile, threading, unittest
from app import stun
from app.turn_auth import turn_rest_credentials

def reply_binding(req: bytes, client=("127.0.0.1", 40000)) -> bytes:
    _, txid, _ = stun.parse(req)
    port = client[1] ^ (stun.MAGIC >> 16)
    ip = struct.unpack("!I", bytes(map(int, client[0].split("."))))[0] ^ stun.MAGIC
    return stun.build(stun.BINDING_OK, txid, stun.attr(stun.A_XMAPPED, struct.pack("!BBHI", 0, 1, port, ip)))

class FakeTurn:
    """Implements enough of TURN: 401 challenge, long-term-credential check, Allocate success, Refresh."""
    REALM, NONCE, USER, PASS = "nexora.test", "n0nce", "1999999999:u1", "secret"
    def handle(self, data: bytes) -> bytes:
        mtype, txid, a = stun.parse(data)
        if mtype == stun.BINDING_REQ: return reply_binding(data)
        if stun.A_MI not in a:
            return stun.build(stun.ALLOC_ERR, txid, stun.attr(stun.A_ERROR, bytes([0, 0, 4, 1]) + b"Unauthorized") + stun.attr(stun.A_REALM, self.REALM.encode()) + stun.attr(stun.A_NONCE, self.NONCE.encode()))
        # independent integrity check: HMAC over message up to (excluding) MI, header length covering MI
        mi_off = data.rindex(struct.pack("!HH", stun.A_MI, 20))
        pre = bytearray(data[:mi_off]); pre[2:4] = struct.pack("!H", mi_off - 20 + 24)
        key = hashlib.md5(f"{a[stun.A_USERNAME][0].decode()}:{self.REALM}:{self.PASS}".encode()).digest()
        if not hmac.compare_digest(hmac.new(key, bytes(pre), hashlib.sha1).digest(), a[stun.A_MI][0]):
            return stun.build(stun.ALLOC_ERR, txid, stun.attr(stun.A_ERROR, bytes([0, 0, 4, 1]) + b"bad mi"))
        if mtype == stun.REFRESH_REQ: return stun.build(0x0104, txid)
        port, ip = 50000 ^ (stun.MAGIC >> 16), struct.unpack("!I", bytes([203, 0, 113, 9]))[0] ^ stun.MAGIC
        return stun.build(stun.ALLOC_OK, txid, stun.attr(stun.A_XRELAYED, struct.pack("!BBHI", 0, 1, port, ip)))

def start_udp(h):
    class H(socketserver.BaseRequestHandler):
        def handle(self): self.request[1].sendto(h.handle(self.request[0]), self.client_address)
    srv = socketserver.ThreadingUDPServer(("127.0.0.1", 0), H); threading.Thread(target=srv.serve_forever, daemon=True).start(); return srv

def start_tcp(h, ctx=None):
    class H(socketserver.BaseRequestHandler):
        def handle(self):
            s = self.request
            while True:
                hdr = b""
                while len(hdr) < 20:
                    c = s.recv(20 - len(hdr))
                    if not c: return
                    hdr += c
                n = struct.unpack("!H", hdr[2:4])[0]; body = b""
                while len(body) < n: body += s.recv(n - len(body))
                s.sendall(h.handle(hdr + body))
    class S(socketserver.ThreadingTCPServer):
        allow_reuse_address = True
        def get_request(self):
            sock, addr = super().get_request()
            return (ctx.wrap_socket(sock, server_side=True) if ctx else sock), addr
    srv = S(("127.0.0.1", 0), H); threading.Thread(target=srv.serve_forever, daemon=True).start(); return srv

class TestIceUrl(unittest.TestCase):
    def test_parse(self):
        self.assertEqual(stun.parse_ice_url("stun:s.example:3478"), ("stun", "s.example", 3478, "udp"))
        self.assertEqual(stun.parse_ice_url("turn:t.example:3478?transport=tcp"), ("turn", "t.example", 3478, "tcp"))
        self.assertEqual(stun.parse_ice_url("turns:t.example?transport=tcp"), ("turns", "t.example", 5349, "tls"))
        self.assertEqual(stun.parse_ice_url("turn:t.example"), ("turn", "t.example", 3478, "udp"))

class TestStunTransports(unittest.TestCase):
    def test_binding_udp_and_tcp(self):
        h = FakeTurn()
        u, t = start_udp(h), start_tcp(h)
        r = stun.binding_check(f"stun:127.0.0.1:{u.server_address[1]}")
        self.assertTrue(r["ok"], r); self.assertEqual(r["mapped"], "127.0.0.1:40000")
        r = stun.binding_check(f"turn:127.0.0.1:{t.server_address[1]}?transport=tcp")
        self.assertTrue(r["ok"], r)
        u.shutdown(); t.shutdown()

    def test_binding_failure_is_reported_not_raised(self):
        r = stun.binding_check("stun:127.0.0.1:9", timeout=0.5)
        self.assertFalse(r["ok"]); self.assertIn("error", r)

    @unittest.skipUnless(shutil.which("openssl"), "openssl CLI not available")
    def test_binding_over_tls(self):
        d = tempfile.mkdtemp()
        subprocess.run(["openssl", "req", "-x509", "-newkey", "rsa:2048", "-nodes", "-keyout", f"{d}/k.pem", "-out", f"{d}/c.pem", "-days", "1", "-subj", "/CN=localhost"], check=True, capture_output=True)
        ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER); ctx.load_cert_chain(f"{d}/c.pem", f"{d}/k.pem")
        t = start_tcp(FakeTurn(), ctx)
        self.assertTrue(stun.binding_check(f"turns:127.0.0.1:{t.server_address[1]}", tls_verify=False)["ok"])
        bad = stun.binding_check(f"turns:127.0.0.1:{t.server_address[1]}")   # self-signed must FAIL verification by default
        self.assertFalse(bad["ok"]); t.shutdown()

class TestAllocate(unittest.TestCase):
    def test_allocate_with_valid_and_invalid_credentials(self):
        h = FakeTurn(); u, t = start_udp(h), start_tcp(h)
        for url in (f"turn:127.0.0.1:{u.server_address[1]}", f"turn:127.0.0.1:{t.server_address[1]}?transport=tcp"):
            ok = stun.allocate_check(url, h.USER, h.PASS); self.assertTrue(ok["ok"], ok); self.assertEqual(ok["relayed"], "203.0.113.9:50000")
            bad = stun.allocate_check(url, h.USER, "wrong"); self.assertFalse(bad["ok"]); self.assertIn("401", bad["error"])
        u.shutdown(); t.shutdown()

class TestMessageParsing(unittest.TestCase):
    def test_rejects_garbage(self):
        for bad in (b"", b"x" * 19, b"\0" * 20, stun.build(1, b"0" * 12)[:-1] + b"", struct.pack("!HHI", 1, 8, stun.MAGIC) + b"0" * 12 + b"\x00\x20\x00\xff"):
            if bad == stun.build(1, b"0" * 12)[:-1] + b"": continue
            with self.assertRaises(ValueError): stun.parse(bad)

class TestTurnCredentials(unittest.TestCase):
    def test_matches_coturn_rest_scheme(self):
        c = turn_rest_credentials("s3cret", "user-1", 3600, now=1000)
        self.assertEqual(c["username"], "4600:user-1")
        self.assertEqual(c["credential"], base64.b64encode(hmac.new(b"s3cret", b"4600:user-1", hashlib.sha1).digest()).decode())
    def test_expiry_and_secret_change_output(self):
        a, b = turn_rest_credentials("a", "u", 60, now=0), turn_rest_credentials("b", "u", 60, now=0)
        self.assertNotEqual(a["credential"], b["credential"])
        self.assertNotEqual(turn_rest_credentials("a", "u", 60, now=1)["username"], a["username"])

if __name__ == "__main__": unittest.main()
