#!/usr/bin/env python3
"""NEXORA staged reachability tester (stdlib only; Python 3.9+). Copy this single file to any laptop/Termux/server.
For every target it tests, in order and separately: DNS -> TCP connect -> TLS handshake -> HTTP response, per IP family,
and stops at the first failing stage so the result says WHERE a path breaks (DNS poisoning vs TCP reset vs TLS interference
vs HTTP block). A TCP connect alone is not proof that a service works, which is why every layer is reported.

  python3 reachability.py                         # default target set (Google sign-in, FCM, Huawei Push, your servers via --nexora)
  python3 reachability.py --nexora https://api.example.com --nexora https://api2.example.net --json out.json
  python3 reachability.py --target https://host/path --expect 200 --family 6
It only makes ordinary client connections to the named hosts. It does not evade filtering or use proxies.
Results describe THIS network at THIS moment; share them with the date, operator and connection type."""
import argparse, json, socket, ssl, sys, time
from urllib.parse import urlsplit

DEFAULTS = [  # (name, url, acceptable HTTP statuses)  - hosts follow Firebase/Google/Huawei public documentation; verify against current docs
    ("google-oidc-discovery", "https://accounts.google.com/.well-known/openid-configuration", {200}),
    ("google-token-certs", "https://www.googleapis.com/oauth2/v3/certs", {200}),
    ("google-oauth2-api", "https://oauth2.googleapis.com/", None),
    ("fcm-api", "https://fcm.googleapis.com/", None),
    ("firebase-installations", "https://firebaseinstallations.googleapis.com/", None),
    ("huawei-oauth", "https://oauth-login.cloud.huawei.com/", None),
    ("huawei-push-api", "https://push-api.cloud.huawei.com/", None),
]
MAIL_WEB = [  # what a user needs to READ verification/reset e-mail: web access to their mailbox provider (NOT tested by default; use --mail)
    ("mail-gmail-web", "https://mail.google.com/", None), ("mail-outlook-web", "https://outlook.live.com/", None),
    ("mail-yahoo-web", "https://login.yahoo.com/", None), ("mail-proton-web", "https://mail.proton.me/", None),
]
TLS_ONLY = [("fcm-mtalk-5228", "mtalk.google.com", 5228), ("fcm-mtalk-443", "mtalk.google.com", 443)]

def stage(out, name, fn):
    t0 = time.monotonic()
    try:
        v = fn(); out.append({"stage": name, "ok": True, "ms": int((time.monotonic() - t0) * 1000), "detail": ""}); return v
    except Exception as e:
        out.append({"stage": name, "ok": False, "ms": int((time.monotonic() - t0) * 1000), "detail": f"{type(e).__name__}: {e}"[:160]}); raise

def probe(host, port, path, family, timeout, verify, http_ok, do_http=True):
    st, fam = [], {0: 0, 4: socket.AF_INET, 6: socket.AF_INET6}[family]
    try:
        infos = stage(st, "dns", lambda: socket.getaddrinfo(host, port, fam, socket.SOCK_STREAM))
        if not infos: raise OSError("no address for this family")
        af, _, _, _, addr = infos[0]; st[-1]["detail"] = addr[0]
        s = stage(st, "tcp", lambda: (lambda x: (x.settimeout(timeout), x.connect(addr), x)[2])(socket.socket(af, socket.SOCK_STREAM)))
        ctx = ssl.create_default_context()
        if not verify: ctx.check_hostname = False; ctx.verify_mode = ssl.CERT_NONE
        t = stage(st, "tls", lambda: ctx.wrap_socket(s, server_hostname=host))
        st[-1]["detail"] = t.version() or ""
        if do_http:
            def http():
                t.sendall(f"GET {path} HTTP/1.1\r\nHost: {host}\r\nUser-Agent: nexora-reachability\r\nConnection: close\r\n\r\n".encode())
                line = t.recv(256).split(b"\r\n")[0].decode("latin1"); code = int(line.split()[1])
                if http_ok is not None and code not in http_ok: raise ValueError(f"HTTP {code}")
                return code
            code = stage(st, "http", http); st[-1]["detail"] = str(code)
        t.close()
    except Exception: pass
    return {"ok": bool(st) and all(x["ok"] for x in st) and (not do_http or st[-1]["stage"] == "http"), "stages": st}

def run(targets, families, timeout, verify, tls_only=()):
    res = []
    for name, url, http_ok in targets:
        u = urlsplit(url); port = u.port or 443; path = (u.path or "/") + (f"?{u.query}" if u.query else "")
        for fam in families: res.append({"name": name, "target": url, "family": f"IPv{fam}" if fam else "any", **probe(u.hostname, port, path, fam, timeout, verify, http_ok)})
    for name, host, port in tls_only:
        for fam in families: res.append({"name": name, "target": f"{host}:{port}", "family": f"IPv{fam}" if fam else "any", "note": "connect+TLS only; does not prove push delivery", **probe(host, port, "/", fam, timeout, verify, None, do_http=False)})
    return res

def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--nexora", action="append", default=[], help="NEXORA API base URL (tests <base>/healthz); repeatable")
    ap.add_argument("--target", action="append", default=[], help="extra https URL; repeatable"); ap.add_argument("--expect", type=int, action="append", help="accepted HTTP status for --target")
    ap.add_argument("--family", choices=["any", "4", "6", "both"], default="any"); ap.add_argument("--timeout", type=float, default=6.0)
    ap.add_argument("--no-defaults", action="store_true"); ap.add_argument("--mail", action="store_true", help="also test web access to common mailbox providers (needed to read NEXORA verification e-mail)")
    ap.add_argument("--insecure", action="store_true", help="skip certificate verification (lab use only)")
    ap.add_argument("--json"); a = ap.parse_args(argv)
    targets = ([] if a.no_defaults else list(DEFAULTS)) + (MAIL_WEB if a.mail else []) + [(f"nexora-{i + 1}", b.rstrip("/") + "/healthz", {200}) for i, b in enumerate(a.nexora)] + [(f"target-{i + 1}", t, set(a.expect) if a.expect else None) for i, t in enumerate(a.target)]
    fams = {"any": [0], "4": [4], "6": [6], "both": [4, 6]}[a.family]
    res = run(targets, fams, a.timeout, not a.insecure, [] if a.no_defaults else TLS_ONLY)
    for r in res:
        failed = next((s for s in r["stages"] if not s["ok"]), None)
        line = " > ".join(f"{s['stage']} {s['ms']}ms" for s in r["stages"] if s["ok"]) if not failed else f"FAILED at {failed['stage']}: {failed['detail']}"
        print(f"[{'OK  ' if r['ok'] else 'FAIL'}] {r['name']:<24} {r['family']:<5} {line}" + (f"   ({r['note']})" if r.get("note") and r["ok"] else ""))
    meta = {"tool": "nexora-reachability", "time_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), "python": sys.version.split()[0], "results": res}
    if a.json: open(a.json, "w").write(json.dumps(meta, indent=2))
    return 0 if all(r["ok"] for r in res) else 1

if __name__ == "__main__": sys.exit(main())
