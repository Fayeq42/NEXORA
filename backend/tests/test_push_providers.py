"""stdlib-only tests (python -m unittest tests.test_push_providers). Local fake servers on loopback only:
they verify request/response handling and safety checks, NOT delivery through real FCM/Huawei/ntfy services."""
import json, threading, time, unittest
from http.server import BaseHTTPRequestHandler, HTTPServer
from app import ssrf, unifiedpush, google_verify
from app.dispatch import Dispatcher, Summary
from app.hms import HmsClient

class Recorder(BaseHTTPRequestHandler):
    log, script = [], {}
    def do_POST(self):
        body = self.rfile.read(int(self.headers.get("Content-Length", 0)))
        Recorder.log.append((self.path, dict(self.headers), body))
        status, payload = Recorder.script.get(self.path.split("?")[0], (200, {}))
        data = json.dumps(payload).encode()
        self.send_response(status); self.send_header("Content-Type", "application/json"); self.send_header("Content-Length", str(len(data))); self.end_headers(); self.wfile.write(data)
    def log_message(self, *a): pass

def serve():
    Recorder.log.clear(); Recorder.script = {}
    srv = HTTPServer(("127.0.0.1", 0), Recorder); threading.Thread(target=srv.serve_forever, daemon=True).start(); return srv

class TestSsrf(unittest.TestCase):
    def test_blocks_unsafe_endpoints(self):
        for u in ("http://example.com/x", "https://127.0.0.1/x", "https://10.0.0.5/x", "https://192.168.1.1/x", "https://169.254.169.254/latest",
                  "https://[::1]/x", "https://100.64.0.1/x", "https://user:pw@8.8.8.8/x", "ftp://8.8.8.8/x", "https://8.8.8.8:22/x", "https://" + "a" * 600):
            with self.assertRaises(ssrf.UnsafeURL, msg=u): ssrf.validate_endpoint(u)
    def test_allows_public_ip_and_enforces_allowlist(self):
        self.assertEqual(ssrf.validate_endpoint("https://8.8.8.8/up/abc")[1:4], ("8.8.8.8", 443, "/up/abc"))
        self.assertEqual(ssrf.validate_endpoint("https://8.8.8.8:8443/x")[2], 8443)
        with self.assertRaises(ssrf.UnsafeURL): ssrf.validate_endpoint("https://8.8.8.8/x", allowed_hosts=("ntfy.example.org",))
    def test_host_allowlist_matching(self):
        self.assertTrue(ssrf.host_allowed("push.example.org", ("example.org",)))
        self.assertFalse(ssrf.host_allowed("evilexample.org", ("example.org",)))
        self.assertTrue(ssrf.host_allowed("anything", ()))

class TestUnifiedPush(unittest.TestCase):
    def test_send_statuses_and_headers(self):
        srv = serve(); base = f"http://127.0.0.1:{srv.server_address[1]}"
        Recorder.script = {"/ok": (201, {}), "/gone": (410, {}), "/missing": (404, {}), "/boom": (503, {})}
        kw = dict(allow_private=True)
        self.assertEqual(unifiedpush.send(base + "/ok", {"type": "incoming_call", "call_id": "c1"}, 45, **kw), "sent")
        path, headers, body = Recorder.log[-1]
        self.assertEqual(json.loads(body)["call_id"], "c1"); self.assertEqual(headers["TTL"], "45"); self.assertEqual(headers["Urgency"], "high")
        self.assertEqual(unifiedpush.send(base + "/gone", {}, 45, **kw), "dead"); self.assertEqual(unifiedpush.send(base + "/missing", {}, 45, **kw), "dead")
        self.assertEqual(unifiedpush.send(base + "/boom", {}, 45, **kw), "error")
        srv.shutdown()
    def test_unsafe_and_unreachable_and_oversized(self):
        self.assertEqual(unifiedpush.send("https://127.0.0.1/x", {}, 45), "dead")          # SSRF guard -> registration dropped
        self.assertEqual(unifiedpush.send("https://8.8.8.8:9999/x", {}, 45), "error")        # no route/refused in sandbox -> transient
        self.assertEqual(unifiedpush.send("https://8.8.8.8/x", {"x": "y" * 5000}, 45), "error")
    def test_redirects_are_not_followed(self):
        class R(BaseHTTPRequestHandler):
            def do_POST(self): self.send_response(302); self.send_header("Location", "http://169.254.169.254/"); self.send_header("Content-Length", "0"); self.end_headers()
            def log_message(self, *a): pass
        srv = HTTPServer(("127.0.0.1", 0), R); threading.Thread(target=srv.serve_forever, daemon=True).start()
        self.assertEqual(unifiedpush.send(f"http://127.0.0.1:{srv.server_address[1]}/x", {}, 5, allow_private=True), "error"); srv.shutdown()

class TestHms(unittest.TestCase):
    def client(self, srv):
        b = f"http://127.0.0.1:{srv.server_address[1]}"
        return HmsClient("app1", "cid", "secret", oauth_url=b + "/oauth", push_url=b + "/push/{app_id}")
    def test_success_dead_and_token_reuse(self):
        srv = serve(); c = self.client(srv)
        Recorder.script = {"/oauth": (200, {"access_token": "T1", "expires_in": 3600}), "/push/app1": (200, {"code": "80000000", "msg": "Success"})}
        self.assertEqual(c.send("tok", {"type": "incoming_call", "call_id": "c1"}, 45), "sent")
        push = [x for x in Recorder.log if x[0] == "/push/app1"][-1]
        self.assertEqual(push[1]["Authorization"], "Bearer T1")
        msg = json.loads(push[2])["message"]; self.assertEqual(msg["token"], ["tok"]); self.assertEqual(msg["android"], {"urgency": "HIGH", "ttl": "45s"})
        self.assertEqual(json.loads(msg["data"])["call_id"], "c1")
        Recorder.script["/push/app1"] = (200, {"code": "80300007", "msg": "Invalid token"})
        self.assertEqual(c.send("tok", {}, 45), "dead")
        self.assertEqual(len([x for x in Recorder.log if x[0] == "/oauth"]), 1, "access token must be cached")
        srv.shutdown()
    def test_refreshes_expired_token_once_then_gives_up(self):
        srv = serve(); c = self.client(srv)
        Recorder.script = {"/oauth": (200, {"access_token": "T", "expires_in": 3600}), "/push/app1": (401, {"code": "80200003"})}
        self.assertEqual(c.send("tok", {}, 45), "error")
        self.assertEqual(len([x for x in Recorder.log if x[0] == "/oauth"]), 2); srv.shutdown()
    def test_auth_failure_and_unconfigured(self):
        srv = serve(); Recorder.script = {"/oauth": (401, {"error": "invalid_client"})}
        self.assertEqual(self.client(srv).send("tok", {}, 45), "error"); srv.shutdown()
        self.assertFalse(HmsClient("", "", "").configured)

class TestDispatch(unittest.TestCase):
    def test_summary_semantics(self):
        d = Dispatcher({"fcm": lambda t, data, ttl: {"a": "sent", "b": "dead", "c": "error", "d": "skipped"}[t], "boom": lambda *a: 1 / 0})
        s = d.send_all([("fcm", "a"), ("fcm", "b"), ("fcm", "c"), ("fcm", "d"), ("boom", "x"), ("unknown", "y")], {"type": "t"}, 45)
        self.assertEqual((s.sent, s.dead, s.errors, s.skipped, s.attempted), (1, ["b"], 2, 2, 6))
        self.assertFalse(s.undeliverable)
    def test_undeliverable_only_when_everything_failed_definitively(self):
        d = Dispatcher({"fcm": lambda t, *_: {"dead1": "dead", "err": "error", "skip": "skipped"}[t]})
        self.assertTrue(d.send_all([("fcm", "dead1"), ("fcm", "err")], {}, 45).undeliverable)
        self.assertFalse(d.send_all([("fcm", "dead1"), ("fcm", "skip")], {}, 45).undeliverable)   # unconfigured provider = unknown, keep ringing
        self.assertFalse(Summary().undeliverable)                                                  # no devices at all is handled elsewhere
    def test_payload_is_stamped_for_late_delivery_checks(self):
        seen = {}
        Dispatcher({"fcm": lambda t, data, ttl: seen.update(data) or "sent"}).send_all([("fcm", "t")], {"type": "incoming_call"}, 45)
        self.assertGreater(seen["sent_at"], 1_700_000_000_000); self.assertEqual(seen["ttl"], 45)

class _R:
    def __init__(self, s, d=b"{}"): self.status, self.data, self.headers = s, d, {}

class TestGoogleVerify(unittest.TestCase):
    def test_certs_cached_then_stale_served_when_google_unreachable(self):
        now = [1000.0]; calls = []
        def inner(url, **kw):
            calls.append(url)
            if len(calls) > 1 and fail[0]: raise OSError("network unreachable")
            return _R(200, b'{"kid":"cert"}')
        fail = [False]; r = google_verify.CachingRequest(inner, ttl=3600, stale=86400, clock=lambda: now[0])
        self.assertEqual(r("https://g/certs").data, b'{"kid":"cert"}'); self.assertEqual(r("https://g/certs").status, 200); self.assertEqual(len(calls), 1)
        now[0] += 4000; fail[0] = True                       # cache expired and Google unreachable: serve stale (< 24 h)
        self.assertEqual(r("https://g/certs").data, b'{"kid":"cert"}')
        now[0] += 90000                                       # older than 24 h: must raise, never trust arbitrarily old keys
        with self.assertRaises(OSError): r("https://g/certs")
    def test_non_200_is_not_cached(self):
        r = google_verify.CachingRequest(lambda url, **kw: _R(500), clock=lambda: 0)
        with self.assertRaises(ConnectionError): r("https://g/certs")
    def test_error_classification(self):
        class TransportError(Exception): pass
        def v(exc): return lambda t, req, cid: (_ for _ in ()).throw(exc)
        with self.assertRaises(google_verify.GoogleUnavailable): google_verify.verify("t", "c", None, v(TransportError("dns")))
        with self.assertRaises(google_verify.GoogleUnavailable): google_verify.verify("t", "c", None, v(TimeoutError()))
        with self.assertRaises(google_verify.InvalidGoogleToken): google_verify.verify("t", "c", None, v(ValueError("Token expired")))
        self.assertEqual(google_verify.verify("t", "c", None, lambda t, r, c: {"sub": "1"}), {"sub": "1"})

if __name__ == "__main__": unittest.main()
