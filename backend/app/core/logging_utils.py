"""Structured privacy-safe logging utilities."""

from __future__ import annotations

import logging
import re

_SECRET_RE = re.compile(
    r"(?i)(authorization|bearer|token|password|secret|api[_-]?key)\s*[:=]\s*['\"]?[^\s,'\"&]+",
)
_COORD_RE = re.compile(r"(-?\d{1,3}\.\d{3,}),\s*(-?\d{1,3}\.\d{3,})")


class RedactingFilter(logging.Filter):
    """Mask bearer tokens, API secrets, and precise coordinate pairs in logs."""

    def filter(self, record: logging.LogRecord) -> bool:
        try:
            msg = record.getMessage()
            redacted = _SECRET_RE.sub(r"\1=[REDACTED]", msg)
            redacted = _COORD_RE.sub("[COORDS_REDACTED]", redacted)
            record.msg = redacted
            record.args = ()
        except Exception:
            pass
        return True


def configure_logging(debug: bool = False) -> logging.Logger:
    level = logging.DEBUG if debug else logging.INFO
    root_logger = logging.getLogger("fare")
    if not root_logger.handlers:
        handler = logging.StreamHandler()
        handler.setFormatter(
            logging.Formatter("%(asctime)s | %(levelname)s | %(name)s | %(message)s")
        )
        handler.addFilter(RedactingFilter())
        root_logger.addHandler(handler)
    root_logger.setLevel(level)
    root_logger.propagate = False
    return root_logger
