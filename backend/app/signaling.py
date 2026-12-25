"""WebSocket signaling + call state. Client messages (JSON):
 call.invite {call_id,to,kind,sdp}   call.answer {call_id,sdp}   call.ice {call_id,candidate}
 call.reject {call_id}   call.end {call_id}   call.renegotiate / call.renegotiate_answer {call_id,sdp}
State lives in this process (single-instance); see docs for the scaling limitation."""
import asyncio, logging, time
from datetime import datetime, timezone
from fastapi import WebSocket
from sqlalchemy import select, delete
from .config import settings
from .db import Session
from .models import User, Device, CallRecord, Block, PrivacySetting, Contact
from . import metrics
from . import push_runtime
from .dispatch import Summary
from .ratelimit import hit
from .security import make_call_action_token

log = logging.getLogger("nexora.signaling")
FORWARD_KEYS = ("type", "call_id", "sdp", "candidate", "reason")
def utcnow(): return datetime.now(timezone.utc)

class Hub:
    def __init__(self):
        self.conns: dict[str, WebSocket] = {}
        self.calls: dict[str, dict] = {}      # call_id -> {caller, callee, state, invite}
        self.busy: dict[str, str] = {}        # user_id -> call_id
        self.timers: dict[str, asyncio.Task] = {}
        self.grace: dict[str, asyncio.Task] = {}
        self.sids: dict[str, str] = {}       # user_id -> session family bound to the live socket

    async def send(self, uid, msg) -> bool:
        ws = self.conns.get(uid)
        if not ws:
            return False
        try:
            await ws.send_json(msg)
            return True
        except Exception:
            if self.conns.get(uid) is ws:
                del self.conns[uid]
            return False

    def clear(self, call_id):
        t = self.timers.pop(call_id, None)
        if t and t is not asyncio.current_task():
            t.cancel()
        c = self.calls.pop(call_id, None)
        if c:
            for u in (c["caller"], c["callee"]):
                if self.busy.get(u) == call_id:
                    del self.busy[u]

    async def kick(self, uid: str, except_sid: str | None = None):
        """Close a user's signaling socket after logout / revocation / password change (4401 = re-authenticate)."""
        ws = self.conns.get(uid)
        if ws and (except_sid is None or self.sids.get(uid) != except_sid):
            try: await ws.close(code=4401)
            except Exception: pass

    def pending_invites_for(self, uid):
        return [c["invite"] for c in self.calls.values() if c["callee"] == uid and c["state"] == "ringing"]

hub = Hub()

async def push(db, uid, data, ttl: int | None = None) -> Summary:
    """Send through every registered provider of this user (FCM / Huawei / UnifiedPush); prune tokens reported dead."""
    devs = list((await db.execute(select(Device).where(Device.user_id == uid))).scalars())
    if not devs:
        return Summary()
    summary = await asyncio.to_thread(push_runtime.DISPATCHER.send_all, [(d.provider or "fcm", d.fcm_token) for d in devs], data, ttl or int(settings.ring_timeout))
    if summary.dead:
        await db.execute(delete(Device).where(Device.fcm_token.in_(summary.dead)))
        await db.commit()
    return summary

async def error(uid, detail, cid=None):
    await hub.send(uid, {"type": "error", "detail": detail, **({"call_id": cid} if cid else {})})

async def handle(db, uid: str, m: dict):
    t, cid = m.get("type"), m.get("call_id")
    if not isinstance(t, str) or not isinstance(cid, str) or not 8 <= len(cid) <= 64:
        return await error(uid, "bad message")
    if t == "call.invite":
        return await _invite(db, uid, m)
    if t == "call.sync":
        return await _sync(db, uid, cid)
    call = hub.calls.get(cid)
    if not call or uid not in (call["caller"], call["callee"]):
        return await error(uid, "unknown call", cid)
    is_callee = uid == call["callee"]
    peer = call["caller"] if is_callee else call["callee"]
    rec = await db.get(CallRecord, cid)
    fwd = {k: m[k] for k in FORWARD_KEYS if k in m}
    fwd["from"] = uid

    if t == "call.ice":
        return await hub.send(peer, fwd)
    if t in ("call.renegotiate", "call.renegotiate_answer"):
        if rec.outcome != "answered":
            return await error(uid, "not active", cid)
        return await hub.send(peer, fwd)
    if t == "call.answer":
        if not is_callee or rec.outcome != "ringing" or not isinstance(m.get("sdp"), str):
            return await error(uid, "cannot answer", cid)
        rec.outcome, rec.answered_at, call["state"] = "answered", utcnow(), "answered"
        metrics.inc("nexora_calls_total", outcome="answered")
        tm = hub.timers.pop(cid, None)
        if tm: tm.cancel()
        await db.commit()
        return await hub.send(peer, fwd)
    if t == "call.reject" or (t == "call.end" and is_callee and rec.outcome == "ringing"):
        if not is_callee or rec.outcome != "ringing":
            return await error(uid, "cannot reject", cid)
        rec.outcome, rec.ended_at = "rejected", utcnow()
        metrics.inc("nexora_calls_total", outcome="rejected")
        await db.commit()
        await hub.send(peer, {"type": "call.reject", "call_id": cid, "from": uid})
        return hub.clear(cid)
    if t == "call.end":
        await _end(db, cid, call, rec, by=uid, reason=m.get("reason") if isinstance(m.get("reason"), str) else "hangup")
        return
    await error(uid, "bad type", cid)

async def _sync(db, uid, cid):
    """State synchronisation after a reconnect: tells the client what the server believes about a call."""
    call = hub.calls.get(cid)
    if call and uid in (call["caller"], call["callee"]):
        state = call["state"]
    else:
        rec = await db.get(CallRecord, cid)
        state = rec.outcome if rec and uid in (rec.caller_id, rec.callee_id) else "unknown"
    await hub.send(uid, {"type": "call.sync", "call_id": cid, "state": state})

async def _end(db, cid, call, rec, by, reason):
    peer = call["callee"] if by == call["caller"] else call["caller"]
    missed = rec.outcome == "ringing"       # caller cancelled before answer
    if missed:
        rec.outcome = "missed"; metrics.inc("nexora_calls_total", outcome="missed")
    elif rec.outcome == "answered":
        rec.outcome = "ended"
    rec.ended_at = rec.ended_at or utcnow()
    await db.commit()
    await hub.send(peer, {"type": "call.end", "call_id": cid, "from": by, "reason": reason})
    if missed:
        caller = await db.get(User, call["caller"])
        await push(db, call["callee"], {"type": "call_cancel", "call_id": cid, "missed": "1",
                   "from_username": caller.username, "from_name": caller.display_name})
    hub.clear(cid)

async def _invite(db, uid, m):
    cid = m["call_id"]
    fail = lambda r: hub.send(uid, {"type": "call.failed", "call_id": cid, "reason": r})
    sdp = m.get("sdp")
    if settings.rate_limit_enabled and not await hit(f"rl:invite:{uid}", settings.max_invites_per_min, 60):
        metrics.inc("nexora_rate_limited_total", route="invite")
        return await fail("rate_limited")
    callee = (await db.execute(select(User).where(User.username == str(m.get("to", ""))))).scalar_one_or_none()
    if (not callee or callee.id == uid or m.get("kind") not in ("voice", "video", "test") or cid in hub.calls
            or not isinstance(sdp, str) or len(sdp) > 20000 or await db.get(CallRecord, cid)):
        return await fail("invalid")
    blocked = (await db.execute(select(Block).where(Block.blocker_id == callee.id, Block.blocked_id == uid))).first()
    priv = await db.get(PrivacySetting, callee.id)
    contacts_only = priv and priv.allow_calls_from == "contacts" and not (await db.execute(
        select(Contact).where(Contact.owner_id == callee.id, Contact.contact_id == uid))).first()
    if blocked or contacts_only:
        return await fail("unavailable")
    if callee.id in hub.busy or uid in hub.busy:
        db.add(CallRecord(id=cid, caller_id=uid, callee_id=callee.id, kind=m["kind"], outcome="busy"))
        await db.commit()
        metrics.inc("nexora_calls_total", outcome="busy")
        return await fail("busy")
    has_device = (await db.execute(select(Device.id).where(Device.user_id == callee.id).limit(1))).first()
    if callee.id not in hub.conns and not has_device:
        db.add(CallRecord(id=cid, caller_id=uid, callee_id=callee.id, kind=m["kind"], outcome="missed", ended_at=utcnow()))
        await db.commit()
        metrics.inc("nexora_calls_total", outcome="offline")
        return await fail("offline")
    db.add(CallRecord(id=cid, caller_id=uid, callee_id=callee.id, kind=m["kind"], outcome="ringing"))
    await db.commit()
    caller = await db.get(User, uid)
    now_ms = int(time.time() * 1000)
    invite = {"type": "call.invite", "call_id": cid, "kind": m["kind"], "sdp": sdp, "from": uid,
              "from_username": caller.username, "from_name": caller.display_name, "from_avatar": caller.avatar_url,
              "sent_at": now_ms, "expires_at": now_ms + int(settings.ring_timeout * 1000)}
    hub.calls[cid] = {"caller": uid, "callee": callee.id, "state": "ringing", "invite": invite}
    hub.busy[uid] = hub.busy[callee.id] = cid
    hub.timers[cid] = asyncio.create_task(_ring_timeout(cid))
    delivered = await hub.send(callee.id, invite)
    # Always also push: an Android-suspended app can hold a stale socket. The native receivers ignore the push while
    # the app UI is in the foreground, drop expired/cancelled calls, and de-duplicate by call_id.
    summary = await push(db, callee.id, {"type": "incoming_call", "call_id": cid, "kind": m["kind"],
               "from_username": caller.username, "from_name": caller.display_name,
               "expires_at": invite["expires_at"], "action_token": make_call_action_token(callee.id, cid),
               "decline_url": f"{settings.public_base_url}/calls/{cid}/decline" if settings.public_base_url else ""})
    if not delivered and summary.undeliverable:   # every registered device was reported dead or failed: nobody can be alerted
        rec = await db.get(CallRecord, cid)
        rec.outcome, rec.ended_at = "missed", utcnow()
        await db.commit()
        hub.clear(cid)
        metrics.inc("nexora_calls_total", outcome="undeliverable")
        return await fail("offline")
    await hub.send(uid, {"type": "call.progress", "call_id": cid, "ws": delivered, "pushed": summary.sent})

async def _ring_timeout(cid):
    await asyncio.sleep(settings.ring_timeout)
    call = hub.calls.get(cid)
    if not call:
        return
    async with Session() as db:
        rec = await db.get(CallRecord, cid)
        if not rec or rec.outcome != "ringing":
            return
        rec.outcome, rec.ended_at = "missed", utcnow()
        metrics.inc("nexora_calls_total", outcome="timeout")
        await db.commit()
        caller = await db.get(User, call["caller"])
        await hub.send(call["caller"], {"type": "call.failed", "call_id": cid, "reason": "no_answer"})
        await hub.send(call["callee"], {"type": "call.end", "call_id": cid, "reason": "timeout"})
        await push(db, call["callee"], {"type": "call_cancel", "call_id": cid, "missed": "1",
                   "from_username": caller.username, "from_name": caller.display_name})
    hub.clear(cid)

async def on_connect(uid, ws):
    old = hub.conns.get(uid)
    hub.conns[uid] = ws
    if old is not None and old is not ws:
        try: await old.close(code=4000)
        except Exception: pass
    g = hub.grace.pop(uid, None)
    if g: g.cancel()
    for cid, c in list(hub.calls.items()):   # tell a reconnecting client what the server believes
        if uid in (c["caller"], c["callee"]) and not (uid == c["callee"] and c["state"] == "ringing"):
            await hub.send(uid, {"type": "call.sync", "call_id": cid, "state": c["state"]})
    for inv in hub.pending_invites_for(uid):   # callee woke via push, now connected
        await hub.send(uid, inv)

async def on_disconnect(uid, ws):
    if hub.conns.get(uid) is not ws:
        return  # superseded by a newer connection
    del hub.conns[uid]; hub.sids.pop(uid, None)
    async with Session() as db:
        u = await db.get(User, uid)
        if u:
            u.last_seen = utcnow(); await db.commit()
    cid = hub.busy.get(uid)
    if not cid or cid not in hub.calls:
        return
    call = hub.calls[cid]
    if call["state"] == "ringing" and uid == call["callee"]:
        return  # callee may still answer via push-wake; ring timeout handles the rest
    hub.grace[uid] = asyncio.create_task(_grace_expire(uid, cid))

async def _grace_expire(uid, cid):
    await asyncio.sleep(settings.reconnect_grace if (hub.calls.get(cid) or {}).get("state") == "answered" else 0)
    hub.grace.pop(uid, None)
    call = hub.calls.get(cid)
    if not call or uid in hub.conns:
        return
    async with Session() as db:
        rec = await db.get(CallRecord, cid)
        if rec and rec.outcome in ("ringing", "answered"):
            await _end(db, cid, call, rec, by=uid, reason="peer_disconnected")
