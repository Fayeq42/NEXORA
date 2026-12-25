import json, logging, sys, time
from .redact import redact

class JsonFormatter(logging.Formatter):
    def format(self, r):
        d = {"ts": round(time.time(), 3), "level": r.levelname, "logger": r.name, "msg": r.getMessage()}
        d.update(getattr(r, "extra_fields", {}))
        if r.exc_info: d["exc"] = self.formatException(r.exc_info)
        return redact(json.dumps(d, ensure_ascii=False))

def setup(level="INFO"):
    h = logging.StreamHandler(sys.stdout); h.setFormatter(JsonFormatter())
    root = logging.getLogger(); root.handlers[:] = [h]; root.setLevel(level)

def event(logger: logging.Logger, msg: str, **fields):
    logger.info(msg, extra={"extra_fields": fields})
