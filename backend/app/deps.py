"""Shared authentication dependencies and session helpers."""
import uuid
from datetime import datetime, timedelta, timezone
from fastapi import Depends, Header, HTTPException
from sqlalchemy import or_, select, update
from sqlalchemy.ext.asyncio import AsyncSession
from .config import settings
from .db import get_db
from .models import PrivacySetting, RefreshSession, User
from .security import decode_access_claims, make_access_token, new_refresh_token
import secrets

def utcnow(): return datetime.now(timezone.utc)
def aware(dt):
    return dt if dt is None or dt.tzinfo else dt.replace(tzinfo=timezone.utc)

def public(u: User) -> dict:  # never includes e-mail
    return {"id": u.id, "username": u.username, "display_name": u.display_name, "avatar_url": u.avatar_url, "status": u.status}

async def session_active(db: AsyncSession, sid: str, uid: str) -> bool:
    q = select(RefreshSession.id).where(or_(RefreshSession.family_id == sid, RefreshSession.id == sid), RefreshSession.user_id == uid, RefreshSession.revoked == False).limit(1)  # noqa: E712
    return (await db.execute(q)).first() is not None

async def auth_claims(db: AsyncSession, token: str) -> tuple[User, str | None]:
    claims = decode_access_claims(token)
    if not claims: raise HTTPException(401, "invalid token")
    uid, sid = claims
    if sid is None and settings.require_sid: raise HTTPException(401, "invalid token")
    if sid is not None and not await session_active(db, sid, uid): raise HTTPException(401, "session ended")
    user = await db.get(User, uid)
    if not user: raise HTTPException(401, "invalid token")
    return user, sid

async def current_user(authorization: str = Header(""), db: AsyncSession = Depends(get_db)) -> User:
    return (await auth_claims(db, authorization.removeprefix("Bearer ").strip()))[0]

async def current_user_sid(authorization: str = Header(""), db: AsyncSession = Depends(get_db)) -> tuple[User, str | None]:
    return await auth_claims(db, authorization.removeprefix("Bearer ").strip())

async def issue_tokens(db: AsyncSession, user_id: str, label: str = "", family_id: str | None = None) -> dict:
    raw, h = new_refresh_token(); fam = family_id or str(uuid.uuid4()); now = utcnow()
    db.add(RefreshSession(user_id=user_id, token_hash=h, expires_at=now + timedelta(days=settings.refresh_days), family_id=fam, created_at=now, last_used_at=now, label=(label or "")[:40]))
    await db.commit()
    return {"access_token": make_access_token(user_id, fam), "refresh_token": raw}

async def revoke_family(db: AsyncSession, family: str, user_id: str):
    await db.execute(update(RefreshSession).where(or_(RefreshSession.family_id == family, RefreshSession.id == family), RefreshSession.user_id == user_id).values(revoked=True))
    await db.commit()

async def revoke_user_sessions(db: AsyncSession, user_id: str, except_family: str | None = None):
    q = update(RefreshSession).where(RefreshSession.user_id == user_id)
    if except_family: q = q.where(RefreshSession.family_id != except_family, RefreshSession.id != except_family)
    await db.execute(q.values(revoked=True)); await db.commit()

async def create_user(db: AsyncSession, display_name: str = "", avatar_url: str | None = None) -> User:
    for _ in range(10):
        name = f"nexora_{secrets.randbelow(10**6):03d}"
        if not (await db.execute(select(User).where(User.username == name))).first(): break
    u = User(username=name, display_name=display_name[:80], avatar_url=avatar_url)
    db.add(u); await db.flush(); db.add(PrivacySetting(user_id=u.id)); return u
