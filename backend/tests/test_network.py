import pytest
from app import metrics
from app.config import settings

def test_readyz_and_healthz(client):
    assert client.get("/healthz").json()["ok"] is True
    r = client.get("/readyz"); assert r.status_code == 200 and r.json()["ok"] is True

def test_network_config_lists_endpoints_and_ice(mk, client, monkeypatch):
    monkeypatch.setattr(settings, "api_endpoints", "https://a.example, https://b.example")
    monkeypatch.setattr(settings, "signaling_endpoints", "wss://a.example/ws")
    a = mk("alice")
    r = client.get("/network/config", headers=a.h).json()
    assert r["api_endpoints"] == ["https://a.example", "https://b.example"] and r["signaling_endpoints"] == ["wss://a.example/ws"]
    assert r["ice_servers"][-1]["username"].endswith(f":{a.id}") and r["ice"]["candidate_pool_size"] == 2
    assert client.get("/network/config").status_code == 401

def test_network_config_without_turn_still_works(mk, client, monkeypatch):
    monkeypatch.setattr(settings, "turn_secret", "")
    assert client.get("/network/config", headers=mk("alice").h).json()["ice_servers"] == []

def test_probe_is_capped_and_authenticated(mk, client):
    a = mk("alice")
    assert len(client.get("/network/probe?bytes=1000", headers=a.h).content) == 1000
    assert client.get("/network/probe?bytes=70000", headers=a.h).status_code == 422
    assert client.get("/network/probe?bytes=1").status_code == 401

def test_diag_report_validation(mk, client):
    a = mk("alice"); ok = {"network_type": "mobile", "app_version": "0.3.0", "candidate_types": ["host", "relay"], "results": {"stun_udp": {"ok": True, "ms": 40}, "turn_tls": {"ok": False}}}
    assert client.post("/network/report", json=ok, headers=a.h).status_code == 200
    for bad in ({**ok, "results": {"BAD KEY!": {"ok": True}}}, {**ok, "results": {"x": {"ok": True, "ms": -5}}}, {**ok, "network_type": "x" * 40},
                {**ok, "results": {f"k{i}": {"ok": True} for i in range(30)}}):
        assert client.post("/network/report", json=bad, headers=a.h).status_code == 422
    assert client.post("/network/report", json=ok).status_code == 401

def test_metrics_requires_token(client, monkeypatch):
    assert client.get("/metrics").status_code == 404           # disabled by default
    monkeypatch.setattr(settings, "metrics_token", "tok")
    assert client.get("/metrics").status_code == 401
    assert client.get("/metrics", headers={"Authorization": "Bearer wrong"}).status_code == 401
    body = client.get("/metrics", headers={"Authorization": "Bearer tok"})
    assert body.status_code == 200 and "nexora_ws_active" in body.text and "nexora_http_requests_total" in body.text

def test_test_push_reports_unconfigured_firebase(mk, client):
    assert client.post("/devices/test-push", headers=mk("alice").h).json() == {"configured": False, "attempted": 0}

def test_request_id_header_and_no_query_in_logs(mk, client, caplog):
    import logging
    with caplog.at_level(logging.INFO):
        r = client.get("/users/search?q=secrettoken", headers=mk("alice").h)
    assert r.headers["x-request-id"]
    assert all("secrettoken" not in rec.getMessage() and "secrettoken" not in str(getattr(rec, "extra_fields", "")) for rec in caplog.records)

def test_invite_rate_limit(mk, client, monkeypatch):
    monkeypatch.setattr(settings, "rate_limit_enabled", True); monkeypatch.setattr(settings, "max_invites_per_min", 2)
    a, b = mk("alice"), mk("bobby")
    with a.ws() as wa:
        reasons = []
        for i in range(3):
            wa.send_json({"type": "call.invite", "call_id": f"0000000{i}-aaaa-bbbb-cccc-000000000000", "to": b.username, "kind": "voice", "sdp": "x"})
            reasons.append(wa.receive_json()["reason"])
    assert reasons == ["offline", "offline", "rate_limited"]
