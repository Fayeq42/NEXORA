"""Housekeeping job (run daily: `python -m app.maintenance`). Purges expired/used e-mail tokens, expired or revoked sessions
and abandoned unverified e-mail registrations. Safe to run repeatedly."""
import asyncio
from datetime import timedelta
from sqlalchemy import delete, or_, select
from .config import settings
from .db import Session
from .deps import utcnow
from .models import EmailToken, PasswordCredential, RefreshSession, User, AuthIdentity

async def run() -> dict:
    now, out = utcnow(), {}
    async with Session() as db:
        r = await db.execute(delete(EmailToken).where(or_(EmailToken.expires_at < now - timedelta(days=1), EmailToken.used_at.is_not(None)))); out["email_tokens"] = r.rowcount
        r = await db.execute(delete(RefreshSession).where(or_(RefreshSession.expires_at < now, RefreshSession.revoked == True)  # noqa: E712
                                                           , RefreshSession.created_at.is_not(None), RefreshSession.created_at < now - timedelta(days=1))); out["sessions"] = r.rowcount
        cutoff = now - timedelta(days=settings.unverified_account_days)
        stale = (await db.execute(select(PasswordCredential.user_id).join(User, User.id == PasswordCredential.user_id)
                 .where(PasswordCredential.email_verified_at.is_(None), PasswordCredential.created_at < cutoff))).scalars().all()
        n = 0
        for uid in stale:      # only accounts that have NO other sign-in method (a Google user with a pending link keeps their account)
            if not (await db.execute(select(AuthIdentity.id).where(AuthIdentity.user_id == uid))).first():
                await db.execute(delete(User).where(User.id == uid)); n += 1
            else:
                await db.execute(delete(PasswordCredential).where(PasswordCredential.user_id == uid))
        out["unverified_accounts"] = n; await db.commit()
    return out

if __name__ == "__main__": print(asyncio.run(run()))
