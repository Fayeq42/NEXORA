"""Infrastructure health check for monitoring (cron / Uptime Kuma / systemd timer). stdlib only.
  python -m app.healthcheck --api https://api.example.com --wss wss://api.example.com/ws \\
      --ice "stun:turn.example.com:3478,turn:turn.example.com:3478?transport=tcp,turns:turn.example.com:443?transport=tcp" \\
      --turn-secret "$TURN_SECRET" [--ws-token ACCESS_TOKEN]
Prints JSON; exit 0 if every check passed, 1 otherwise. Checks run from where you run them, so run it
from outside your server (and from a network inside the target country) to learn anything useful."""
import argparse, base64, json, os, socket, ssl, sys, time, urllib.request
from urllib.parse import urlsplit
from . import stun
from .turn_auth import turn_rest_credentials

def http_check(url: str, timeout=5):
    t0 = time.monotonic()
    try:
        with urllib.request.urlopen(url, timeout=timeout) as r:
            return {"ok": r.status == 200, "status": r.status, "ms": int((time.monotonic() - t0) * 1000)}
    except Exception as e:
        return {"ok": False, "error": f"{type(e).__name__}: {e}", "ms": int((time.monotonic() - t0) * 1000)}

def ws_check(url: str, token: str | None, timeout=5):
    """HTTP Upgrade handshake. With a valid token expect 101; without one a 4xx proves the /ws route is reachable through the proxy."""
    u, t0 = urlsplit(url), time.monotonic()
    try:
        port = u.port or (443 if u.scheme == "wss" else 80)
        s = socket.create_connection((u.hostname, port), timeout)
        if u.scheme == "wss": s = ssl.create_default_context().wrap_socket(s, server_hostname=u.hostname)
        s.settimeout(timeout)
        path = f"{u.path or '/ws'}?token={token or 'healthcheck'}"
        s.sendall(f"GET {path} HTTP/1.1\r\nHost: {u.netloc}\r\nUpgrade: websocket\r\nConnection: Upgrade\r\nSec-WebSocket-Key: {base64.b64encode(os.urandom(16)).decode()}\r\nSec-WebSocket-Version: 13\r\n\r\n".encode())
        status = s.recv(256).split(b"\r\n")[0].decode(errors="replace"); s.close()
        code = int(status.split()[1])
        ok = code == 101 if token else code in (101, 400, 401, 403)
        return {"ok": ok, "status": code, "ms": int((time.monotonic() - t0) * 1000)}
    except Exception as e:
        return {"ok": False, "error": f"{type(e).__name__}: {e}", "ms": int((time.monotonic() - t0) * 1000)}

def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--api", action="append", default=[]); ap.add_argument("--wss", action="append", default=[])
    ap.add_argument("--ice", default=""); ap.add_argument("--turn-secret", default=os.environ.get("TURN_SECRET", ""))
    ap.add_argument("--ws-token", default=None); ap.add_argument("--family", choices=["any", "4", "6"], default="any")
    a = ap.parse_args(argv)
    fam = {"any": 0, "4": socket.AF_INET, "6": socket.AF_INET6}[a.family]
    out = {}
    for u in a.api: out[f"api {u}"] = http_check(u.rstrip("/") + "/readyz")
    for u in a.wss: out[f"ws {u}"] = ws_check(u, a.ws_token)
    cred = turn_rest_credentials(a.turn_secret, "healthcheck", 300) if a.turn_secret else None
    for url in [x.strip() for x in a.ice.split(",") if x.strip()]:
        out[f"binding {url}"] = stun.binding_check(url, family=fam)
        if cred and url.startswith("turn"): out[f"allocate {url}"] = stun.allocate_check(url, cred["username"], cred["credential"], family=fam)
    print(json.dumps(out, indent=2))
    return 0 if out and all(v["ok"] for v in out.values()) else 1

if __name__ == "__main__": sys.exit(main())
