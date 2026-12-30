"""Release-audit regression tests: privacy, uploads, push-token handling, log hygiene."""
import logging
from tests.conftest import U
from tests.test_email_auth import PW, hdr, login, outbox, register, signup

def test_blocker_is_invisible_to_the_blocked_user(mk, client):
    a, b = mk("alice"), mk("bobby"); client.post(f"/blocks/{a.username}", headers=b.h)        # bobby blocks alice
    assert client.get(f"/users/{b.username}", headers=a.h).status_code == 404
    assert all(u["username"] != b.username for u in client.get(f"/users/search?q={b.username[:9]}", headers=a.h).json())
    assert client.get(f"/users/{a.username}", headers=b.h).status_code == 200                # the blocker can still see who they blocked

def test_private_fields_never_leak(mk, client):
    a, b = mk("alice"), mk("bobby")
    for body in (client.get(f"/users/{b.username}", headers=a.h).text, client.get("/users/search?q=nexora", headers=a.h).text, client.get("/contacts", headers=a.h).text):
        assert "@example" not in body and "email" not in body.lower() and "password" not in body.lower()
    signup(client); me = client.get("/me", headers=hdr(login(client).json())).text; assert "ali@" not in me

def test_media_is_served_defanged_and_uploads_are_validated(mk, client):
    a = mk("alice"); png = b"\x89PNG\r\n\x1a\n" + b"<script>alert(1)</script>" * 3
    url = client.post("/me/avatar", files={"file": ("x.html", png, "text/html")}, headers=a.h).json()["avatar_url"]
    r = client.get(url); assert url.endswith(".png") and r.headers["x-content-type-options"] == "nosniff" and "sandbox" in r.headers["content-security-policy"]
    assert client.post("/me/avatar", files={"file": ("a.png", b"GIF89a" + b"0" * 20, "image/png")}, headers=a.h).status_code == 415
    assert client.post("/me/avatar", files={"file": ("a.png", b"", "image/png")}, headers=a.h).status_code == 415
    assert client.post("/me/avatar", files={"file": ("a.png", png)}).status_code == 401

def test_device_registration_is_capped_and_tokens_are_not_listed(mk, client, monkeypatch):
    from app.config import settings; monkeypatch.setattr(settings, "max_devices_per_user", 3); a = mk("alice")
    for i in range(6): client.post("/devices", json={"fcm_token": f"tok-{i}"}, headers=a.h)
    ds = client.get("/devices", headers=a.h).json(); assert len(ds) == 3 and "token" not in str(ds) and "tok-" not in str(ds)

def test_logout_can_forget_this_phones_push_token(mk, client):
    a = mk("alice"); client.post("/devices", json={"fcm_token": "tok-a"}, headers=a.h)
    client.post("/auth/logout", json={"refresh_token": a.tokens["refresh_token"], "device_token": "tok-a"}); b = U(client, "alice")
    assert client.get("/devices", headers=b.h).json() == []

def test_push_token_cannot_be_registered_for_unsafe_endpoints(mk, client):
    a = mk("alice")
    for u in ("https://localhost/x", "https://[::1]/x", "http://8.8.8.8/x", "https://metadata.google.internal/x"): assert client.post("/devices", json={"fcm_token": u, "provider": "unifiedpush"}, headers=a.h).status_code == 422

def test_turn_credentials_are_user_bound_time_limited_and_authenticated(mk, client):
    a = mk("alice"); c = client.get("/calls/turn-credentials", headers=a.h).json()["ice_servers"][-1]
    exp, uid = c["username"].split(":"); assert uid == a.id and int(exp) > __import__("time").time() and "@" not in c["username"] and c["credential"]
    assert client.get("/calls/turn-credentials").status_code == 401

def test_logs_contain_no_emails_passwords_or_tokens(client, caplog):
    with caplog.at_level(logging.DEBUG):
        register(client, "secret.person@example.org", "a very private passphrase 7"); login(client, "secret.person@example.org", "a very private passphrase 7")
        client.post("/auth/password/forgot", json={"email": "secret.person@example.org"}); client.post("/auth/google", json={"id_token": "good:zed"})
    # RAW records, before the redaction filter: nothing sensitive may be emitted in the first place
    blob = " ".join(r.getMessage() + str(getattr(r, "extra_fields", "")) for r in caplog.records)
    assert "secret.person" not in blob and "private passphrase" not in blob

def test_validation_errors_do_not_reflect_submitted_values(client):
    r = client.post("/auth/email/login", json={"email": "a@b.co", "password": 12345678901234}); assert r.status_code == 422 and "12345678901234" not in r.text

def test_every_authenticated_route_rejects_anonymous_requests(client):
    for method, path in [("get", "/me"), ("get", "/me/auth"), ("get", "/devices"), ("get", "/contacts"), ("get", "/blocks"), ("get", "/calls/history"), ("get", "/network/config"),
                         ("get", "/auth/sessions"), ("post", "/auth/ws-ticket"), ("post", "/auth/logout-all"), ("post", "/devices/test-push"), ("post", "/me/email/test"), ("get", "/users/someone")]:
        assert getattr(client, method)(path).status_code == 401, path

def test_security_headers_on_auth_pages(client):
    r = client.get("/auth/email/confirm?token=x"); assert r.headers["x-frame-options"] == "DENY" and r.headers["cache-control"] == "no-store"
