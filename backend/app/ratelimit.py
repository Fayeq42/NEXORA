"""Fixed-window rate limiting. Uses Redis when REDIS_URL is set (shared across workers),
otherwise a per-process in-memory fallback."""
import time
from collections import defaultdict, deque
from fastapi import Request, HTTPException
from . import metrics
from .config import settings

_mem: dict[str, deque] = defaultdict(deque)
_redis = None

def _client():
    global _redis
    if settings.redis_url and _redis is None:
        import redis.asyncio as redis
        _redis = redis.from_url(settings.redis_url, decode_responses=True)
    return _redis

async def hit(key: str, limit: int, window: int) -> bool:
    r = _client()
    if r is not None:
        try:
            n = await r.incr(key)
            if n == 1:
                await r.expire(key, window)
            return n <= limit
        except Exception:
            pass  # Redis down: fall back to the local limiter rather than failing open
    now, q = time.monotonic(), _mem[key]
    while q and q[0] <= now - window:
        q.popleft()
    if len(q) >= limit:
        return False
    q.append(now)
    return True

def limit(name: str, n: int, window: int = 60):
    async def dep(request: Request):
        if not settings.rate_limit_enabled:
            return
        ip = request.client.host if request.client else "unknown"
        if not await hit(f"rl:{name}:{ip}", n, window):
            metrics.inc("nexora_rate_limited_total", route=name)
            raise HTTPException(429, "too many requests", headers={"Retry-After": str(window)})
    return dep
