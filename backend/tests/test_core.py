import asyncio, base64, hashlib, hmac
import pytest
from app import security, main
from app.config import settings

def test_access_token_roundtrip_and_tamper():
    t = security.make_access_token("u1")
    assert security.decode_access_token(t) == "u1"
    assert security.decode_access_token(t + "x") is None
    assert security.decode_access_token("garbage") is None

def test_refresh_token_hashed():
    raw, h = security.new_refresh_token()
    assert security.hash_token(raw) == h and raw != h

def test_turn_credentials_match_coturn_scheme():
    settings.turn_secret = "s3cret"
    c = security.turn_credentials("u1", now=1000)
    exp = hmac.new(b"s3cret", c["username"].encode(), hashlib.sha1).digest()
    assert c["username"].startswith(f"{1000 + settings.turn_ttl_seconds}:")
    assert c["credential"] == base64.b64encode(exp).decode()

def test_username_rules():
    assert main.USERNAME_RE.match("nexora_420")
    assert not main.USERNAME_RE.match("Bad Name")
    assert not main.USERNAME_RE.match("ab")
