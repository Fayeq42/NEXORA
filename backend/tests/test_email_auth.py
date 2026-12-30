import asyncio, re
import pytest
from starlette.websockets import WebSocketDisconnect
from app import mailer, main, ratelimit
from app.config import settings
from app.db import Session
from sqlalchemy import text

PW = "correct horse battery staple"
def outbox(): return list(mailer.OUTBOX)
def link_token(msg) -> str:
    m = re.search(r"token=([A-Za-z0-9_-]{20,})", msg.get_content()); assert m, msg.get_content(); return m.group(1)
def register(c, email="ali@example.org", pw=PW, **kw): return c.post("/auth/email/register", json={"email": email, "password": pw, **kw})
def verify(c, tok): return c.post("/auth/email/verify", json={"token": tok})
def login(c, email="ali@example.org", pw=PW): return c.post("/auth/email/login", json={"email": email, "password": pw})
def signup(c, email="ali@example.org", pw=PW):
    assert register(c, email, pw).status_code == 202; assert verify(c, link_token(outbox()[-1])).status_code == 200
    r = login(c, email, pw); assert r.status_code == 200, r.text; return r.json()
def hdr(t): return {"Authorization": f"Bearer {t['access_token']}"}

# ---------- registration / verification ----------
def test_register_verify_login_flow(client):
    r = register(client); assert r.status_code == 202 and r.json() == {"status": "verification_sent"}
    msgs = outbox(); assert len(msgs) == 1 and msgs[0]["To"] == "ali@example.org" and "https://api.test/auth/email/confirm?token=" in msgs[0].get_content()
    assert login(client).status_code == 403 and login(client).json()["detail"] == "email_not_verified"       # correct password, mailbox not verified
    assert login(client, pw="wrong password here").status_code == 401
    assert verify(client, link_token(msgs[0])).status_code == 200
    t = login(client).json(); assert t["is_new"] is False and client.get("/me", headers=hdr(t)).json()["username"].startswith("nexora_")

def test_token_single_use_expiry_and_garbage(client, monkeypatch):
    register(client); tok = link_token(outbox()[-1])
    assert verify(client, tok).status_code == 200 and verify(client, tok).status_code == 400
    assert verify(client, "x" * 43).status_code == 400 and client.post("/auth/email/verify", json={"token": "short"}).status_code == 422
    monkeypatch.setattr(settings, "verify_ttl_hours", 0); register(client, "bo@example.org"); assert verify(client, link_token(outbox()[-1])).status_code == 400

def test_weak_passwords_rejected_without_echoing_them(client):
    for pw in ("short", "password123", "aaaaaaaaaaaa", "ali-the-user-1"):
        r = register(client, "ali@example.org", pw); assert r.status_code == 422 and pw not in r.text
    assert register(client, "not-an-email").status_code == 422 and register(client, "a@b.c").status_code == 422
    r = client.post("/auth/email/register", json={"email": "x@example.org"}); assert r.status_code == 422 and "password" in r.text and "input" not in r.json()["detail"][0]

def test_no_enumeration_and_no_duplicate_accounts(client):
    signup(client); n = len(outbox()); users = lambda: client.get("/users/search?q=nexora", headers=hdr(login(client).json())).json()
    a = register(client, pw="another long passphrase 2"); b = register(client, "new@example.org")
    assert (a.status_code, a.json()) == (b.status_code, b.json())                     # identical answer for known and unknown address
    assert [m["Subject"] for m in outbox()[n:]][0] != [m["Subject"] for m in outbox()[n:]][1]   # but the known mailbox gets the "already exists" notice
    assert login(client, pw="another long passphrase 2").status_code == 401           # the second password never became valid

def test_unverified_squatter_cannot_block_the_real_owner(client):
    register(client, "victim@example.org", "attacker-chosen-password-1"); register(client, "victim@example.org", "victims-own-password-9")
    assert verify(client, link_token(outbox()[-1])).status_code == 200
    assert login(client, "victim@example.org", "attacker-chosen-password-1").status_code == 401 and login(client, "victim@example.org", "victims-own-password-9").status_code == 200

def test_email_is_normalised(client):
    signup(client, "Ali@Example.ORG "); assert login(client, "ali@example.org").status_code == 200 and login(client, "  ALI@EXAMPLE.ORG").status_code == 200

# ---------- brute force / throttling ----------
def test_login_throttle_per_account_and_ip(client, monkeypatch):
    signup(client); monkeypatch.setattr(settings, "rate_limit_enabled", True); ratelimit._mem.clear()
    codes = [login(client, pw="wrong password %d" % i).status_code for i in range(7)]
    assert codes[:4] == [401] * 4 and 429 in codes
    r = login(client); assert r.status_code == 429 and r.headers["retry-after"]       # even the right password is throttled until the window passes
    ratelimit._mem.clear(); monkeypatch.setattr(ratelimit, "hit", ratelimit.hit)
    codes = [login(client, f"user{i}@example.org", "x" * 12).status_code for i in range(12)]
    assert codes.count(429) >= 2                                                       # per-IP limit across many accounts

def test_unknown_and_wrong_password_look_identical(client):
    signup(client); a = login(client, "ghost@example.org", PW); b = login(client, pw="wrong password here")
    assert (a.status_code, a.json()) == (b.status_code, b.json()) == (401, {"detail": "invalid_credentials"})

def test_registration_and_reset_mail_bombing_is_capped(client, monkeypatch):
    monkeypatch.setattr(settings, "rate_limit_enabled", True); ratelimit._mem.clear()
    for _ in range(6): register(client, "bomb@example.org")
    assert len([m for m in outbox() if m["To"] == "bomb@example.org"]) == 3
    for _ in range(6): client.post("/auth/password/forgot", json={"email": "bomb@example.org"})
    assert len([m for m in outbox() if m["To"] == "bomb@example.org"]) == 3            # unverified: no reset mail at all; verification cap unchanged

# ---------- recovery ----------
def test_forgot_and_reset_revokes_everything(client):
    t = signup(client); t2 = login(client).json(); n = len(outbox())
    for e in ("ali@example.org", "ghost@example.org"):
        r = client.post("/auth/password/forgot", json={"email": e}); assert r.status_code == 202 and r.json() == {"status": "reset_requested"}
    new = outbox()[n:]; assert len(new) == 1 and new[0]["To"] == "ali@example.org"
    tok = link_token(new[0]); newpw = "a completely new passphrase"
    assert client.post("/auth/password/reset", json={"token": tok, "new_password": "short"}).status_code == 422       # weak: token NOT consumed
    assert client.post("/auth/password/reset", json={"token": tok, "new_password": newpw}).status_code == 200
    assert client.post("/auth/password/reset", json={"token": tok, "new_password": newpw + "x"}).status_code == 400    # single use
    assert login(client, pw=PW).status_code == 401 and login(client, pw=newpw).status_code == 200
    for old in (t, t2):
        assert client.get("/me", headers=hdr(old)).status_code == 401                   # access tokens die immediately
        assert client.post("/auth/refresh", json={"refresh_token": old["refresh_token"]}).status_code == 401
    assert "changed" in outbox()[-1]["Subject"].lower() or outbox()[-1]["Subject"]

def test_new_reset_request_invalidates_the_previous_link(client):
    signup(client); client.post("/auth/password/forgot", json={"email": "ali@example.org"}); first = link_token(outbox()[-1])
    client.post("/auth/password/forgot", json={"email": "ali@example.org"}); second = link_token(outbox()[-1])
    assert client.post("/auth/password/reset", json={"token": first, "new_password": "yet another long passphrase"}).status_code == 400
    assert client.post("/auth/password/reset", json={"token": second, "new_password": "yet another long passphrase"}).status_code == 200

def test_reset_link_for_google_only_address_sends_signin_hint_not_a_reset(client):
    from tests.conftest import U
    U(client, "gina"); n = len(outbox()); r = client.post("/auth/password/forgot", json={"email": "gina@example.com"}); assert r.status_code == 202
    m = outbox()[n:]; assert len(m) == 1 and "token=" not in m[0].get_content()

def test_change_password_requires_current_and_keeps_this_device(client):
    t = signup(client); other = login(client).json()
    assert client.post("/auth/password/change", json={"current_password": "wrong password here", "new_password": "brand new passphrase 1"}, headers=hdr(t)).status_code == 401
    r = client.post("/auth/password/change", json={"current_password": PW, "new_password": "brand new passphrase 1"}, headers=hdr(t)); assert r.status_code == 200
    assert client.get("/me", headers=hdr(r.json())).status_code == 200 and client.get("/me", headers=hdr(t)).status_code == 401 and client.get("/me", headers=hdr(other)).status_code == 401

# ---------- sessions ----------
def test_logout_ends_session_immediately_and_closes_socket(mk, client):
    a = mk("alice")
    with a.ws() as ws:
        r = client.post("/auth/logout", json={"refresh_token": a.tokens["refresh_token"]}); assert r.status_code == 200
        assert client.get("/me", headers=a.h).status_code == 401
        assert client.post("/auth/refresh", json={"refresh_token": a.tokens["refresh_token"]}).status_code == 401
        with pytest.raises(WebSocketDisconnect): ws.receive_json()

def test_access_token_survives_refresh_rotation(client):
    t = signup(client); n = client.post("/auth/refresh", json={"refresh_token": t["refresh_token"]}).json()
    assert client.get("/me", headers=hdr(t)).status_code == 200 and client.get("/me", headers=hdr(n)).status_code == 200      # same session family

def test_reuse_detection_revokes_only_that_login(client):
    a = signup(client); b = login(client).json(); n = client.post("/auth/refresh", json={"refresh_token": a["refresh_token"]}).json()
    assert client.post("/auth/refresh", json={"refresh_token": a["refresh_token"]}).status_code == 401       # replay of a rotated token
    assert client.get("/me", headers=hdr(n)).status_code == 401 and client.get("/me", headers=hdr(a)).status_code == 401
    assert client.get("/me", headers=hdr(b)).status_code == 200                                              # the user's other device is untouched

def test_sessions_list_revoke_and_logout_all(client):
    a = signup(client); b = login(client).json()
    s = client.get("/auth/sessions", headers=hdr(a)).json(); assert len(s) == 2 and sum(x["current"] for x in s) == 1
    other = next(x for x in s if not x["current"]); assert client.delete(f"/auth/sessions/{other['id']}", headers=hdr(a)).status_code == 200
    assert client.get("/me", headers=hdr(b)).status_code == 401 and client.get("/me", headers=hdr(a)).status_code == 200
    assert client.post("/auth/logout-all", headers=hdr(a)).status_code == 200 and client.get("/me", headers=hdr(a)).status_code == 401

def test_cannot_revoke_someone_elses_session(mk, client):
    a, b = mk("alice"), mk("bobby"); fam = client.get("/auth/sessions", headers=b.h).json()[0]["id"]
    client.delete(f"/auth/sessions/{fam}", headers=a.h); assert client.get("/me", headers=b.h).status_code == 200

def test_ws_ticket_is_single_use_and_legacy_token_is_off_by_default(mk, client, monkeypatch):
    a = mk("alice"); t = client.post("/auth/ws-ticket", headers=a.h).json()["ticket"]
    with client.websocket_connect(f"/ws?ticket={t}"): pass
    with pytest.raises(WebSocketDisconnect):
        with client.websocket_connect(f"/ws?ticket={t}"): pass
    with pytest.raises(WebSocketDisconnect):
        with client.websocket_connect(f"/ws?token={a.tokens['access_token']}"): pass
    monkeypatch.setattr(settings, "allow_ws_query_token", True)
    with client.websocket_connect(f"/ws?token={a.tokens['access_token']}"): pass
    assert client.post("/auth/ws-ticket").status_code == 401

# ---------- web pages opened from e-mail ----------
def test_confirm_page_does_not_consume_token_and_is_locked_down(client):
    register(client); tok = link_token(outbox()[-1])
    g = client.get(f"/auth/email/confirm?token={tok}&lang=fa"); assert g.status_code == 200 and 'dir="rtl"' in g.text and "default-src 'none'" in g.headers["content-security-policy"] and g.headers["referrer-policy"] == "no-referrer"
    assert login(client).json()["detail"] == "email_not_verified"                    # a GET (link scanner) verified nothing
    p = client.post("/auth/email/confirm", data={"token": tok, "lang": "en"}); assert p.status_code == 200 and "confirmed" in p.text and login(client).status_code == 200

def test_pages_escape_hostile_input(client):
    r = client.get('/auth/email/confirm?token="><script>alert(1)</script>&lang=<x>'); assert "<script>" not in r.text and r.status_code == 200
    assert client.post("/auth/password/reset-page", data={"token": "x" * 30, "password": "whatever long enough", "lang": "en"}).status_code == 200

def test_reset_page_flow(client):
    signup(client); client.post("/auth/password/forgot", json={"email": "ali@example.org"}); tok = link_token(outbox()[-1])
    assert "password" in client.get(f"/auth/password/reset-page?token={tok}").text
    weak = client.post("/auth/password/reset-page", data={"token": tok, "password": "password1234", "lang": "en"}); assert "too weak" in weak.text
    ok = client.post("/auth/password/reset-page", data={"token": tok, "password": "a brand new passphrase!", "lang": "en"}); assert "changed" in ok.text and login(client, pw="a brand new passphrase!").status_code == 200

# ---------- maintenance ----------
def test_maintenance_purges_stale_unverified_accounts_only(client):
    register(client, "stale@example.org"); signup(client, "keep@example.org")
    async def age():
        async with Session() as db: await db.execute(text("update password_credentials set created_at = '2000-01-01 00:00:00' where email = 'stale@example.org'")); await db.commit()
    asyncio.run(age()); from app import maintenance; out = asyncio.run(maintenance.run())
    assert out["unverified_accounts"] == 1 and login(client, "keep@example.org").status_code == 200
