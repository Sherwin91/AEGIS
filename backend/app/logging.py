"""Host log content is deliberately limited to fixed service event categories."""
import json
import logging


class ServiceFormatter(logging.Formatter):
    def format(self, record):
        level = logging.getLevelName(record.levelno)
        if not isinstance(level, str) or level not in {"DEBUG","INFO","WARNING","ERROR","CRITICAL"}:
            level = "NOTICE"
        return json.dumps({"service": "AEGIS", "event": "service_event", "level": level})
