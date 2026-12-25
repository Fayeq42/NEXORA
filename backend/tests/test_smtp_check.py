"""stdlib tests for tools/smtp_check.py against the local fake SMTP server (loopback only)."""
import importlib.util, os, socketserver, threading, unittest
from tests.test_security_primitives import FakeSmtp
spec = importlib.util.spec_from_file_location("smtpc", os.path.join(os.path.dirname(__file__), "..", "..", "tools", "smtp_check.py"))
sc = importlib.util.module_from_spec(spec); spec.loader.exec_module(sc)

class TestSmtpCheck(unittest.TestCase):
    def server(self):
        s = socketserver.ThreadingTCPServer(("127.0.0.1", 0), FakeSmtp); s.daemon_threads = True; threading.Thread(target=s.serve_forever, daemon=True).start(); return s
    def test_full_stage_chain_to_send(self):
        s = self.server(); r = sc.check("127.0.0.1", s.server_address[1], "none", "u", "p", 3, "to@example.org", "from@example.org"); s.shutdown()
        self.assertEqual([x["stage"] for x in r], ["dns", "tcp", "ehlo", "auth", "send"]); self.assertTrue(all(x["ok"] for x in r))
    def test_starttls_required_but_not_offered_is_a_failure_not_a_pass(self):
        s = self.server(); r = sc.check("127.0.0.1", s.server_address[1], "starttls", "", "", 3); s.shutdown()
        self.assertEqual(r[-1]["stage"], "ehlo"); self.assertTrue(r[-1]["ok"]); self.assertNotIn("starttls", [x["stage"] for x in r])
        import contextlib, io
        with contextlib.redirect_stdout(io.StringIO()): rc = sc.main(["--host", "127.0.0.1", "--port", str(s.server_address[1]), "--tls", "starttls"])
        self.assertEqual(rc, 1)
    def test_closed_port_fails_at_tcp_and_bad_host_at_dns(self):
        self.assertEqual([(x["stage"], x["ok"]) for x in sc.check("127.0.0.1", 1, "none", timeout=2)], [("dns", True), ("tcp", False)])
        self.assertEqual([(x["stage"], x["ok"]) for x in sc.check("no-such-host.invalid", 587, timeout=2)], [("dns", False)])
    def test_plaintext_to_remote_host_refused(self):
        r = sc.check("localhost", 1, "none", timeout=1); self.assertFalse(r[-1]["ok"])

if __name__ == "__main__": unittest.main()
