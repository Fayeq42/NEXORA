import asyncio
from alembic import context
from sqlalchemy.ext.asyncio import create_async_engine
from app.config import settings
from app.db import Base
from app import models  # noqa
target_metadata = Base.metadata

def run(conn):
    context.configure(connection=conn, target_metadata=target_metadata)
    with context.begin_transaction():
        context.run_migrations()

async def main():
    eng = create_async_engine(settings.database_url)
    async with eng.connect() as c:
        await c.run_sync(run)

asyncio.run(main())
