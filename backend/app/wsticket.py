"""Single-use, short-lived WebSocket tickets, so access tokens never travel in URLs (which proxies and servers log)."""
import secrets, time

class TicketStore:
    def __init__(self, ttl: float = 30.0, clock=time.time, cap: int = 10000):
        self.ttl, self.clock, self.cap, self._t = ttl, clock, cap, {}
    def issue(self, uid: str, sid: str) -> str:
        now = self.clock()
        if len(self._t) >= self.cap: self._t = {k: v for k, v in self._t.items() if v[2] > now}
        if len(self._t) >= self.cap: raise RuntimeError("too many outstanding tickets")
        t = secrets.token_urlsafe(24); self._t[t] = (uid, sid, now + self.ttl); return t
    def redeem(self, ticket: str):
        """-> (uid, sid) or None. A ticket works exactly once."""
        v = self._t.pop(ticket, None)
        return (v[0], v[1]) if v and v[2] > self.clock() else None

STORE = TicketStore()
