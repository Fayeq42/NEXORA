#!/usr/bin/env python3
"""Staged SMTP check for the machine that SENDS NEXORA's verification/reset e-mail (stdlib only).
  python3 smtp_check.py --host smtp.example.org --port 587 --tls starttls --user USER --password-env SMTP_PASSWORD [--send-to you@example.org --from no-reply@example.org]
Stages: dns -> tcp -> tls/starttls -> ehlo -> auth -> (optional) send. This tests OUR outbound path only. It cannot tell whether the
recipient's provider accepts the mail (SPF/DKIM/DMARC, spam filtering) or whether the recipient can OPEN their mailbox from their own
network; test those separately with real mailboxes (IRAN_CONNECTIVITY_TESTING_GUIDE.md, 'E-mail')."""
import argparse, json, os, smtplib, socket, ssl, sys, time
from email.message import EmailMessage

def check(host, port, tls="starttls", user="", password="", timeout=10.0, send_to="", sender="", insecure=False) -> list[dict]:
    st, smtp = [], None
    def stage(name, fn):
        t0 = time.monotonic()
        try: v = fn(); st.append({"stage": name, "ok": True, "ms": int((time.monotonic() - t0) * 1000), "detail": ""}); return v
        except Exception as e: st.append({"stage": name, "ok": False, "ms": int((time.monotonic() - t0) * 1000), "detail": f"{type(e).__name__}: {e}"[:200]}); raise
    ctx = ssl.create_default_context()
    if insecure: ctx.check_hostname = False; ctx.verify_mode = ssl.CERT_NONE
    try:
        stage("dns", lambda: socket.getaddrinfo(host, port, type=socket.SOCK_STREAM))
        if tls == "ssl": smtp = stage("tls", lambda: smtplib.SMTP_SSL(host, port, timeout=timeout, context=ctx))
        else: smtp = stage("tcp", lambda: smtplib.SMTP(host, port, timeout=timeout))
        stage("ehlo", smtp.ehlo)
        if tls == "starttls":
            if not smtp.has_extn("starttls"): raise RuntimeError("server does not offer STARTTLS")
            stage("starttls", lambda: smtp.starttls(context=ctx)); smtp.ehlo()
        elif tls == "none" and host not in ("127.0.0.1", "localhost", "::1") and not insecure: raise RuntimeError("refusing plaintext SMTP to a remote host")
        if user: stage("auth", lambda: smtp.login(user, password))
        if send_to:
            m = EmailMessage(); m["To"], m["From"], m["Subject"] = send_to, sender or user, "NEXORA SMTP check"; m.set_content("SMTP check from NEXORA tools/smtp_check.py. No action needed.")
            stage("send", lambda: smtp.send_message(m))
    except Exception: pass
    finally:
        try: smtp and smtp.quit()
        except Exception: pass
    return st

def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0]); ap.add_argument("--host", required=True); ap.add_argument("--port", type=int, default=587)
    ap.add_argument("--tls", choices=["starttls", "ssl", "none"], default="starttls"); ap.add_argument("--user", default=""); ap.add_argument("--password-env", default="SMTP_PASSWORD")
    ap.add_argument("--send-to", default=""); ap.add_argument("--from", dest="sender", default=""); ap.add_argument("--timeout", type=float, default=10.0); ap.add_argument("--insecure", action="store_true")
    a = ap.parse_args(argv); st = check(a.host, a.port, a.tls, a.user, os.environ.get(a.password_env, ""), a.timeout, a.send_to, a.sender, a.insecure)
    print(json.dumps(st, indent=2)); return 0 if st and all(s["ok"] for s in st) else 1

if __name__ == "__main__": sys.exit(main())
