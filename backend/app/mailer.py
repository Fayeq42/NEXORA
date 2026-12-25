"""Outgoing e-mail (SMTP over TLS, console and in-memory backends). stdlib only. Never logs addresses or bodies."""
import smtplib, ssl
from dataclasses import dataclass
from email.message import EmailMessage
from email.utils import formataddr

@dataclass
class MailConfig:
    backend: str = "console"            # smtp | console (dev only) | memory (tests)
    host: str = ""; port: int = 587; user: str = ""; password: str = ""
    sender: str = "NEXORA <no-reply@localhost>"
    tls: str = "starttls"               # starttls | ssl | none (loopback/tests only)
    timeout: float = 15.0
    allow_insecure: bool = False

OUTBOX: list[EmailMessage] = []        # memory backend (capped)

def build(to: str, subject: str, body: str, sender: str) -> EmailMessage:
    for v in (to, subject, sender):
        if "\r" in v or "\n" in v: raise ValueError("header injection attempt")
    m = EmailMessage(); m["To"] = to; m["From"] = sender; m["Subject"] = subject
    m["Auto-Submitted"] = "auto-generated"; m.set_content(body, charset="utf-8"); return m

def send(cfg: MailConfig, msg: EmailMessage) -> None:
    if cfg.backend == "memory":
        OUTBOX.append(msg); del OUTBOX[:-100]; return
    if cfg.backend == "console":
        print(f"[mail:console] to={msg['To']} subject={msg['Subject']}\n{msg.get_content()}", flush=True); return
    if cfg.backend != "smtp" or not cfg.host: raise RuntimeError("SMTP is not configured")
    if cfg.tls == "none" and not (cfg.allow_insecure or cfg.host in ("127.0.0.1", "localhost", "::1")):
        raise RuntimeError("refusing to send mail without TLS to a non-loopback host")
    ctx = ssl.create_default_context()
    smtp = smtplib.SMTP_SSL(cfg.host, cfg.port, timeout=cfg.timeout, context=ctx) if cfg.tls == "ssl" else smtplib.SMTP(cfg.host, cfg.port, timeout=cfg.timeout)
    with smtp as s:
        s.ehlo()
        if cfg.tls == "starttls": s.starttls(context=ctx); s.ehlo()
        if cfg.user: s.login(cfg.user, cfg.password)
        s.send_message(msg)
