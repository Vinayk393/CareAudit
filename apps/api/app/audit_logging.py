"""Structured audit telemetry that deliberately has no raw bill field."""

import json
import logging
from typing import Any


logger = logging.getLogger("careaudit.audit")


def log_event(event: str, *, audit_id: str, **fields: Any) -> None:
    """Emit whitelisted metadata only; callers must never pass bill text."""
    allowed = {"source_hash", "line_item_count", "stage", "elapsed_ms", "demo_mode", "finding_count", "cache_status", "model_id", "error_code", "token_count"}
    payload = {"event": event, "audit_id": audit_id, **{key: value for key, value in fields.items() if key in allowed}}
    logger.info(json.dumps(payload, sort_keys=True, default=str))
