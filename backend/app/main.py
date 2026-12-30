import json, os, re, secrets, time, uuid
from datetime import datetime, timedelta, timezone
from fastapi import FastAPI, Depends, HTTPException, WebSocket, WebSocketDisconnect, Header, UploadFile, File, Request
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field
from sqlalchemy import select, or_, text
from sqlalchemy.ext.asyncio import AsyncSession
from google.oauth2 import id_token as g_id
from google.auth.transport import requests as g_req
from .config import settings
from .db import get_db, Session
from .models import *
from .security import *
from . import ratelimit
from .ratelimit import limit
from . import signaling, metrics, logging_conf, push as push_mod, push_runtime, google_verify, ssrf
import asyncio, hmac, logging
from fastapi import Query, Response
from .push import send_call_push
from .signaling import hub, handle

logging_conf.setup(settings.log_level)
log = logging.getLogger("nexora.api")
_bad = prodcheck.problems({k: getattr(settings, k) for k in ("environment", "jwt_secret", "public_base_url", "database_url", "email_backend", "smtp_host", "smtp_tls", "google_client_id", "turn_secret", "allow_ws_query_token", "rate_limit_enabled", "metrics_token")})
if _bad: raise RuntimeError("Unsafe production configuration:\n - " + "\n - ".join(_bad))
app = FastAPI(title="NEXORA API")
USERNAME_RE = re.compile(r"^[a-z0-9_]{3,32}$")
os.makedirs(os.path.join(settings.media_dir, "avatars"), exist_ok=True)
app.include_router(auth_email.router)
app.mount("/media", StaticFiles(directory=settings.media_dir), name="media")

from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

@app.exception_handler(RequestValidationError)
async def _validation_error(request: Request, exc: RequestValidationError):
    """FastAPI echoes the rejected input by default: that would reflect passwords/tokens in 422 bodies and logs."""
    return JSONResponse({"detail": [{"loc": e["loc"], "msg": e["msg"], "type": e["type"]} for e in exc.errors()]}, status_code=422)

@app.middleware("http")
async def security_and_logging(request: Request, call_next):
    t0, rid = time.monotonic(), uuid.uuid4().hex[:12]
    try:
        resp = await call_next(request)
    except Exception:
        log.exception("unhandled error", extra={"extra_fields": {"rid": rid, "path": request.url.path}})
        from fastapi.responses import JSONResponse
        resp = JSONResponse({"detail": "internal error"}, status_code=500)
    resp.headers.setdefault("X-Content-Type-Options", "nosniff")
    resp.headers.setdefault("Referrer-Policy", "no-referrer")
    resp.headers.setdefault("Strict-Transport-Security", "max-age=31536000; includeSubDomains")
    resp.headers["X-Request-ID"] = rid
    if request.url.path.startswith("/media"):   # user-uploaded files: never executable or embeddable
        resp.headers.setdefault("Content-Security-Policy", "default-src 'none'; sandbox")
        resp.headers.setdefault("Cross-Origin-Resource-Policy", "cross-origin")
    else:
        resp.headers.setdefault("Cache-Control", "no-store")
    if request.url.path not in ("/healthz", "/readyz"):  # path only: query strings may carry tokens
        logging_conf.event(log, "http", rid=rid, method=request.method, path=request.url.path, status=resp.status_code, ms=int((time.monotonic() - t0) * 1000))
    metrics.inc("nexora_http_requests_total", status=f"{resp.status_code // 100}xx")
    return resp

def verify_google(token: str) -> dict:  # patched in tests
    return google_verify.default_verify(token, settings.google_client_id)

from .deps import session_active, current_user, current_user_sid, public, issue_tokens as issue, revoke_family, revoke_user_sessions, aware, utcnow
from . import auth_email, wsticket, prodcheck

async def get_by_username(db, username: str) -> User:
    u = (await db.execute(select(User).where(User.username == username.lower().lstrip("@")))).scalar_one_or_none()
    if not u:
        raise HTTPException(404, "user not found")
    return u

@app.get("/healthz")
async def healthz(db: AsyncSession = Depends(get_db)):
    await db.execute(text("select 1"))
    return {"ok": True, "time": int(time.time())}

@app.get("/readyz")
async def readyz(response: Response, db: AsyncSession = Depends(get_db)):
    out = {"ok": True, "redis": "off"}
    try: await db.execute(text("select 1"))
    except Exception: out["ok"] = False
    if settings.redis_url:
        try: await ratelimit._client().ping(); out["redis"] = "ok"
        except Exception: out["redis"] = "down"
    if not out["ok"]: response.status_code = 503
    return out

@app.get("/metrics")
async def metrics_endpoint(authorization: str = Header("")):
    if not settings.metrics_token: raise HTTPException(404)
    if not hmac.compare_digest(authorization.removeprefix("Bearer ").strip(), settings.metrics_token): raise HTTPException(401)
    return Response(metrics.render({"nexora_ws_active": len(hub.conns), "nexora_calls_active": len(hub.calls)}), media_type="text/plain; version=0.0.4")

# ---------------- auth ----------------
class GoogleLogin(BaseModel):
    id_token: str = Field(max_length=4096)
    label: str = Field("", max_length=40)

@app.post("/auth/google", dependencies=[Depends(limit("auth", 10))])
async def google_login(body: GoogleLogin, db: AsyncSession = Depends(get_db)):
    try:
        claims = verify_google(body.id_token)
    except google_verify.GoogleUnavailable:   # OUR server cannot reach Google: say so instead of "invalid token"
        raise HTTPException(503, "google_unavailable", headers={"Retry-After": "5"})
    except Exception:
        raise HTTPException(401, "invalid google token")
    if not claims.get("email_verified"):
        raise HTTPException(401, "email not verified")
    ident = (await db.execute(select(AuthIdentity).where(AuthIdentity.provider == "google", AuthIdentity.subject == claims["sub"]))).scalar_one_or_none()
    is_new = ident is None
    if ident:
        user_id = ident.user_id
    else:
        for _ in range(10):
            name = f"nexora_{secrets.randbelow(10**6):03d}"
            if not (await db.execute(select(User).where(User.username == name))).first():
                break
        user = User(username=name, display_name=claims.get("name", "")[:80], avatar_url=claims.get("picture"))
        db.add(user); await db.flush()
        db.add_all([AuthIdentity(user_id=user.id, provider="google", subject=claims["sub"], email=claims["email"]), PrivacySetting(user_id=user.id)])
        user_id = user.id
    hint = False
    if is_new:   # never merge by e-mail: only tell the (verified) mailbox owner that an e-mail account exists
        from .emailutil import normalize_email
        c = (await db.execute(select(PasswordCredential).where(PasswordCredential.email == normalize_email(claims["email"])))).scalar_one_or_none()
        hint = bool(c and c.email_verified_at)
    metrics.inc("nexora_auth_total", method="google", result="new" if is_new else "ok")
    return {**await issue(db, user_id, label=body.label), "is_new": is_new, "existing_email_account": hint}

class Refresh(BaseModel):
    refresh_token: str = Field(max_length=200)

async def _session(db, raw):
    return (await db.execute(select(RefreshSession).where(RefreshSession.token_hash == hash_token(raw)))).scalar_one_or_none()

@app.post("/auth/refresh", dependencies=[Depends(limit("refresh", 30))])
async def refresh(body: Refresh, db: AsyncSession = Depends(get_db)):
    s = await _session(db, body.refresh_token)
    if not s:
        raise HTTPException(401, "invalid refresh token")
    fam = s.family_id or s.id
    if s.revoked:   # reuse of a rotated/revoked token => assume theft: end this login (family) everywhere, including its live socket
        await revoke_family(db, fam, s.user_id)
        if hub.sids.get(s.user_id) == fam: await hub.kick(s.user_id)
        metrics.inc("nexora_auth_total", method="refresh", result="reuse_detected")
        raise HTTPException(401, "invalid refresh token")
    if aware(s.expires_at) < utcnow():
        raise HTTPException(401, "invalid refresh token")
    s.revoked = True; s.last_used_at = utcnow()
    return await issue(db, s.user_id, label=s.label or "", family_id=fam)

class LogoutIn(Refresh):
    device_token: str | None = Field(None, max_length=500)   # also forget this phone's push registration

@app.post("/auth/logout")
async def logout(body: LogoutIn, db: AsyncSession = Depends(get_db)):
    """Ends the session immediately: refresh tokens of this login are revoked and access tokens stop working (they are bound to the session)."""
    s = await _session(db, body.refresh_token)
    if s:
        await revoke_family(db, s.family_id or s.id, s.user_id)
        if hub.sids.get(s.user_id) == (s.family_id or s.id): await hub.kick(s.user_id)
        if body.device_token:
            for d in (await db.execute(select(Device).where(Device.fcm_token == body.device_token, Device.user_id == s.user_id))).scalars(): await db.delete(d)
            await db.commit()
    return {"ok": True}

# ---------------- me / profile ----------------
@app.delete("/me")
async def delete_account(user: User = Depends(current_user), db: AsyncSession = Depends(get_db)):
    ws = hub.conns.pop(user.id, None)
    await db.delete(user); await db.commit()
    if ws:
        try: await ws.close(code=4401)
        except Exception: pass
    return {"ok": True}

@app.get("/me")
async def me(user: User = Depends(current_user)):
    return public(user)

class ProfileUpdate(BaseModel):
    username: str | None = None
    display_name: str | None = Field(None, max_length=80)
    status: str | None = Field(None, max_length=140)

@app.patch("/me", dependencies=[Depends(limit("profile", 20))])
async def update_me(body: ProfileUpdate, user: User = Depends(current_user), db: AsyncSession = Depends(get_db)):
    if body.username is not None:
        n = body.username.lower().lstrip("@")
        if not USERNAME_RE.match(n):
            raise HTTPException(422, "username must be 3-32 chars: a-z, 0-9, _")
        if (await db.execute(select(User).where(User.username == n, User.id != user.id))).first():
            raise HTTPException(409, "username taken")
        user.username = n
    if body.display_name is not None: user.display_name = body.display_name
    if body.status is not None: user.status = body.status
    await db.commit()
    return public(user)

IMG_MAGIC = {b"\xff\xd8\xff": "jpg", b"\x89PNG\r\n\x1a\n": "png", b"RIFF": "webp"}

@app.post("/me/avatar", dependencies=[Depends(limit("avatar", 10))])
async def upload_avatar(file: UploadFile = File(...), user: User = Depends(current_user), db: AsyncSession = Depends(get_db)):
    data = await file.read(2 * 1024 * 1024 + 1)
    if len(data) > 2 * 1024 * 1024:
        raise HTTPException(413, "image too large (max 2 MB)")
    ext = next((e for m, e in IMG_MAGIC.items() if data.startswith(m)), None)
    if ext == "webp" and data[8:12] != b"WEBP":
        ext = None
    if not ext:
        raise HTTPException(415, "only JPEG, PNG or WebP images")
    name = f"{uuid.uuid4().hex}.{ext}"
    with open(os.path.join(settings.media_dir, "avatars", name), "wb") as f:
        f.write(data)
    if user.avatar_url and user.avatar_url.startswith("/media/avatars/"):
        try: os.remove(os.path.join(settings.media_dir, "avatars", os.path.basename(user.avatar_url)))
        except OSError: pass
    user.avatar_url = f"/media/avatars/{name}"
    await db.commit()
    return public(user)

class PrivacyIn(BaseModel):
    searchable: bool | None = None
    show_last_seen: bool | None = None
    allow_calls_from: str | None = Field(None, pattern="^(everyone|contacts)$")

async def _privacy(db, uid) -> PrivacySetting:
    p = await db.get(PrivacySetting, uid)
    if not p:
        p = PrivacySetting(user_id=uid); db.add(p); await db.flush()
    return p

def privacy_dict(p): return {"searchable": p.searchable, "show_last_seen": p.show_last_seen, "allow_calls_from": p.allow_calls_from}

@app.get("/me/privacy")
async def get_privacy(user: User = Depends(current_user), db: AsyncSession = Depends(get_db)):
    p = await _privacy(db, user.id); await db.commit()
    return privacy_dict(p)

@app.patch("/me/privacy")
async def set_privacy(body: PrivacyIn, user: User = Depends(current_user), db: AsyncSession = Depends(get_db)):
    p = await _privacy(db, user.id)
    for k, v in body.model_dump(exclude_none=True).items():
        setattr(p, k, v)
    await db.commit()
    return privacy_dict(p)

# ---------------- users / contacts / blocks ----------------
@app.get("/users/search", dependencies=[Depends(limit("search", 30))])
async def search(q: str, user: User = Depends(current_user), db: AsyncSession = Depends(get_db)):
    q = re.sub(r"[^a-z0-9_]", "", q.lower().lstrip("@"))[:32]
    if len(q) < 2: return []
    rows = (await db.execute(select(User).join(PrivacySetting, PrivacySetting.user_id == User.id)
            .where(User.username.startswith(q, autoescape=True), PrivacySetting.searchable == True, User.id != user.id,
                    ~User.id.in_(select(Block.blocker_id).where(Block.blocked_id == user.id)))  # noqa: E712
            .order_by(User.username).limit(20))).scalars()
    return [public(u) for u in rows]

@app.get("/users/{username}")
async def user_details(username: str, user: User = Depends(current_user), db: AsyncSession = Depends(get_db)):
    u = await get_by_username(db, username)
    if (await db.execute(select(Block.id).where(Block.blocker_id == u.id, Block.blocked_id == user.id))).first():
        raise HTTPException(404, "user not found")      # someone who blocked you looks exactly like someone who does not exist
    p = await _privacy(db, u.id)
    is_contact = (await db.execute(select(Contact.id).where(Contact.owner_id == user.id, Contact.contact_id == u.id))).first() is not None
    is_blocked = (await db.execute(select(Block.id).where(Block.blocker_id == user.id, Block.blocked_id == u.id))).first() is not None
    out = {**public(u), "is_contact": is_contact, "is_blocked": is_blocked, "online": u.id in hub.conns and p.show_last_seen}
    if p.show_last_seen and u.last_seen:
        out["last_seen"] = u.last_seen.isoformat()
    return out

@app.get("/contacts")
async def list_contacts(user: User = Depends(current_user), db: AsyncSession = Depends(get_db)):
    rows = (await db.execute(select(User).join(Contact, Contact.contact_id == User.id).where(Contact.owner_id == user.id).order_by(User.display_name))).scalars()
    return [public(u) for u in rows]

@app.post("/contacts/{username}")
async def add_contact(username: str, user: User = Depends(current_user), db: AsyncSession = Depends(get_db)):
    t = await get_by_username(db, username)
    if t.id == user.id: raise HTTPException(422, "cannot add yourself")
    if not (await db.execute(select(Contact.id).where(Contact.owner_id == user.id, Contact.contact_id == t.id))).first():
        db.add(Contact(owner_id=user.id, contact_id=t.id)); await db.commit()
    return {"ok": True}

@app.delete("/contacts/{username}")
async def remove_contact(username: str, user: User = Depends(current_user), db: AsyncSession = Depends(get_db)):
    t = await get_by_username(db, username)
    for c in (await db.execute(select(Contact).where(Contact.owner_id == user.id, Contact.contact_id == t.id))).scalars():
        await db.delete(c)
    await db.commit()
    return {"ok": True}

@app.get("/blocks")
async def list_blocks(user: User = Depends(current_user), db: AsyncSession = Depends(get_db)):
    rows = (await db.execute(select(User).join(Block, Block.blocked_id == User.id).where(Block.blocker_id == user.id))).scalars()
    return [public(u) for u in rows]

@app.post("/blocks/{username}")
async def block(username: str, user: User = Depends(current_user), db: AsyncSession = Depends(get_db)):
    t = await get_by_username(db, username)
    if t.id == user.id: raise HTTPException(422, "cannot block yourself")
    if not (await db.execute(select(Block.id).where(Block.blocker_id == user.id, Block.blocked_id == t.id))).first():
        db.add(Block(blocker_id=user.id, blocked_id=t.id)); await db.commit()
    return {"ok": True}

@app.delete("/blocks/{username}")
async def unblock(username: str, user: User = Depends(current_user), db: AsyncSession = Depends(get_db)):
    t = await get_by_username(db, username)
    for b in (await db.execute(select(Block).where(Block.blocker_id == user.id, Block.blocked_id == t.id))).scalars():
        await db.delete(b)
    await db.commit()
    return {"ok": True}

# ---------------- devices / calls ----------------
class DeviceIn(BaseModel):
    fcm_token: str = Field(max_length=500)   # push token, or the endpoint URL for provider=unifiedpush
    provider: str = Field("fcm", pattern="^(fcm|hms|unifiedpush)$")

@app.post("/devices")
async def register_device(body: DeviceIn, user: User = Depends(current_user), db: AsyncSession = Depends(get_db)):
    if body.provider == "unifiedpush":   # the server will POST to this URL: it must be a public https endpoint
        try: ssrf.validate_endpoint(body.fcm_token, tuple(x.strip() for x in settings.unifiedpush_allowed_hosts.split(",") if x.strip()))
        except ssrf.UnsafeURL as e: raise HTTPException(422, f"unsafe endpoint: {e}")
    d = (await db.execute(select(Device).where(Device.fcm_token == body.fcm_token))).scalar_one_or_none()
    if d: d.user_id, d.provider = user.id, body.provider
    else:
        mine = list((await db.execute(select(Device).where(Device.user_id == user.id).order_by(Device.created_at))).scalars())
        for old in mine[: max(0, len(mine) - settings.max_devices_per_user + 1)]: await db.delete(old)   # cap fan-out per user (oldest registrations dropped)
        db.add(Device(user_id=user.id, fcm_token=body.fcm_token, provider=body.provider))
    await db.commit()
    return {"ok": True}

@app.get("/devices")
async def list_devices(user: User = Depends(current_user), db: AsyncSession = Depends(get_db)):
    rows = (await db.execute(select(Device).where(Device.user_id == user.id))).scalars()
    return [{"id": d.id, "provider": d.provider or "fcm", "registered_at": d.created_at.isoformat() if d.created_at else None} for d in rows]

@app.delete("/devices")
async def unregister_device(body: DeviceIn, user: User = Depends(current_user), db: AsyncSession = Depends(get_db)):
    for d in (await db.execute(select(Device).where(Device.fcm_token == body.fcm_token, Device.user_id == user.id))).scalars():
        await db.delete(d)
    await db.commit()
    return {"ok": True}

def _csv(v: str) -> list[str]: return [x.strip() for x in v.split(",") if x.strip()]

def _ice_servers(user: User) -> tuple[list[dict], int]:
    if not settings.turn_secret or not settings.turn_urls:
        raise HTTPException(503, "TURN not configured")
    c = turn_credentials(user.id)
    stun = _csv(settings.stun_urls)
    return ([{"urls": stun}] if stun else []) + [{"urls": _csv(settings.turn_urls), "username": c["username"], "credential": c["credential"]}], c["ttl"]

@app.get("/calls/turn-credentials", dependencies=[Depends(limit("turn", 30))])
async def turn(user: User = Depends(current_user)):
    servers, ttl = _ice_servers(user)
    return {"ice_servers": servers, "ttl": ttl}

@app.get("/network/config", dependencies=[Depends(limit("netcfg", 30))])
async def network_config(user: User = Depends(current_user)):
    """Everything the client needs to (re)configure connectivity: alternative endpoints + ICE servers."""
    try: servers, ttl = _ice_servers(user)
    except HTTPException: servers, ttl = [], 0
    return {"api_endpoints": _csv(settings.api_endpoints), "signaling_endpoints": _csv(settings.signaling_endpoints),
            "ice_servers": servers, "ttl": ttl, "ice": {"transport_policy": "all", "candidate_pool_size": 2}, "server_time": int(time.time())}

@app.get("/network/probe", dependencies=[Depends(limit("probe", 30))])
async def network_probe(bytes: int = Query(0, ge=0, le=65536), user: User = Depends(current_user)):
    return Response(content=b"\0" * bytes, media_type="application/octet-stream")

class DiagResult(BaseModel):
    ok: bool
    ms: int | None = Field(None, ge=0, le=600000)

class DiagReport(BaseModel):
    network_type: str = Field(max_length=16)
    app_version: str = Field("", max_length=16)
    candidate_types: list[str] = Field(default_factory=list, max_length=8)
    results: dict[str, DiagResult] = Field(default_factory=dict)

@app.post("/network/report", dependencies=[Depends(limit("report", 10))])
async def network_report(body: DiagReport, user: User = Depends(current_user)):
    """Client-submitted connectivity diagnostics, for server-side monitoring. No IPs or credentials are accepted or stored."""
    if len(body.results) > 24 or any(not re.fullmatch(r"[a-z0-9_:.\-]{1,40}", k) for k in body.results):
        raise HTTPException(422, "invalid results")
    for k, r in body.results.items():
        metrics.inc("nexora_diag_checks_total", check=k, ok=str(r.ok).lower())
    logging_conf.event(log, "diag_report", network=body.network_type, version=body.app_version, candidates=body.candidate_types,
                       results={k: [r.ok, r.ms] for k, r in body.results.items()})
    return {"ok": True}

@app.post("/devices/test-push", dependencies=[Depends(limit("testpush", 5))])
async def test_push(user: User = Depends(current_user), db: AsyncSession = Depends(get_db)):
    """Lets the app verify that a push provider actually reaches this device on this network."""
    devs = list((await db.execute(select(Device).where(Device.user_id == user.id))).scalars())
    usable = [d for d in devs if (d.provider or "fcm") == "unifiedpush" or push_runtime.provider_configured(d.provider or "fcm")]
    if not usable:
        return {"configured": False, "attempted": 0}
    s = await signaling.push(db, user.id, {"type": "push_test", "ts": str(int(time.time()))}, ttl=30)
    return {"configured": True, "attempted": s.sent, "providers": s.by_provider}

@app.get("/calls/history")
async def history(user: User = Depends(current_user), db: AsyncSession = Depends(get_db)):
    rows = list((await db.execute(select(CallRecord).where(or_(CallRecord.caller_id == user.id, CallRecord.callee_id == user.id)).order_by(CallRecord.started_at.desc()).limit(100))).scalars())
    peers = {r.callee_id if r.caller_id == user.id else r.caller_id for r in rows}
    users = {u.id: u for u in (await db.execute(select(User).where(User.id.in_(peers)))).scalars()} if peers else {}
    out = []
    for r in rows:
        incoming = r.callee_id == user.id
        p = users.get(r.caller_id if incoming else r.callee_id)
        dur = int((r.ended_at - r.answered_at).total_seconds()) if r.answered_at and r.ended_at else None
        out.append({"id": r.id, "kind": r.kind, "outcome": r.outcome, "incoming": incoming, "started_at": r.started_at.isoformat(),
                    "duration": dur, "peer": public(p) if p else None})
    return out

@app.post("/calls/{call_id}/decline")
async def decline(call_id: str, authorization: str = Header(""), db: AsyncSession = Depends(get_db)):
    """Used by the native Decline button when the Flutter app is not running."""
    parsed = decode_call_action_token(authorization.removeprefix("Bearer ").strip())
    if not parsed or parsed[1] != call_id:
        raise HTTPException(401, "invalid token")
    await handle(db, parsed[0], {"type": "call.reject", "call_id": call_id})
    return {"ok": True}

# ---------------- websocket ----------------
@app.websocket("/ws")
async def ws_endpoint(ws: WebSocket, ticket: str = "", token: str = ""):
    """Auth: a single-use ticket from POST /auth/ws-ticket (default). Legacy ?token= only if ALLOW_WS_QUERY_TOKEN (tokens in URLs get logged by proxies)."""
    ip = ws.client.host if ws.client else "unknown"
    if settings.rate_limit_enabled and not await ratelimit.hit(f"rl:wsconn:{ip}", 60, 60):
        await ws.close(code=1008); return
    uid = sid = None
    if ticket:
        r = wsticket.STORE.redeem(ticket)
        if r: uid, sid = r[0], (r[1] or None)
    elif token and settings.allow_ws_query_token:
        c = decode_access_claims(token)
        if c: uid, sid = c
    if not uid:
        await ws.close(code=4401); return
    async with Session() as _db:   # the session behind the ticket must still be alive and the account must still exist
        if (sid and not await session_active(_db, sid, uid)) or not await _db.get(User, uid):
            await ws.close(code=4401); return
    await ws.accept()
    await signaling.on_connect(uid, ws); hub.sids[uid] = sid or ""
    metrics.inc("nexora_ws_connections_total")
    logging_conf.event(log, "ws_connect")
    window = []
    try:
        while True:
            raw = await ws.receive_text()
            now = time.monotonic()
            window = [t for t in window if now - t < 1.0] + [now]
            if len(raw) > settings.ws_max_bytes:
                await ws.close(code=1009); return
            if len(window) > settings.ws_msgs_per_sec:
                await ws.close(code=1008); return
            try:
                m = json.loads(raw)
                if not isinstance(m, dict): raise ValueError
            except ValueError:
                await signaling.error(uid, "invalid json"); continue
            try:
                async with Session() as db:
                    await handle(db, uid, m)
            except WebSocketDisconnect:
                raise
            except Exception:
                signaling.log.exception("signaling error")
                await signaling.error(uid, "server error")
    except WebSocketDisconnect:
        pass
    finally:
        await signaling.on_disconnect(uid, ws)
