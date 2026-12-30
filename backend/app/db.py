from sqlalchemy.ext.asyncio import create_async_engine, async_sessionmaker, AsyncSession
from sqlalchemy.orm import DeclarativeBase
from .config import settings

from sqlalchemy.pool import NullPool
_kw = {"poolclass": NullPool} if settings.database_url.startswith("sqlite") else {"pool_pre_ping": True}
engine = create_async_engine(settings.database_url, **_kw)
if settings.database_url.startswith("sqlite"):   # SQLite ignores foreign keys unless asked: tests then behave like PostgreSQL (ON DELETE CASCADE)
    from sqlalchemy import event
    @event.listens_for(engine.sync_engine, "connect")
    def _fk_on(dbapi_conn, _):
        cur = dbapi_conn.cursor(); cur.execute("PRAGMA foreign_keys=ON"); cur.close()
Session = async_sessionmaker(engine, expire_on_commit=False)

class Base(DeclarativeBase):
    pass

async def get_db():
    async with Session() as s:
        yield s
