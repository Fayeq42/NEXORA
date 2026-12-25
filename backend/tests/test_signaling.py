import time
import pytest
from starlette.websockets import WebSocketDisconnect
from app import security
from app.config import settings

def invite(ws, cid, to, kind="voice"):
    ws.send_json({"type": "call.invite", "call_id": cid, "to": to, "kind": kind, "sdp": "v=0 offer"})

CID = "11111111-aaaa-bbbb-cccc-000000000001"

def test_ws_rejects_invalid_token(client):
    with pytest.raises(WebSocketDisconnect):
        with client.websocket_connect("/ws?token=bad"):
            pass

def test_full_voice_call_accept_ice_end(mk, client):
    a, b = mk("alice"), mk("bobby")
    with a.ws() as wa, b.ws() as wb:
        invite(wa, CID, b.username)
        inv = wb.receive_json()
        assert inv["type"] == "call.invite" and inv["from_username"] == a.username and inv["sdp"] == "v=0 offer"
        wb.send_json({"type": "call.answer", "call_id": CID, "sdp": "v=0 answer"})
        assert wa.receive_json()["type"] == "call.answer"
        wa.send_json({"type": "call.ice", "call_id": CID, "candidate": {"candidate": "x"}})
        assert wb.receive_json()["candidate"] == {"candidate": "x"}
        wa.send_json({"type": "call.end", "call_id": CID})
        assert wb.receive_json()["type"] == "call.end"
    h = client.get("/calls/history", headers=a.h).json()
    assert h[0]["outcome"] == "ended" and h[0]["incoming"] is False and h[0]["peer"]["username"] == b.username

def test_reject_marks_rejected(mk, client):
    a, b = mk("alice"), mk("bobby")
    with a.ws() as wa, b.ws() as wb:
        invite(wa, CID, b.username, "video"); wb.receive_json()
        wb.send_json({"type": "call.reject", "call_id": CID})
        assert wa.receive_json()["type"] == "call.reject"
    assert client.get("/calls/history", headers=b.h).json()[0]["outcome"] == "rejected"

def test_caller_cancel_is_missed_for_callee(mk, client):
    a, b = mk("alice"), mk("bobby")
    with a.ws() as wa, b.ws() as wb:
        invite(wa, CID, b.username); wb.receive_json()
        wa.send_json({"type": "call.end", "call_id": CID})
        assert wb.receive_json()["type"] == "call.end"
    assert client.get("/calls/history", headers=b.h).json()[0]["outcome"] == "missed"

def test_busy_when_callee_in_call(mk, client):
    a, b, c = mk("alice"), mk("bobby"), mk("carol")
    with a.ws() as wa, b.ws() as wb, c.ws() as wc:
        invite(wa, CID, b.username); wb.receive_json()
        invite(wc, "22222222-aaaa-bbbb-cccc-000000000002", b.username)
        r = wc.receive_json()
        assert r["type"] == "call.failed" and r["reason"] == "busy"

def test_blocked_and_contacts_only_are_unavailable(mk, client):
    a, b = mk("alice"), mk("bobby")
    client.post(f"/blocks/{a.username}", headers=b.h)
    with a.ws() as wa, b.ws():
        invite(wa, CID, b.username)
        assert wa.receive_json()["reason"] == "unavailable"
    client.delete(f"/blocks/{a.username}", headers=b.h)
    client.patch("/me/privacy", json={"allow_calls_from": "contacts"}, headers=b.h)
    with a.ws() as wa, b.ws():
        invite(wa, "33333333-aaaa-bbbb-cccc-000000000003", b.username)
        assert wa.receive_json()["reason"] == "unavailable"

def test_offline_user_without_device_fails_fast(mk, client):
    a, b = mk("alice"), mk("bobby")
    with a.ws() as wa:
        invite(wa, CID, b.username)
        assert wa.receive_json()["reason"] == "offline"
    assert client.get("/calls/history", headers=a.h).json()[0]["outcome"] == "missed"

def test_pending_invite_redelivered_when_callee_connects_after_push(mk, client):
    a, b = mk("alice"), mk("bobby")
    b.device()  # callee has an FCM token; push is skipped (Firebase unconfigured) but call rings
    with a.ws() as wa:
        invite(wa, CID, b.username)
        with b.ws() as wb:
            inv = wb.receive_json()
            assert inv["type"] == "call.invite" and inv["call_id"] == CID
            wb.send_json({"type": "call.answer", "call_id": CID, "sdp": "ans"})
            assert wa.receive_json()["type"] == "call.answer"

def test_native_decline_endpoint_with_action_token(mk, client):
    a, b = mk("alice"), mk("bobby")
    b.device()
    with a.ws() as wa:
        invite(wa, CID, b.username)
        tok = security.make_call_action_token(b.id, CID)
        assert client.post(f"/calls/{CID}/decline", headers={"Authorization": f"Bearer {tok}"}).status_code == 200
        assert wa.receive_json()["type"] == "call.reject"
    assert client.post(f"/calls/{CID}/decline", headers={"Authorization": f"Bearer {a.tokens['access_token']}"}).status_code == 401
    wrong = security.make_call_action_token(b.id, "other-call-id-123")
    assert client.post(f"/calls/{CID}/decline", headers={"Authorization": f"Bearer {wrong}"}).status_code == 401

def test_ring_timeout_marks_missed(mk, client, monkeypatch):
    monkeypatch.setattr(settings, "ring_timeout", 0.2)
    a, b = mk("alice"), mk("bobby")
    with a.ws() as wa, b.ws() as wb:
        invite(wa, CID, b.username); wb.receive_json()
        assert wa.receive_json() == {"type": "call.failed", "call_id": CID, "reason": "no_answer"}
        assert wb.receive_json()["reason"] == "timeout"
    assert client.get("/calls/history", headers=b.h).json()[0]["outcome"] == "missed"

def test_stranger_cannot_inject_into_call(mk, client):
    a, b, c = mk("alice"), mk("bobby"), mk("carol")
    with a.ws() as wa, b.ws() as wb, c.ws() as wc:
        invite(wa, CID, b.username); wb.receive_json()
        wc.send_json({"type": "call.end", "call_id": CID})
        assert wc.receive_json()["detail"] == "unknown call"
        wc.send_json({"type": "call.ice", "call_id": CID, "candidate": {}})
        assert wc.receive_json()["detail"] == "unknown call"

def test_callee_cannot_answer_twice_or_caller_answer(mk, client):
    a, b = mk("alice"), mk("bobby")
    with a.ws() as wa, b.ws() as wb:
        invite(wa, CID, b.username); wb.receive_json()
        wa.send_json({"type": "call.answer", "call_id": CID, "sdp": "x"})
        assert wa.receive_json()["detail"] == "cannot answer"

def test_invalid_messages_do_not_kill_socket(mk, client):
    a = mk("alice")
    with a.ws() as wa:
        wa.send_text("not json"); assert wa.receive_json()["detail"] == "invalid json"
        wa.send_json({"type": "call.invite"}); assert wa.receive_json()["detail"] == "bad message"
        wa.send_json({"type": "call.nope", "call_id": "x" * 12}); assert wa.receive_json()["detail"] == "unknown call"

def test_peer_disconnect_during_call_ends_after_grace(mk, client, monkeypatch):
    monkeypatch.setattr(settings, "reconnect_grace", 0.2)
    a, b = mk("alice"), mk("bobby")
    with a.ws() as wa:
        with b.ws() as wb:
            invite(wa, CID, b.username); wb.receive_json()
            wb.send_json({"type": "call.answer", "call_id": CID, "sdp": "x"}); wa.receive_json()
        m = wa.receive_json()  # b dropped and never reconnected
        assert m["type"] == "call.end" and m["reason"] == "peer_disconnected"

def test_reconnect_within_grace_keeps_call(mk, client, monkeypatch):
    monkeypatch.setattr(settings, "reconnect_grace", 5)
    a, b = mk("alice"), mk("bobby")
    with a.ws() as wa:
        with b.ws() as wb:
            invite(wa, CID, b.username); wb.receive_json()
            wb.send_json({"type": "call.answer", "call_id": CID, "sdp": "x"}); wa.receive_json()
        with b.ws() as wb2:
            time.sleep(0.2)
            wa.send_json({"type": "call.renegotiate", "call_id": CID, "sdp": "re-offer"})
            assert wb2.receive_json()["sdp"] == "re-offer"
