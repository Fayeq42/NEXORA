"""Optional e-mail + password sign-in, account linking, password recovery and session management.
Security rules: Argon2id hashing; no account enumeration (uniform responses/timing); unverified e-mail never logs in and is never
merged with another account; linking requires fresh proof of the existing method; tokens are single-use, hashed at rest, short-lived;
every password change/reset revokes all sessions and closes sockets."""
import asyncio, hashlib, html, logging, secrets
from datetime import timedelta
from fastapi import APIRouter, BackgroundTasks, Depends, Form, HTTPException, Request
from fastapi.responses import HTMLResponse
from pydantic import BaseModel, Field
from sqlalchemy import delete, func, select
from sqlalchemy.ext.asyncio import AsyncSession
from . import mail_templates, mailer, metrics, passwords, ratelimit, wsticket
from .config import settings
from .db import get_db
from .deps import aware, create_user, current_user, current_user_sid, issue_tokens, revoke_family, revoke_user_sessions, utcnow
from .emailutil import email_key, mask_email, normalize_email, valid_email
from .models import AuthIdentity, EmailToken, PasswordCredential, PrivacySetting, RefreshSession, User
from .signaling import hub

router = APIRouter()
log = logging.getLogger("nexora.auth")
LANG = "^(en|fa|prs)$"

# ---------------- helpers ----------------
def _ip(r: Request) -> str: return r.client.host if r.client else "unknown"
async def _allow(key: str, limit: int, window: int) -> bool:
    return True if not settings.rate_limit_enabled else await ratelimit.hit(key, limit, window)
async def _need(key: str, limit: int, window: int):
    if not await _allow(key, limit, window):
        metrics.inc("nexora_rate_limited_total", route=key.split(":")[1] if ":" in key else key)
        raise HTTPException(429, "too many requests", headers={"Retry-After": str(window)})
def _ek(email: str) -> str: return email_key(settings.jwt_secret, email)

_sems: dict = {}
def _slot():   # bounds concurrent Argon2 work (memory-hard hashing is a DoS lever); one semaphore per event loop
    loop = asyncio.get_running_loop()
    return _sems.setdefault(id(loop), asyncio.Semaphore(4))
async def _hash(pw: str) -> str:
    async with _slot(): return await asyncio.to_thread(passwords.hash_password, pw)
async def _verify(h: str, pw: str) -> bool:
    async with _slot(): return await asyncio.to_thread(passwords.verify_password, h, pw)

def _mail_cfg() -> mailer.MailConfig:
    return mailer.MailConfig(settings.email_backend, settings.smtp_host, settings.smtp_port, settings.smtp_user, settings.smtp_password, settings.mail_from, settings.smtp_tls)

def _send(bg: BackgroundTasks, to: str, purpose: str, lang: str, **kw):
    """Sent after the response (constant response time whether or not a mail is sent). Failures are counted, never reported to the caller, never logged with the address."""
    def job():
        try:
            subject, body = mail_templates.render(purpose, lang, **kw)
            mailer.send(_mail_cfg(), mailer.build(to, subject, body, settings.mail_from)); metrics.inc("nexora_email_total", purpose=purpose, result="sent")
        except Exception:
            metrics.inc("nexora_email_total", purpose=purpose, result="error"); log.warning("email send failed purpose=%s", purpose)
    bg.add_task(job)

def _base() -> str: return (settings.public_base_url or "http://localhost:8000").rstrip("/")
def _th(raw: str) -> str: return hashlib.sha256(raw.encode()).hexdigest()

async def _new_token(db, user_id: str, purpose: str, email: str, ttl: timedelta) -> str:
    now = utcnow()
    for t in (await db.execute(select(EmailToken).where(EmailToken.user_id == user_id, EmailToken.purpose == purpose, EmailToken.used_at.is_(None)))).scalars(): t.used_at = now
    raw = secrets.token_urlsafe(32)
    db.add(EmailToken(user_id=user_id, purpose=purpose, token_hash=_th(raw), email=email, expires_at=now + ttl)); await db.flush(); return raw

async def _peek(db, raw: str, purpose: str) -> EmailToken | None:
    t = (await db.execute(select(EmailToken).where(EmailToken.token_hash == _th(raw)))).scalar_one_or_none()
    return t if t and t.purpose == purpose and t.used_at is None and aware(t.expires_at) > utcnow() else None

async def _cred_by_email(db, email: str): return (await db.execute(select(PasswordCredential).where(PasswordCredential.email == email))).scalar_one_or_none()

def _tokens_out(tokens: dict) -> dict: return {**tokens, "is_new": False}

async def _end_all_sessions(db, user_id: str, except_family: str | None = None):
    await revoke_user_sessions(db, user_id, except_family)
    await hub.kick(user_id, except_sid=except_family)

# ---------------- models ----------------
class RegisterIn(BaseModel):
    email: str = Field(max_length=254); password: str = Field(max_length=256)
    display_name: str = Field("", max_length=80); lang: str = Field("en", pattern=LANG)
class EmailIn(BaseModel):
    email: str = Field(max_length=254); lang: str = Field("en", pattern=LANG)
class TokenIn(BaseModel): token: str = Field(min_length=20, max_length=128)
class LoginIn(BaseModel):
    email: str = Field(max_length=254); password: str = Field(max_length=256); label: str = Field("", max_length=40)
class ResetIn(BaseModel):
    token: str = Field(min_length=20, max_length=128); new_password: str = Field(max_length=256)
class ChangeIn(BaseModel):
    current_password: str = Field(max_length=256); new_password: str = Field(max_length=256); label: str = Field("", max_length=40)
class LinkPasswordIn(BaseModel):
    google_id_token: str = Field(max_length=4096); email: str = Field(max_length=254); password: str = Field(max_length=256); lang: str = Field("en", pattern=LANG)
class LinkGoogleIn(BaseModel):
    id_token: str = Field(max_length=4096); password: str = Field(max_length=256)
class UnlinkIn(BaseModel):
    password: str | None = Field(None, max_length=256); id_token: str | None = Field(None, max_length=4096)

def _weak(reasons): return HTTPException(422, {"code": "weak_password", "reasons": reasons})

async def _google_claims(token: str) -> dict:
    from . import main, google_verify   # late import: tests patch main.verify_google
    try: claims = main.verify_google(token)
    except google_verify.GoogleUnavailable: raise HTTPException(503, "google_unavailable", headers={"Retry-After": "5"})
    except Exception: raise HTTPException(401, "invalid google token")
    if not claims.get("email_verified"): raise HTTPException(401, "email not verified")
    return claims

# ---------------- registration / verification ----------------
@router.post("/auth/email/register", status_code=202)
async def register(body: RegisterIn, request: Request, bg: BackgroundTasks, db: AsyncSession = Depends(get_db)):
    await _need(f"rl:reg-ip:{_ip(request)}", 10, 3600)
    email = normalize_email(body.email)
    if not valid_email(email): raise HTTPException(422, {"code": "invalid_email"})
    reasons = passwords.check_policy(body.password, email, body.display_name)
    if reasons: raise _weak(reasons)
    pw_hash = await _hash(body.password)                 # always hashed, so timing does not depend on whether the e-mail is known
    out = {"status": "verification_sent"}
    if not await _allow(f"rl:reg-mail:{_ek(email)}", 3, 3600): return out     # mail-bomb protection, silent
    cred = await _cred_by_email(db, email)
    google = (await db.execute(select(AuthIdentity).where(AuthIdentity.provider == "google", func.lower(AuthIdentity.email) == email))).first()
    if cred and cred.email_verified_at:
        _send(bg, email, "exists", body.lang); return out
    if google and not cred:                              # NEVER merge by e-mail: tell the mailbox owner how to sign in instead
        _send(bg, email, "exists", body.lang, google=True); return out
    if cred:                                             # unverified squatter or the real owner retrying: the latest registration wins
        cred.password_hash, cred.updated_at = pw_hash, utcnow(); user_id = cred.user_id
        u = await db.get(User, user_id); u.display_name = body.display_name[:80] or u.display_name
    else:
        u = await create_user(db, body.display_name); user_id = u.id
        db.add(PasswordCredential(user_id=user_id, email=email, password_hash=pw_hash))
    raw = await _new_token(db, user_id, "verify", email, timedelta(hours=settings.verify_ttl_hours)); await db.commit()
    _send(bg, email, "verify", body.lang, link=f"{_base()}/auth/email/confirm?token={raw}&lang={body.lang}", name=u.display_name, hours=settings.verify_ttl_hours)
    metrics.inc("nexora_auth_total", method="password", result="registered")
    return out

@router.post("/auth/email/resend", status_code=202)
async def resend(body: EmailIn, request: Request, bg: BackgroundTasks, db: AsyncSession = Depends(get_db)):
    await _need(f"rl:resend-ip:{_ip(request)}", 10, 3600)
    email = normalize_email(body.email)
    if valid_email(email) and await _allow(f"rl:resend-mail:{_ek(email)}", 3, 3600):
        cred = await _cred_by_email(db, email)
        if cred and not cred.email_verified_at:
            raw = await _new_token(db, cred.user_id, "verify", email, timedelta(hours=settings.verify_ttl_hours)); await db.commit()
            u = await db.get(User, cred.user_id)
            _send(bg, email, "verify", body.lang, link=f"{_base()}/auth/email/confirm?token={raw}&lang={body.lang}", name=u.display_name, hours=settings.verify_ttl_hours)
    return {"status": "verification_sent"}

async def _do_verify(db, raw: str) -> bool:
    t = await _peek(db, raw, "verify")
    if not t: return False
    cred = await db.get(PasswordCredential, t.user_id)
    if not cred or cred.email != t.email: return False
    t.used_at = utcnow(); cred.email_verified_at = cred.email_verified_at or utcnow(); await db.commit(); return True

@router.post("/auth/email/verify")
async def verify(body: TokenIn, request: Request, db: AsyncSession = Depends(get_db)):
    await _need(f"rl:verify-ip:{_ip(request)}", 20, 3600)
    if not await _do_verify(db, body.token): raise HTTPException(400, "invalid_or_expired_token")
    return {"ok": True}

# ---------------- sign-in ----------------
@router.post("/auth/email/login")
async def login(body: LoginIn, request: Request, db: AsyncSession = Depends(get_db)):
    email = normalize_email(body.email)
    await _need(f"rl:login-ip:{_ip(request)}", 10, 60)
    await _need(f"rl:login-acct:{_ek(email)}", 5, 900)         # brute-force throttle per account (window, not a permanent lock: no lock-out DoS)
    cred = await _cred_by_email(db, email) if valid_email(email) else None
    ok = await _verify(cred.password_hash if cred else passwords.dummy_hash(), body.password)
    if not cred or not ok:
        metrics.inc("nexora_auth_total", method="password", result="bad_credentials"); raise HTTPException(401, "invalid_credentials")
    if not cred.email_verified_at:
        metrics.inc("nexora_auth_total", method="password", result="unverified"); raise HTTPException(403, "email_not_verified")
    if passwords.needs_rehash(cred.password_hash): cred.password_hash = await _hash(body.password)
    metrics.inc("nexora_auth_total", method="password", result="ok")
    return _tokens_out(await issue_tokens(db, cred.user_id, label=body.label))

# ---------------- recovery ----------------
@router.post("/auth/password/forgot", status_code=202)
async def forgot(body: EmailIn, request: Request, bg: BackgroundTasks, db: AsyncSession = Depends(get_db)):
    await _need(f"rl:forgot-ip:{_ip(request)}", 10, 3600)
    email = normalize_email(body.email)
    if valid_email(email) and await _allow(f"rl:forgot-mail:{_ek(email)}", 3, 3600):
        cred = await _cred_by_email(db, email)
        if cred and cred.email_verified_at:
            raw = await _new_token(db, cred.user_id, "reset", email, timedelta(minutes=settings.reset_ttl_minutes)); await db.commit()
            u = await db.get(User, cred.user_id)
            _send(bg, email, "reset", body.lang, link=f"{_base()}/auth/password/reset-page?token={raw}&lang={body.lang}", name=u.display_name, minutes=settings.reset_ttl_minutes)
        elif not cred:
            google = (await db.execute(select(AuthIdentity.id).where(AuthIdentity.provider == "google", func.lower(AuthIdentity.email) == email))).first()
            if google: _send(bg, email, "exists", body.lang, google=True)
    return {"status": "reset_requested"}          # identical for known, unknown and Google-only addresses

async def _do_reset(db, bg, raw: str, new_pw: str) -> str | None:
    """-> None on success, else an error code. The token is only consumed once the new password is acceptable."""
    t = await _peek(db, raw, "reset")
    if not t: return "invalid_or_expired_token"
    cred = await db.get(PasswordCredential, t.user_id)
    if not cred or cred.email != t.email: return "invalid_or_expired_token"
    reasons = passwords.check_policy(new_pw, cred.email)
    if reasons: return "weak_password:" + ",".join(reasons)
    cred.password_hash = await _hash(new_pw); cred.updated_at = utcnow(); cred.email_verified_at = cred.email_verified_at or utcnow()   # they just proved control of the mailbox
    t.used_at = utcnow(); await db.commit()
    await _end_all_sessions(db, t.user_id)
    u = await db.get(User, t.user_id); _send(bg, cred.email, "changed", "en", name=u.display_name)
    metrics.inc("nexora_auth_total", method="password", result="reset"); return None

@router.post("/auth/password/reset")
async def reset(body: ResetIn, request: Request, bg: BackgroundTasks, db: AsyncSession = Depends(get_db)):
    await _need(f"rl:reset-ip:{_ip(request)}", 10, 3600)
    err = await _do_reset(db, bg, body.token, body.new_password)
    if err and err.startswith("weak_password"): raise _weak(err.split(":")[1].split(","))
    if err: raise HTTPException(400, err)
    return {"ok": True}

@router.post("/auth/password/change")
async def change_password(body: ChangeIn, request: Request, db: AsyncSession = Depends(get_db), cu=Depends(current_user_sid)):
    user, sid = cu
    await _need(f"rl:chpw-user:{user.id}", 5, 900)
    cred = await db.get(PasswordCredential, user.id)
    if not cred: raise HTTPException(409, "no_password_set")
    if not await _verify(cred.password_hash, body.current_password): raise HTTPException(401, "invalid_credentials")
    reasons = passwords.check_policy(body.new_password, cred.email, user.display_name)
    if reasons: raise _weak(reasons)
    cred.password_hash = await _hash(body.new_password); cred.updated_at = utcnow(); await db.commit()
    await _end_all_sessions(db, user.id)
    return _tokens_out(await issue_tokens(db, user.id, label=body.label))      # this device continues with a fresh session

# ---------------- account info, linking, sessions ----------------
@router.get("/me/auth")
async def my_auth(db: AsyncSession = Depends(get_db), user: User = Depends(current_user)):
    cred = await db.get(PasswordCredential, user.id)
    google = (await db.execute(select(AuthIdentity.id).where(AuthIdentity.user_id == user.id, AuthIdentity.provider == "google"))).first() is not None
    return {"google": google, "password": bool(cred), "email_masked": mask_email(cred.email) if cred else None, "email_verified": bool(cred and cred.email_verified_at)}

@router.post("/auth/link/password", status_code=202)
async def link_password(body: LinkPasswordIn, bg: BackgroundTasks, db: AsyncSession = Depends(get_db), user: User = Depends(current_user)):
    """Google user adds e-mail sign-in. Requires a FRESH Google ID token of the same Google account (re-authentication) and a verified mailbox."""
    await _need(f"rl:link-user:{user.id}", 5, 3600)
    claims = await _google_claims(body.google_id_token)
    mine = (await db.execute(select(AuthIdentity.id).where(AuthIdentity.user_id == user.id, AuthIdentity.provider == "google", AuthIdentity.subject == claims["sub"]))).first()
    if not mine: raise HTTPException(403, "google_identity_mismatch")
    if await db.get(PasswordCredential, user.id): raise HTTPException(409, "password_already_set")
    email = normalize_email(body.email)
    if not valid_email(email): raise HTTPException(422, {"code": "invalid_email"})
    reasons = passwords.check_policy(body.password, email, user.display_name)
    if reasons: raise _weak(reasons)
    pw_hash = await _hash(body.password)
    if await _cred_by_email(db, email):                      # taken by another account: never reveal, never merge
        _send(bg, email, "exists", body.lang); return {"status": "verification_sent"}
    db.add(PasswordCredential(user_id=user.id, email=email, password_hash=pw_hash))      # unusable until the mailbox is verified
    raw = await _new_token(db, user.id, "verify", email, timedelta(hours=settings.verify_ttl_hours)); await db.commit()
    _send(bg, email, "verify", body.lang, link=f"{_base()}/auth/email/confirm?token={raw}&lang={body.lang}", name=user.display_name, hours=settings.verify_ttl_hours)
    return {"status": "verification_sent"}

@router.post("/auth/link/google")
async def link_google(body: LinkGoogleIn, db: AsyncSession = Depends(get_db), user: User = Depends(current_user)):
    """E-mail user adds Google. Requires the current password AND a Google ID token; a Google identity that already owns another NEXORA account is never merged."""
    await _need(f"rl:link-user:{user.id}", 5, 3600)
    cred = await db.get(PasswordCredential, user.id)
    if not cred or not cred.email_verified_at: raise HTTPException(409, "verified_password_required")
    if not await _verify(cred.password_hash, body.password): raise HTTPException(401, "invalid_credentials")
    claims = await _google_claims(body.id_token)
    if (await db.execute(select(AuthIdentity.id).where(AuthIdentity.user_id == user.id, AuthIdentity.provider == "google"))).first(): raise HTTPException(409, "google_already_linked")
    other = (await db.execute(select(AuthIdentity).where(AuthIdentity.provider == "google", AuthIdentity.subject == claims["sub"]))).scalar_one_or_none()
    if other: raise HTTPException(409, "google_account_in_use")     # that Google identity has its own account: merging accounts is not supported
    db.add(AuthIdentity(user_id=user.id, provider="google", subject=claims["sub"], email=claims["email"])); await db.commit()
    metrics.inc("nexora_auth_total", method="google", result="linked"); return {"ok": True}

@router.delete("/auth/link/{provider}")
async def unlink(provider: str, body: UnlinkIn, db: AsyncSession = Depends(get_db), cu=Depends(current_user_sid)):
    user, sid = cu
    await _need(f"rl:link-user:{user.id}", 5, 3600)
    cred = await db.get(PasswordCredential, user.id)
    g = list((await db.execute(select(AuthIdentity).where(AuthIdentity.user_id == user.id, AuthIdentity.provider == "google"))).scalars())
    if provider == "google":
        if not (cred and cred.email_verified_at): raise HTTPException(409, "last_sign_in_method")
        if not body.password or not await _verify(cred.password_hash, body.password): raise HTTPException(401, "invalid_credentials")
        for i in g: await db.delete(i)
    elif provider == "password":
        if not g: raise HTTPException(409, "last_sign_in_method")
        claims = await _google_claims(body.id_token or "")
        if not any(i.subject == claims["sub"] for i in g): raise HTTPException(403, "google_identity_mismatch")
        if cred: await db.delete(cred)
    else: raise HTTPException(404, "unknown provider")
    await db.commit(); await _end_all_sessions(db, user.id)
    return _tokens_out(await issue_tokens(db, user.id))

@router.get("/auth/sessions")
async def sessions(db: AsyncSession = Depends(get_db), cu=Depends(current_user_sid)):
    user, sid = cu; fams: dict = {}
    for r in (await db.execute(select(RefreshSession).where(RefreshSession.user_id == user.id, RefreshSession.revoked == False))).scalars():   # noqa: E712
        f = r.family_id or r.id; cur = fams.get(f)
        if not cur or (r.created_at and aware(r.created_at) > aware(cur["created_at"] or r.created_at)): fams[f] = {"id": f, "label": r.label or "", "created_at": r.created_at, "last_used_at": r.last_used_at, "current": f == sid}
    return [{**v, "created_at": v["created_at"].isoformat() if v["created_at"] else None, "last_used_at": v["last_used_at"].isoformat() if v["last_used_at"] else None} for v in fams.values()]

@router.delete("/auth/sessions/{family}")
async def revoke_session(family: str, db: AsyncSession = Depends(get_db), cu=Depends(current_user_sid)):
    user, sid = cu
    await revoke_family(db, family, user.id)
    if hub.sids.get(user.id) == family: await hub.kick(user.id)      # close the revoked device's live socket
    return {"ok": True}

@router.post("/auth/logout-all")
async def logout_all(db: AsyncSession = Depends(get_db), user: User = Depends(current_user)):
    await _end_all_sessions(db, user.id); return {"ok": True}

@router.post("/auth/ws-ticket")
async def ws_ticket(cu=Depends(current_user_sid)):
    user, sid = cu
    wsticket.STORE.ttl = settings.ws_ticket_ttl
    try: return {"ticket": wsticket.STORE.issue(user.id, sid or ""), "expires_in": settings.ws_ticket_ttl}
    except RuntimeError: raise HTTPException(503, "busy")

@router.post("/me/email/test", status_code=202)
async def email_test(bg: BackgroundTasks, db: AsyncSession = Depends(get_db), user: User = Depends(current_user)):
    """Lets a password-account user check that mail from our server reaches them (separate from sign-in)."""
    await _need(f"rl:mailtest-user:{user.id}", 3, 86400)
    cred = await db.get(PasswordCredential, user.id)
    if not cred or not cred.email_verified_at: raise HTTPException(409, "verified_password_required")
    _send(bg, cred.email, "test", "en"); return {"status": "sent"}

# ---------------- web pages opened from e-mail (no JavaScript, strict CSP; a POST is needed so link scanners cannot consume tokens) ----------------
_TXT = {
 "en": dict(c_title="Confirm your e-mail", c_btn="Confirm e-mail", ok="Your e-mail address is confirmed. You can now sign in to NEXORA.", bad="This link is invalid or has expired. Request a new one in the app.",
            r_title="Choose a new password", r_btn="Change password", pw="New password (at least 10 characters)", rok="Your password was changed. Sign in again in the app.", weak="That password is too weak or too common. Choose a longer one."),
 "fa": dict(c_title="تأیید ایمیل", c_btn="تأیید ایمیل", ok="نشانی ایمیل شما تأیید شد. اکنون می‌توانید وارد نکسورا شوید.", bad="این پیوند نامعتبر است یا منقضی شده. در برنامه پیوند جدید بخواهید.",
            r_title="انتخاب گذرواژه جدید", r_btn="تغییر گذرواژه", pw="گذرواژه جدید (حداقل ۱۰ نویسه)", rok="گذرواژه شما تغییر کرد. در برنامه دوباره وارد شوید.", weak="این گذرواژه ضعیف یا رایج است. گذرواژه طولانی‌تری انتخاب کنید."),
}
_TXT["prs"] = {**_TXT["fa"], "bad": "این لینک نامعتبر است یا منقضی شده. در برنامه لینک جدید بخواهید.", "r_title": "انتخاب رمز عبور جدید", "r_btn": "تغییر رمز عبور", "pw": "رمز عبور جدید (حداقل ۱۰ حرف)", "rok": "رمز عبور شما تغییر کرد. در برنامه دوباره وارد شوید.", "weak": "این رمز عبور ضعیف یا رایج است. رمز طولانی‌تر انتخاب کنید."}
_HEAD = {"Content-Security-Policy": "default-src 'none'; style-src 'unsafe-inline'; form-action 'self'; frame-ancestors 'none'; base-uri 'none'", "Referrer-Policy": "no-referrer", "Cache-Control": "no-store", "X-Frame-Options": "DENY"}

def _page(lang: str, title: str, msg: str = "", form: str = "") -> HTMLResponse:
    rtl = lang in ("fa", "prs")
    h = f'<!doctype html><html lang="{html.escape(lang)}" dir="{"rtl" if rtl else "ltr"}"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>{html.escape(title)}</title>' \
        '<style>body{font-family:system-ui,sans-serif;background:#0A1128;color:#eaf2ff;max-width:28rem;margin:3rem auto;padding:0 1rem}input,button{width:100%;font-size:1rem;padding:.8rem;border-radius:.6rem;border:0;margin:.4rem 0}button{background:#2F6BFF;color:#fff}h1{color:#22D3EE}</style>' \
        f'<h1>NEXORA</h1><h2>{html.escape(title)}</h2><p>{html.escape(msg)}</p>{form}</html>'
    return HTMLResponse(h, headers=_HEAD)
def _lang(l: str) -> str: return l if l in _TXT else "en"

@router.get("/auth/email/confirm", response_class=HTMLResponse)
async def confirm_page(token: str = "", lang: str = "en"):
    t = _TXT[_lang(lang)]
    return _page(_lang(lang), t["c_title"], form=f'<form method="post" action="/auth/email/confirm"><input type="hidden" name="token" value="{html.escape(token[:128])}"><input type="hidden" name="lang" value="{_lang(lang)}"><button>{html.escape(t["c_btn"])}</button></form>')

@router.post("/auth/email/confirm", response_class=HTMLResponse)
async def confirm_submit(request: Request, token: str = Form(""), lang: str = Form("en"), db: AsyncSession = Depends(get_db)):
    await _need(f"rl:verify-ip:{_ip(request)}", 20, 3600); t = _TXT[_lang(lang)]
    ok = len(token) >= 20 and await _do_verify(db, token[:128])
    return _page(_lang(lang), t["c_title"], t["ok"] if ok else t["bad"])

@router.get("/auth/password/reset-page", response_class=HTMLResponse)
async def reset_page(token: str = "", lang: str = "en"):
    t = _TXT[_lang(lang)]
    return _page(_lang(lang), t["r_title"], form=f'<form method="post" action="/auth/password/reset-page"><input type="hidden" name="token" value="{html.escape(token[:128])}"><input type="hidden" name="lang" value="{_lang(lang)}"><input type="password" name="password" minlength="10" maxlength="128" placeholder="{html.escape(t["pw"])}" autocomplete="new-password" required><button>{html.escape(t["r_btn"])}</button></form>')

@router.post("/auth/password/reset-page", response_class=HTMLResponse)
async def reset_submit(request: Request, bg: BackgroundTasks, token: str = Form(""), password: str = Form(""), lang: str = Form("en"), db: AsyncSession = Depends(get_db)):
    await _need(f"rl:reset-ip:{_ip(request)}", 10, 3600); t = _TXT[_lang(lang)]
    err = await _do_reset(db, bg, token[:128], password[:256]) if len(token) >= 20 else "invalid_or_expired_token"
    if err is None: return _page(_lang(lang), t["r_title"], t["rok"])
    if err.startswith("weak_password"):
        return _page(_lang(lang), t["r_title"], t["weak"], form=f'<form method="post" action="/auth/password/reset-page"><input type="hidden" name="token" value="{html.escape(token[:128])}"><input type="hidden" name="lang" value="{_lang(lang)}"><input type="password" name="password" minlength="10" maxlength="128" placeholder="{html.escape(t["pw"])}" autocomplete="new-password" required><button>{html.escape(t["r_btn"])}</button></form>')
    return _page(_lang(lang), t["r_title"], t["bad"])
