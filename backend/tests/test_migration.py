import os, sqlite3, tempfile
from alembic import command
from alembic.config import Config
from app.config import settings
from app.db import Base
from app import models  # noqa

def test_initial_migration_creates_every_model_table(monkeypatch):
    path = os.path.join(tempfile.mkdtemp(), "m.db")
    monkeypatch.setattr(settings, "database_url", f"sqlite+aiosqlite:///{path}")
    root = os.path.dirname(os.path.dirname(__file__))
    cfg = Config(os.path.join(root, "alembic.ini")); cfg.set_main_option("script_location", os.path.join(root, "migrations"))
    command.upgrade(cfg, "head")
    tables = {r[0] for r in sqlite3.connect(path).execute("select name from sqlite_master where type='table'")}
    assert set(Base.metadata.tables) <= tables
    for t, m in Base.metadata.tables.items():  # column names must match models
        cols = {r[1] for r in sqlite3.connect(path).execute(f"pragma table_info({t})")}
        assert cols == {c.name for c in m.columns}, t
    command.downgrade(cfg, "base")
