import logging
from . import metrics
from .config import settings
log = logging.getLogger("nexora.push")
_ready = False

def _init():
    global _ready
    if _ready or not settings.firebase_credentials_file:
        return _ready
    import firebase_admin
    from firebase_admin import credentials
    firebase_admin.initialize_app(credentials.Certificate(settings.firebase_credentials_file))
    _ready = True
    return True

def configured() -> bool:
    try: return bool(_init())
    except Exception: return False

def send_call_push(tokens: list[str], data: dict) -> list[str]:
    """High-priority data-only message (handled natively by NexoraFcmService).
    Blocking call: run via asyncio.to_thread. Returns tokens FCM reports as dead."""
    dead: list[str] = []
    if not tokens or not _init():
        log.info("push skipped (no tokens or Firebase not configured)")
        metrics.inc("nexora_push_total", result="skipped")
        return dead
    from firebase_admin import messaging
    for t in tokens:
        try:
            messaging.send(messaging.Message(token=t, data={k: str(v) for k, v in data.items()},
                                             android=messaging.AndroidConfig(priority="high", ttl=45)))
            metrics.inc("nexora_push_total", result="sent")
        except (messaging.UnregisteredError, messaging.SenderIdMismatchError):
            dead.append(t); metrics.inc("nexora_push_total", result="dead_token")
        except Exception as e:
            log.warning("push failed: %s", e); metrics.inc("nexora_push_total", result="error")
    return dead


def send_one(token: str, data: dict, ttl: int) -> str:
    """FCM sender for app.dispatch: sent | dead | error | skipped (Firebase not configured)."""
    if not _init(): return "skipped"
    from firebase_admin import messaging
    try:
        messaging.send(messaging.Message(token=token, data={k: str(v) for k, v in data.items()},
                                         android=messaging.AndroidConfig(priority="high", ttl=ttl)))
        return "sent"
    except (messaging.UnregisteredError, messaging.SenderIdMismatchError): return "dead"
    except Exception as e:
        log.warning("push failed: %s", e); return "error"
