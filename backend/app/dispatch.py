"""Provider-neutral push dispatch with a per-device result summary. stdlib only; providers are injected."""
import time
from dataclasses import dataclass, field
from typing import Callable
from . import metrics

Sender = Callable[[str, dict, int], str]   # (token, data, ttl_seconds) -> sent|dead|error|skipped

@dataclass
class Summary:
    sent: int = 0; dead: list = field(default_factory=list); errors: int = 0; skipped: int = 0; attempted: int = 0
    by_provider: dict = field(default_factory=dict)

    @property
    def undeliverable(self) -> bool:
        """True only when providers were reachable/known and EVERY attempt failed definitively. 'skipped' (provider
        not configured) means unknown, so callers must keep ringing instead of failing."""
        return self.attempted > 0 and self.sent == 0 and self.skipped == 0

class Dispatcher:
    def __init__(self, senders: dict[str, Sender]): self.senders = senders

    def configured_providers(self, probe: Callable[[str], bool]) -> list[str]: return [p for p in self.senders if probe(p)]

    def send_all(self, targets: list[tuple[str, str]], data: dict, ttl: int) -> Summary:
        s = Summary(); data = {**data, "sent_at": data.get("sent_at") or int(time.time() * 1000), "ttl": ttl}
        for provider, token in targets:
            s.attempted += 1
            fn = self.senders.get(provider)
            try: res = fn(token, data, ttl) if fn else "skipped"
            except Exception: res = "error"
            s.by_provider.setdefault(provider, {}).setdefault(res, 0); s.by_provider[provider][res] += 1
            metrics.inc("nexora_push_total", provider=provider, result=res)
            if res == "sent": s.sent += 1
            elif res == "dead": s.dead.append(token)
            elif res == "skipped": s.skipped += 1
            else: s.errors += 1
        return s
