import threading
from collections import Counter
_lock, _c = threading.Lock(), Counter()

def inc(name: str, n: int = 1, **labels):
    key = name + ("{" + ",".join(f'{k}="{v}"' for k, v in sorted(labels.items())) + "}" if labels else "")
    with _lock: _c[key] += n

def render(gauges: dict[str, float]) -> str:
    with _lock: items = sorted(_c.items())
    return "".join(f"{k} {v}\n" for k, v in items) + "".join(f"{k} {v}\n" for k, v in sorted(gauges.items()))
