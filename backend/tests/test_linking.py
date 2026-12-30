import pytest
from tests.conftest import U
from tests.test_email_auth import PW, hdr, link_token, login, outbox, signup, verify

def link_pw(c, u, email="gina.mail@example.org", pw=PW, sub="gina", **kw):
    return c.post("/auth/link/password", json={"google_id_token": f"good:{sub}", "email": email, "password": pw, **kw}, headers=u.h)

def test_google_user_adds_email_login_keeping_everything(client):
    g = U(client, "gina"); other = U(client, "hank")
    client.post(f"/contacts/{other.username}", headers=g.h); client.post(f"/blocks/{other.username}", headers=g.h); client.patch("/me", json={"username": "gina_g", "display_name": "Gina G"}, headers=g.h)
    client.patch("/me/privacy", json={"allow_calls_from": "contacts"}, headers=g.h)
    r = link_pw(client, g); assert r.status_code == 202
    assert login(client, "gina.mail@example.org").status_code == 403                       # not usable until the mailbox is verified
    assert verify(client, link_token(outbox()[-1])).status_code == 200
    t = login(client, "gina.mail@example.org").json(); me = client.get("/me", headers=hdr(t)).json()
    assert me["id"] == g.id and me["username"] == "gina_g" and me["display_name"] == "Gina G"                  # same account, nothing lost
    assert [u["username"] for u in client.get("/contacts", headers=hdr(t)).json()] == [other.username] and client.get("/blocks", headers=hdr(t)).json()[0]["username"] == other.username
    assert client.get("/me/privacy", headers=hdr(t)).json()["allow_calls_from"] == "contacts"
    assert client.get("/me/auth", headers=hdr(t)).json() == {"google": True, "password": True, "email_masked": "g***@example.org", "email_verified": True}
    assert client.post("/auth/google", json={"id_token": "good:gina"}).status_code == 200                      # Google still works

def test_link_requires_fresh_proof_of_the_same_google_account(client):
    g = U(client, "gina"); U(client, "mallory")
    assert link_pw(client, g, sub="mallory").status_code == 403                             # someone else's Google token
    assert client.post("/auth/link/password", json={"google_id_token": "evil", "email": "x@example.org", "password": PW}, headers=g.h).status_code == 401
    assert client.post("/auth/link/password", json={"email": "x@example.org", "password": PW}, headers=g.h).status_code == 422   # a stolen access token alone is not enough
    assert client.post("/auth/link/password", json={"google_id_token": "good:gina", "email": "x@example.org", "password": PW}).status_code == 401
    assert outbox() == []

def test_link_to_address_owned_by_another_account_is_silent_and_never_merges(client):
    signup(client, "taken@example.org"); g = U(client, "gina"); n = len(outbox())
    assert link_pw(client, g, email="taken@example.org").status_code == 202
    assert "token=" not in outbox()[n].get_content() and login(client, "taken@example.org").json()["access_token"]
    assert client.get("/me", headers=hdr(login(client, "taken@example.org").json())).json()["id"] != g.id

def test_link_rules(client):
    g = U(client, "gina"); assert link_pw(client, g, pw="short").status_code == 422 and link_pw(client, g, email="nope").status_code == 422
    assert link_pw(client, g).status_code == 202 and link_pw(client, g, email="other@example.org").status_code == 409

def test_email_user_adds_google(client):
    t = signup(client); h = hdr(t); uid = client.get("/me", headers=h).json()["id"]
    assert client.post("/auth/link/google", json={"id_token": "good:zed", "password": "wrong password here"}, headers=h).status_code == 401
    assert client.post("/auth/link/google", json={"id_token": "good:zed", "password": PW}, headers=h).status_code == 200
    assert client.post("/auth/link/google", json={"id_token": "good:zed2", "password": PW}, headers=h).status_code == 409        # one Google identity per account
    r = client.post("/auth/google", json={"id_token": "good:zed"}).json(); assert r["is_new"] is False
    assert client.get("/me", headers=hdr(r)).json()["id"] == uid

def test_google_identity_that_owns_another_account_is_never_merged(client):
    U(client, "zed"); t = signup(client)
    r = client.post("/auth/link/google", json={"id_token": "good:zed", "password": PW}, headers=hdr(t)); assert r.status_code == 409 and r.json()["detail"] == "google_account_in_use"

def test_unverified_email_account_cannot_link_google(client):
    client.post("/auth/email/register", json={"email": "ali@example.org", "password": PW})
    assert login(client).status_code == 403                                                  # and therefore has no session to link anything with

def test_same_email_on_google_and_password_stays_two_accounts(client):
    g = U(client, "ali")                                    # Google e-mail is ali@example.com
    client.post("/auth/email/register", json={"email": "ali@example.com", "password": PW}); assert "token=" not in outbox()[-1].get_content()
    assert login(client, "ali@example.com").status_code == 401                                # nothing was created or merged
    t = signup(client, "other@example.org"); client.post("/auth/link/google", json={"id_token": "good:newgoogle", "password": PW}, headers=hdr(t))

def test_google_login_hints_existing_email_account_without_merging(client):
    signup(client, "ali@example.com")
    r = client.post("/auth/google", json={"id_token": "good:ali"}).json()                      # new Google user whose verified e-mail equals a password account
    assert r["is_new"] is True and r["existing_email_account"] is True
    assert client.get("/me", headers=hdr(r)).json()["id"] != client.get("/me", headers=hdr(login(client, "ali@example.com").json())).json()["id"]

def test_unlink_rules(client):
    g = U(client, "gina"); link_pw(client, g); verify(client, link_token(outbox()[-1]))
    assert client.request("DELETE", "/auth/link/google", json={"password": "wrong password here"}, headers=g.h).status_code == 401
    r = client.request("DELETE", "/auth/link/google", json={"password": PW}, headers=g.h); assert r.status_code == 200 and client.get("/me", headers=g.h).status_code == 401
    t = login(client, "gina.mail@example.org").json()
    assert client.request("DELETE", "/auth/link/password", json={"id_token": "good:gina"}, headers=hdr(t)).status_code == 409        # last remaining method

def test_delete_account_removes_credentials_and_frees_the_email(client):
    t = signup(client); assert client.delete("/me", headers=hdr(t)).status_code == 200
    assert login(client).status_code == 401; signup(client)
