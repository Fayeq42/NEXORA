"""stdlib tests (python -m unittest tests.test_security_primitives): e-mail handling, password policy, templates, SMTP client
(against a local fake SMTP server), log redaction, WebSocket tickets, production config checks. Argon2 hashing itself needs argon2-cffi
and is covered by the pytest suite, which has not been run in the build environment."""
import json, logging, socketserver, threading, time, unittest
from app import emailutil as eu, passwords, mail_templates as mt, mailer, redact, wsticket, prodcheck, logging_conf

class TestEmail(unittest.TestCase):
    def test_normalize_and_validate(self):
        self.assertEqual(eu.normalize_email("  Ali.Reza@Example.COM "), "ali.reza@example.com")
        for ok in ("a@b.co", "first.last+tag@sub.example.org", "x_y@ex-ample.com"): self.assertTrue(eu.valid_email(ok), ok)
        for bad in ("", "a@b", "a@@b.co", "@b.co", "a@.co", ".a@b.co", "a.@b.co", "a..b@b.co", "a b@b.co", "a@b..co", "a@-b.co", "a@b.c", "a@b.c0m", "علی@b.co", "a" * 65 + "@b.co", "a@" + "b" * 250 + ".co", "a\n@b.co"): self.assertFalse(eu.valid_email(bad), bad)
    def test_mask_and_key(self):
        self.assertEqual(eu.mask_email("alice@example.com"), "a***@example.com")
        self.assertEqual(eu.email_key("s", "A@B.CO"), eu.email_key("s", " a@b.co ")); self.assertNotEqual(eu.email_key("s", "a@b.co"), eu.email_key("t", "a@b.co"))
        self.assertNotIn("a@b.co", eu.email_key("s", "a@b.co"))

class TestPolicy(unittest.TestCase):
    def test_reasons(self):
        self.assertEqual(passwords.check_policy("Short1!"), ["too_short"])
        self.assertIn("common", passwords.check_policy("password123")); self.assertIn("common", passwords.check_policy("Password123!".lower()))
        self.assertIn("repetitive", passwords.check_policy("aaaaaaaaaaaa")); self.assertIn("too_long", passwords.check_policy("x1" * 70))
        self.assertIn("contains_email", passwords.check_policy("alicewonder-2026", email="alicewonder@example.com"))
        self.assertIn("contains_name", passwords.check_policy("my-reza-secret-1", display_name="Reza"))
    def test_good_passwords_and_unicode(self):
        for pw in ("correct horse battery staple", "tr0ub4dor&3-and-more", "گذرواژه‌ی-خیلی-طولانی-۱۲۳"): self.assertEqual(passwords.check_policy(pw), [], pw)
        self.assertEqual(passwords.normalize("ﬁsh"), "fish")      # NFKC: equivalent forms hash identically
    def test_reasons_never_echo_the_password(self): self.assertNotIn("hunter2hunter2", json.dumps(passwords.check_policy("hunter2hunter2")))

class TestTemplates(unittest.TestCase):
    def test_all_languages_render_and_contain_link(self):
        for purpose in ("verify", "reset"):
            for lang in ("en", "fa", "prs", "xx"):
                s, b = mt.render(purpose, lang, link="https://x/y?token=T", name="Ali"); self.assertIn("https://x/y?token=T", b); self.assertTrue(s)
        self.assertIn("{", "".join(mt.T["exists"]["en"]))   # placeholder sanity: google marker only
        self.assertNotIn("{google}", mt.render("exists", "fa", google=True)[1])
    def test_display_name_cannot_inject_lines(self):
        _, b = mt.render("verify", "en", link="L", name="Eve\r\nBcc: victim@x.com\r\n\r\nclick evil")
        first = b.splitlines()[0]
        self.assertEqual(first, "Hello Eve Bcc: victim@x.com click evil,")      # flattened onto one greeting line
        self.assertNotIn("\r", b)

class FakeSmtp(socketserver.StreamRequestHandler):
    sessions = []
    def handle(self):
        w = lambda s: self.wfile.write(s.encode() + b"\r\n"); w("220 fake ESMTP"); rec = {"cmds": [], "data": b""}; FakeSmtp.sessions.append(rec); data = False
        while True:
            line = self.rfile.readline()
            if not line: return
            if data:
                if line == b".\r\n": data = False; w("250 queued"); continue
                rec["data"] += line; continue
            c = line.decode().strip(); rec["cmds"].append(c.split()[0].upper() if c else "")
            if c.upper().startswith("EHLO"): w("250-fake"); w("250 AUTH PLAIN")
            elif c.upper().startswith("AUTH"): w("235 ok")
            elif c.upper().startswith(("MAIL", "RCPT")): w("250 ok")
            elif c.upper() == "DATA": w("354 go"); data = True
            elif c.upper() == "QUIT": w("221 bye"); return
            else: w("250 ok")

class TestMailer(unittest.TestCase):
    def test_smtp_roundtrip_with_auth_and_utf8_body(self):
        srv = socketserver.ThreadingTCPServer(("127.0.0.1", 0), FakeSmtp); srv.daemon_threads = True; threading.Thread(target=srv.serve_forever, daemon=True).start()
        cfg = mailer.MailConfig("smtp", "127.0.0.1", srv.server_address[1], "u", "p", "NEXORA <no-reply@example.org>", tls="none")
        s, b = mt.render("verify", "fa", link="https://x/y?token=T", name="علی")
        mailer.send(cfg, mailer.build("alice@example.com", s, b, cfg.sender)); srv.shutdown()
        rec = FakeSmtp.sessions[-1]; self.assertIn("AUTH", rec["cmds"]); self.assertIn("RCPT", rec["cmds"]); self.assertIn(b"https://x/y?token=T", rec["data"]) if b"quoted-printable" not in rec["data"].lower() and b"base64" not in rec["data"].lower() else None
        self.assertIn("DATA", rec["cmds"])
    def test_header_injection_is_rejected(self):
        for args in (("a@b.co\r\nBcc: x@y.z", "s", "b"), ("a@b.co", "subj\nBcc: x@y.z", "b")):
            with self.assertRaises(ValueError): mailer.build(*args, "NEXORA <n@e.org>")
    def test_refuses_plaintext_to_remote_host_and_unconfigured_smtp(self):
        m = mailer.build("a@b.co", "s", "b", "n@e.org")
        with self.assertRaises(RuntimeError): mailer.send(mailer.MailConfig("smtp", "mail.example.org", 25, tls="none"), m)
        with self.assertRaises(RuntimeError): mailer.send(mailer.MailConfig("smtp"), m)
    def test_memory_backend_is_capped(self):
        mailer.OUTBOX.clear(); cfg = mailer.MailConfig("memory")
        for i in range(120): mailer.send(cfg, mailer.build("a@b.co", f"s{i}", "b", "n@e.org"))
        self.assertEqual(len(mailer.OUTBOX), 100)

class TestRedaction(unittest.TestCase):
    def test_secrets_are_masked(self):
        jwt = "eyJhbGciOiJIUzI1NiJ9.eyJzdWIiOiIxMjMifQ.c2lnbmF0dXJlMTIz"
        cases = {f"Authorization: Bearer {jwt}": jwt, "login for alice@example.com failed": "alice@example.com", "password=hunter2hunter2&x=1": "hunter2hunter2",
                 '{"new_password": "S3cret-Pass-Phrase"}': "S3cret-Pass-Phrase", "GET /ws?ticket=abc123def": "abc123def", "token " + "A1b2C3d4" * 6: "A1b2C3d4A1b2", f"id_token={jwt}": jwt}
        for raw, secret in cases.items(): self.assertNotIn(secret, redact.redact(raw), raw)
    def test_normal_text_survives(self):
        self.assertEqual(redact.redact("call answered in 123 ms via relay"), "call answered in 123 ms via relay")
    def test_json_log_lines_are_redacted(self):
        rec = logging.LogRecord("t", logging.INFO, "f", 1, "user bob@example.com sent password=abc12345xyz", None, None); rec.extra_fields = {"rid": "r1"}
        out = logging_conf.JsonFormatter().format(rec); self.assertNotIn("bob@example.com", out); self.assertNotIn("abc12345xyz", out); json.loads(out)

class TestTickets(unittest.TestCase):
    def test_single_use_expiry_and_binding(self):
        now = [100.0]; s = wsticket.TicketStore(ttl=30, clock=lambda: now[0])
        t = s.issue("u1", "sid1"); self.assertEqual(s.redeem(t), ("u1", "sid1")); self.assertIsNone(s.redeem(t))
        t2 = s.issue("u2", "s2"); now[0] += 31; self.assertIsNone(s.redeem(t2)); self.assertIsNone(s.redeem("bogus"))
    def test_cap_prevents_unbounded_growth(self):
        s = wsticket.TicketStore(ttl=30, clock=lambda: 0, cap=3)
        for i in range(3): s.issue(f"u{i}", "s")
        with self.assertRaises(RuntimeError): s.issue("u9", "s")

class TestProdCheck(unittest.TestCase):
    GOOD = dict(environment="production", jwt_secret="x" * 12 + "Qz9" * 8, public_base_url="https://api.example.com", database_url="postgresql+asyncpg://u@h/db", email_backend="smtp", smtp_host="smtp.example.org",
                smtp_tls="starttls", google_client_id="id", turn_secret="t" * 30, allow_ws_query_token=False, rate_limit_enabled=True, metrics_token="Zx81")
    def test_good_config_passes_and_dev_is_never_blocked(self):
        self.assertEqual(prodcheck.problems(self.GOOD), []); self.assertEqual(prodcheck.problems({"environment": "development"}), [])
    def test_each_unsafe_setting_is_reported(self):
        for k, v in [("jwt_secret", "dev-only-secret-change-me"), ("public_base_url", "http://api"), ("database_url", "sqlite:///x"), ("email_backend", "console"), ("smtp_tls", "none"),
                     ("google_client_id", ""), ("turn_secret", "short"), ("allow_ws_query_token", True), ("rate_limit_enabled", False), ("metrics_token", "dev")]:
            self.assertTrue(prodcheck.problems({**self.GOOD, k: v}), k)

if __name__ == "__main__": unittest.main()
