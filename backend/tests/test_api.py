import time
import pytest
from app import security, ratelimit
from app.config import settings

def test_google_login_new_then_returning(client):
    r1 = client.post("/auth/google", json={"id_token": "good:alice"}).json()
    r2 = client.post("/auth/google", json={"id_token": "good:alice"}).json()
    assert r1["is_new"] is True and r2["is_new"] is False
    me1 = client.get("/me", headers={"Authorization": f"Bearer {r1['access_token']}"}).json()
    me2 = client.get("/me", headers={"Authorization": f"Bearer {r2['access_token']}"}).json()
    assert me1["id"] == me2["id"] and me1["username"].startswith("nexora_")

def test_invalid_google_token_rejected(client):
    assert client.post("/auth/google", json={"id_token": "evil"}).status_code == 401

def test_invalid_and_missing_jwt(client):
    assert client.get("/me").status_code == 401
    assert client.get("/me", headers={"Authorization": "Bearer nope"}).status_code == 401
    refresh_like = security.make_call_action_token("x", "y")  # wrong token type must not authenticate
    assert client.get("/me", headers={"Authorization": f"Bearer {refresh_like}"}).status_code == 401

def test_email_never_exposed(mk, client):
    a, b = mk("alice"), mk("bobby")
    for body in (client.get("/me", headers=a.h).text, client.get("/users/search?q=nexora", headers=a.h).text,
                 client.get(f"/users/{b.username}", headers=a.h).text):
        assert "@example.com" not in body and "email" not in body

def test_username_uniqueness_and_format(mk, client):
    a, b = mk("alice"), mk("bobby")
    assert client.patch("/me", json={"username": "@Alice_One"}, headers=a.h).json()["username"] == "alice_one"
    assert client.patch("/me", json={"username": "alice_one"}, headers=b.h).status_code == 409
    assert client.patch("/me", json={"username": "bad name!"}, headers=b.h).status_code == 422
    assert client.patch("/me", json={"username": "ab"}, headers=b.h).status_code == 422

def test_refresh_rotation_and_reuse_detection(client):
    t = client.post("/auth/google", json={"id_token": "good:alice"}).json()
    n = client.post("/auth/refresh", json={"refresh_token": t["refresh_token"]})
    assert n.status_code == 200 and n.json()["refresh_token"] != t["refresh_token"]
    assert client.post("/auth/refresh", json={"refresh_token": t["refresh_token"]}).status_code == 401  # reuse
    assert client.post("/auth/refresh", json={"refresh_token": n.json()["refresh_token"]}).status_code == 401  # family revoked

def test_logout_revokes_refresh(client):
    t = client.post("/auth/google", json={"id_token": "good:alice"}).json()
    client.post("/auth/logout", json={"refresh_token": t["refresh_token"]})
    assert client.post("/auth/refresh", json={"refresh_token": t["refresh_token"]}).status_code == 401

def test_delete_account(mk, client):
    a = mk("alice")
    assert client.delete("/me", headers=a.h).status_code == 200
    assert client.get("/me", headers=a.h).status_code == 401

def test_search_respects_privacy_and_escapes_wildcards(mk, client):
    a, b = mk("alice"), mk("bobby")
    assert any(u["username"] == b.username for u in client.get(f"/users/search?q={b.username[:8]}", headers=a.h).json())
    client.patch("/me/privacy", json={"searchable": False}, headers=b.h)
    assert client.get(f"/users/search?q={b.username[:8]}", headers=a.h).json() == []
    assert client.get("/users/search?q=%25_", headers=a.h).json() == []

def test_privacy_validation(mk, client):
    a = mk("alice")
    assert client.patch("/me/privacy", json={"allow_calls_from": "nobody"}, headers=a.h).status_code == 422
    assert client.patch("/me/privacy", json={"allow_calls_from": "contacts"}, headers=a.h).json()["allow_calls_from"] == "contacts"

def test_contacts_and_blocks_idempotent(mk, client):
    a, b = mk("alice"), mk("bobby")
    for _ in range(2):
        assert client.post(f"/contacts/{b.username}", headers=a.h).status_code == 200
        assert client.post(f"/blocks/{b.username}", headers=a.h).status_code == 200
    assert [u["username"] for u in client.get("/contacts", headers=a.h).json()] == [b.username]
    assert client.get(f"/users/{b.username}", headers=a.h).json()["is_blocked"] is True
    client.delete(f"/blocks/{b.username}", headers=a.h)
    assert client.get("/blocks", headers=a.h).json() == []

def test_turn_credentials_endpoint(mk, client):
    a = mk("alice")
    r = client.get("/calls/turn-credentials", headers=a.h).json()
    assert r["ice_servers"][-1]["username"].endswith(f":{a.id}") and r["ice_servers"][-1]["credential"]

def test_avatar_upload_validates_content(mk, client):
    a = mk("alice")
    png = b"\x89PNG\r\n\x1a\n" + b"0" * 50
    ok = client.post("/me/avatar", files={"file": ("a.png", png, "image/png")}, headers=a.h)
    assert ok.status_code == 200 and ok.json()["avatar_url"].startswith("/media/avatars/")
    assert client.get(ok.json()["avatar_url"]).status_code == 200
    assert client.post("/me/avatar", files={"file": ("a.png", b"<html>", "image/png")}, headers=a.h).status_code == 415
    assert client.post("/me/avatar", files={"file": ("a.png", b"\xff\xd8\xff" + b"0" * (2 * 1024 * 1024), "image/jpeg")}, headers=a.h).status_code == 413

def test_rate_limit_returns_429(client, monkeypatch):
    monkeypatch.setattr(settings, "rate_limit_enabled", True)
    codes = [client.post("/auth/google", json={"id_token": "evil"}).status_code for _ in range(12)]
    assert codes[:10] == [401] * 10 and codes[10:] == [429, 429]

def test_security_headers(client):
    r = client.get("/healthz")
    assert r.headers["x-content-type-options"] == "nosniff" and r.headers["cache-control"] == "no-store"
