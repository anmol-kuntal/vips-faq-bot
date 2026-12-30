"""Application events only. Never pass user text, headers or exception messages."""
import json
import logging
from contextvars import ContextVar
from datetime import datetime, timezone

request_id = ContextVar("request_id", default=None)
logger = logging.getLogger("vips.events")
if not logger.handlers:
    logger.addHandler(logging.StreamHandler())
logger.setLevel(logging.INFO)
logger.propagate = False


def event(name, **fields):
    record = {"time": datetime.now(timezone.utc).isoformat(), "event": name}
    if request_id.get():
        record["request_id"] = request_id.get()
    logger.info(json.dumps({**record, **fields}))
