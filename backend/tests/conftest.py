import os, tempfile, asyncio
_d = tempfile.mkdtemp()
os.environ.update(DATABASE_URL=f"sqlite+aiosqlite:///{_d}/t.db", JWT_SECRET="test-secret", RATE_LIMIT_ENABLED="false",
                  MEDIA_DIR=os.path.join(_d, "media"), RING_TIMEOUT="45", EMAIL_BACKEND="memory", PUBLIC_BASE_URL="https://api.test",
                  ARGON2_TIME_COST="1", ARGON2_MEMORY_KIB="1024", ARGON2_PARALLELISM="1")
import pytest
from fastapi.testclient import TestClient
from app import main, ratelimit
from app.config import settings
from app.db import engine, Base
from app.signaling import hub

def _fake_google(token):
    if token.startswith("good:"):
        sub = token.split(":")[1]
        return {"sub": sub, "email": f"{sub}@example.com", "email_verified": True, "name": sub.title()}
    raise ValueError("bad token")

@pytest.fixture
def client(monkeypatch):
    async def reset():
        async with engine.begin() as c:
            await c.run_sync(Base.metadata.drop_all)
            await c.run_sync(Base.metadata.create_all)
    asyncio.run(reset())
    for d in (hub.conns, hub.calls, hub.busy, hub.timers, hub.grace): d.clear()
    ratelimit._mem.clear()
    from app import mailer, wsticket; mailer.OUTBOX.clear(); wsticket.STORE._t.clear()
    monkeypatch.setattr(main, "verify_google", _fake_google)
    monkeypatch.setattr(settings, "turn_secret", "ts")
    monkeypatch.setattr(settings, "turn_urls", "turn:t.example:3478")
    with TestClient(main.app) as c:
        yield c

class U:
    def __init__(self, client, sub):
        r = client.post("/auth/google", json={"id_token": f"good:{sub}"})
        assert r.status_code == 200, r.text
        self.tokens, self.client = r.json(), client
        self.h = {"Authorization": f"Bearer {self.tokens['access_token']}"}
        me = client.get("/me", headers=self.h).json()
        self.id, self.username = me["id"], me["username"]
    def ws(self):
        ticket = self.client.post("/auth/ws-ticket", headers=self.h).json()["ticket"]    # single-use; tokens never appear in URLs
        return self.client.websocket_connect(f"/ws?ticket={ticket}")
    def device(self, tok="fcm-" ):
        self.client.post("/devices", json={"fcm_token": tok + self.id}, headers=self.h)

@pytest.fixture
def mk(client):
    return lambda sub: U(client, sub)
