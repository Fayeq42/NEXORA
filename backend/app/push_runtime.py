"""Wires the provider senders to configuration. Tests replace DISPATCHER."""
from . import push, unifiedpush
from .config import settings
from .dispatch import Dispatcher
from .hms import HmsClient

_hms = HmsClient(settings.hms_app_id, settings.hms_client_id, settings.hms_client_secret)
def _allowed() -> tuple[str, ...]: return tuple(x.strip() for x in settings.unifiedpush_allowed_hosts.split(",") if x.strip())

def hms_send(token, data, ttl): return _hms.send(token, data, ttl) if _hms.configured else "skipped"
def up_send(endpoint, data, ttl): return unifiedpush.send(endpoint, data, ttl, _allowed())

DISPATCHER = Dispatcher({"fcm": push.send_one, "hms": hms_send, "unifiedpush": up_send})

def provider_configured(name: str) -> bool:
    return {"fcm": push.configured(), "hms": _hms.configured, "unifiedpush": True}.get(name, False)
