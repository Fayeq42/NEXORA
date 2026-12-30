import pytest
from starlette.websockets import WebSocketDisconnect
from app import main, push_runtime, google_verify
from app.config import settings
from app.dispatch import Dispatcher

CID = "44444444-aaaa-bbbb-cccc-000000000001"
def invite(ws, cid, to, kind="voice"): ws.send_json({"type": "call.invite", "call_id": cid, "to": to, "kind": kind, "sdp": "v=0 offer"})

def use(monkeypatch, **senders):
    d = Dispatcher(senders); monkeypatch.setattr(push_runtime, "DISPATCHER", d); return d

# ---------- Google availability ----------
def test_google_unreachable_is_503_not_401(client, monkeypatch):
    def boom(token): raise google_verify.GoogleUnavailable("dns failure")
    monkeypatch.setattr(main, "verify_google", boom)
    r = client.post("/auth/google", json={"id_token": "x"})
    assert r.status_code == 503 and r.json()["detail"] == "google_unavailable" and r.headers["retry-after"] == "5"

def test_invalid_google_token_still_401(client):
    assert client.post("/auth/google", json={"id_token": "evil"}).status_code == 401

def test_existing_session_works_without_google(mk, client, monkeypatch):
    a = mk("alice")
    monkeypatch.setattr(main, "verify_google", lambda t: (_ for _ in ()).throw(google_verify.GoogleUnavailable("down")))
    assert client.get("/me", headers=a.h).status_code == 200                                    # access token needs no Google
    r = client.post("/auth/refresh", json={"refresh_token": a.tokens["refresh_token"]})
    assert r.status_code == 200 and r.json()["access_token"]                                    # refresh needs no Google either

# ---------- device registration ----------
def test_register_providers_and_list(mk, client):
    a = mk("alice")
    assert client.post("/devices", json={"fcm_token": "t1"}, headers=a.h).status_code == 200                       # provider defaults to fcm
    assert client.post("/devices", json={"fcm_token": "h1", "provider": "hms"}, headers=a.h).status_code == 200
    assert client.post("/devices", json={"fcm_token": "https://8.8.8.8/up/x", "provider": "unifiedpush"}, headers=a.h).status_code == 200
    assert sorted(d["provider"] for d in client.get("/devices", headers=a.h).json()) == ["fcm", "hms", "unifiedpush"]
    assert client.post("/devices", json={"fcm_token": "x", "provider": "apns"}, headers=a.h).status_code == 422

@pytest.mark.parametrize("url", ["http://8.8.8.8/x", "https://127.0.0.1/x", "https://10.1.2.3/x", "https://169.254.169.254/x", "https://user:p@8.8.8.8/x"])
def test_unifiedpush_endpoint_ssrf_rejected(mk, client, url):
    assert client.post("/devices", json={"fcm_token": url, "provider": "unifiedpush"}, headers=mk("alice").h).status_code == 422

def test_unifiedpush_allowlist(mk, client, monkeypatch):
    monkeypatch.setattr(settings, "unifiedpush_allowed_hosts", "push.example.org")
    assert client.post("/devices", json={"fcm_token": "https://8.8.8.8/x", "provider": "unifiedpush"}, headers=mk("alice").h).status_code == 422

# ---------- call delivery ----------
def test_progress_reports_ws_delivery_and_push_count(mk, client, monkeypatch):
    use(monkeypatch, fcm=lambda t, d, ttl: "sent")
    a, b = mk("alice"), mk("bobby"); b.device()
    with a.ws() as wa, b.ws() as wb:
        invite(wa, CID, b.username)
        assert wb.receive_json()["type"] == "call.invite"
        assert wa.receive_json() == {"type": "call.progress", "call_id": CID, "ws": True, "pushed": 1}

def test_invite_carries_expiry_for_late_push_handling(mk, client):
    a, b = mk("alice"), mk("bobby")
    with a.ws() as wa, b.ws() as wb:
        invite(wa, CID, b.username); inv = wb.receive_json()
        assert inv["expires_at"] - inv["sent_at"] == int(settings.ring_timeout * 1000)

def test_push_only_callee_gets_progress_without_ws(mk, client, monkeypatch):
    use(monkeypatch, fcm=lambda t, d, ttl: "sent")
    a, b = mk("alice"), mk("bobby"); b.device()
    with a.ws() as wa:
        invite(wa, CID, b.username)
        assert wa.receive_json() == {"type": "call.progress", "call_id": CID, "ws": False, "pushed": 1}

def test_all_tokens_dead_means_unreachable_and_tokens_pruned(mk, client, monkeypatch):
    use(monkeypatch, fcm=lambda t, d, ttl: "dead")
    a, b = mk("alice"), mk("bobby"); b.device()
    with a.ws() as wa:
        invite(wa, CID, b.username)
        assert wa.receive_json()["reason"] == "offline"
    assert client.get("/devices", headers=b.h).json() == []                       # expired token removed
    assert client.get("/calls/history", headers=a.h).json()[0]["outcome"] == "missed"

def test_push_errors_for_every_device_is_unreachable_but_unconfigured_keeps_ringing(mk, client, monkeypatch):
    use(monkeypatch, fcm=lambda t, d, ttl: "error")
    a, b = mk("alice"), mk("bobby"); b.device()
    with a.ws() as wa:
        invite(wa, CID, b.username); assert wa.receive_json()["reason"] == "offline"
    use(monkeypatch, fcm=lambda t, d, ttl: "skipped")
    with a.ws() as wa:
        b.device(); invite(wa, "55555555-aaaa-bbbb-cccc-000000000002", b.username)
        assert wa.receive_json()["type"] == "call.progress"

def test_one_working_provider_is_enough(mk, client, monkeypatch):
    use(monkeypatch, fcm=lambda t, d, ttl: "dead", hms=lambda t, d, ttl: "sent")
    a, b = mk("alice"), mk("bobby")
    client.post("/devices", json={"fcm_token": "f", "provider": "fcm"}, headers=b.h); client.post("/devices", json={"fcm_token": "h", "provider": "hms"}, headers=b.h)
    with a.ws() as wa:
        invite(wa, CID, b.username)
        assert wa.receive_json()["pushed"] == 1
    assert [d["provider"] for d in client.get("/devices", headers=b.h).json()] == ["hms"]

def test_cancel_push_carries_missed_flag(mk, client, monkeypatch):
    sent = []; use(monkeypatch, fcm=lambda t, d, ttl: sent.append(d) or "sent")
    a, b = mk("alice"), mk("bobby"); b.device()
    with a.ws() as wa:
        invite(wa, CID, b.username); wa.receive_json()
        wa.send_json({"type": "call.end", "call_id": CID})
    import time; time.sleep(0.2)
    assert [d["type"] for d in sent] == ["incoming_call", "call_cancel"] and sent[1]["missed"] == "1" and sent[1]["sent_at"] >= sent[0]["sent_at"]

def test_connectivity_test_kind_is_a_real_signaled_session(mk, client):
    a, b = mk("alice"), mk("bobby")
    with a.ws() as wa, b.ws() as wb:
        invite(wa, CID, b.username, "test"); assert wb.receive_json()["kind"] == "test"
        wb.send_json({"type": "call.answer", "call_id": CID, "sdp": "answer"}); assert wa.receive_json()["type"] == "call.answer"
        wa.send_json({"type": "call.end", "call_id": CID}); wb.receive_json()
    assert client.get("/calls/history", headers=a.h).json()[0]["kind"] == "test"

# ---------- reconnection / state sync ----------
def test_sync_reports_server_view_and_survives_reconnect(mk, client, monkeypatch):
    monkeypatch.setattr(settings, "reconnect_grace", 5)
    a, b = mk("alice"), mk("bobby")
    with a.ws() as wa:
        with b.ws() as wb:
            invite(wa, CID, b.username); wb.receive_json(); wa.receive_json()
            wb.send_json({"type": "call.answer", "call_id": CID, "sdp": "x"}); wa.receive_json()
        with b.ws() as wb2:                                   # network dropped and recovered
            assert wb2.receive_json() == {"type": "call.sync", "call_id": CID, "state": "answered"}
            wb2.send_json({"type": "call.sync", "call_id": CID}); assert wb2.receive_json()["state"] == "answered"
            wa.send_json({"type": "call.end", "call_id": CID}); wb2.receive_json()
        with b.ws() as wb3:
            wb3.send_json({"type": "call.sync", "call_id": CID}); assert wb3.receive_json()["state"] == "ended"       # ended during outage
            wb3.send_json({"type": "call.sync", "call_id": "99999999-aaaa-bbbb-cccc-000000000009"}); assert wb3.receive_json()["state"] == "unknown"

def test_sync_does_not_leak_other_peoples_calls(mk, client):
    a, b, c = mk("alice"), mk("bobby"), mk("carol")
    with a.ws() as wa, b.ws() as wb, c.ws() as wc:
        invite(wa, CID, b.username); wb.receive_json(); wa.receive_json()
        wc.send_json({"type": "call.sync", "call_id": CID}); assert wc.receive_json()["state"] == "unknown"

def test_late_invite_for_finished_call_is_not_redelivered(mk, client):
    a, b = mk("alice"), mk("bobby"); b.device()
    with a.ws() as wa:
        invite(wa, CID, b.username); wa.receive_json()
        wa.send_json({"type": "call.end", "call_id": CID})
    import time; time.sleep(0.2)
    with b.ws() as wb:                                         # callee reconnects after the call was cancelled
        wb.send_json({"type": "call.sync", "call_id": CID}); assert wb.receive_json()["state"] == "missed"

def test_test_push_uses_registered_providers(mk, client, monkeypatch):
    use(monkeypatch, fcm=lambda t, d, ttl: "sent"); monkeypatch.setattr(push_runtime, "provider_configured", lambda n: True)
    a = mk("alice"); a.device()
    r = client.post("/devices/test-push", headers=a.h).json()
    assert r["configured"] is True and r["attempted"] == 1 and r["providers"]["fcm"]["sent"] == 1
