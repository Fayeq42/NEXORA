"""stdlib tests for tools/reachability.py against LOCAL servers (loopback): they prove each stage reports correctly,
not that any real Google/Huawei/NEXORA host is reachable."""
import importlib.util, os, shutil, ssl, subprocess, tempfile, threading, unittest
from http.server import BaseHTTPRequestHandler, HTTPServer

spec = importlib.util.spec_from_file_location("reach", os.path.join(os.path.dirname(__file__), "..", "..", "tools", "reachability.py"))
reach = importlib.util.module_from_spec(spec); spec.loader.exec_module(reach)

class H(BaseHTTPRequestHandler):
    def do_GET(self):
        code = 404 if self.path.startswith("/missing") else 200
        self.send_response(code); self.send_header("Content-Length", "2"); self.end_headers(); self.wfile.write(b"ok")
    def log_message(self, *a): pass

@unittest.skipUnless(shutil.which("openssl"), "openssl CLI not available")
class TestStages(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        d = tempfile.mkdtemp()
        subprocess.run(["openssl", "req", "-x509", "-newkey", "rsa:2048", "-nodes", "-keyout", f"{d}/k.pem", "-out", f"{d}/c.pem", "-days", "1", "-subj", "/CN=localhost", "-addext", "subjectAltName=DNS:localhost"], check=True, capture_output=True)
        ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER); ctx.load_cert_chain(f"{d}/c.pem", f"{d}/k.pem")
        cls.srv = HTTPServer(("127.0.0.1", 0), H); cls.srv.socket = ctx.wrap_socket(cls.srv.socket, server_side=True)
        cls.port = cls.srv.server_address[1]; threading.Thread(target=cls.srv.serve_forever, daemon=True).start()
    @classmethod
    def tearDownClass(cls): cls.srv.shutdown()

    def p(self, host="localhost", path="/healthz", verify=False, ok={200}, port=None, family=4):
        return reach.probe(host, port or self.port, path, family, 3, verify, ok)

    def test_all_stages_pass(self):
        r = self.p(); self.assertTrue(r["ok"], r); self.assertEqual([s["stage"] for s in r["stages"]], ["dns", "tcp", "tls", "http"])
    def test_untrusted_certificate_fails_at_tls_not_tcp(self):
        r = self.p(verify=True); self.assertFalse(r["ok"]); self.assertEqual([(s["stage"], s["ok"]) for s in r["stages"]], [("dns", True), ("tcp", True), ("tls", False)])
    def test_unexpected_http_status_fails_at_http_stage(self):
        r = self.p(path="/missing"); self.assertFalse(r["ok"]); self.assertEqual(r["stages"][-1]["stage"], "http"); self.assertIn("404", r["stages"][-1]["detail"])
    def test_closed_port_fails_at_tcp(self):
        r = self.p(port=1); self.assertFalse(r["ok"]); self.assertEqual(r["stages"][-1]["stage"], "tcp")
    def test_unresolvable_host_fails_at_dns(self):
        r = self.p(host="no-such-host.invalid"); self.assertFalse(r["ok"]); self.assertEqual(r["stages"][-1]["stage"], "dns")
    def test_tcp_accept_then_non_tls_peer_is_not_reported_as_success(self):
        import socket
        plain = socket.socket(); plain.bind(("127.0.0.1", 0)); plain.listen(1)
        threading.Thread(target=lambda: (plain.accept()[0].sendall(b"SSH-2.0-not-tls\r\n")), daemon=True).start()
        r = reach.probe("localhost", plain.getsockname()[1], "/", 4, 2, False, None)
        self.assertFalse(r["ok"]); self.assertEqual([(s["stage"], s["ok"]) for s in r["stages"]][:2], [("dns", True), ("tcp", True)]); self.assertFalse(r["stages"][-1]["ok"])
    def test_cli_exit_code_and_json(self):
        out = os.path.join(tempfile.mkdtemp(), "o.json")
        code = reach.main(["--no-defaults", "--insecure", "--family", "4", "--target", f"https://localhost:{self.port}/healthz", "--expect", "200", "--json", out])
        self.assertEqual(code, 0); import json; self.assertEqual(json.load(open(out))["results"][0]["family"], "IPv4")

if __name__ == "__main__": unittest.main()
