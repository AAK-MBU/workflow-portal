"""Scrubs CPR numbers from every log record (same idea as aktindsigtapp)."""

from __future__ import annotations

import logging
import re

# 6 digits (ddmmyy), optional dash/space, 4 digits; not part of a longer number.
_CPR_RE = re.compile(r"(?<!\d)(\d{6})[- ]?(\d{4})(?!\d)")


def scrub(text: str) -> str:
    return _CPR_RE.sub("XXXXXX-XXXX", text)


class CprScrubFilter(logging.Filter):
    """Scrub msg and each string arg, keeping the args' shape.

    uvicorn's AccessFormatter unpacks record.args (a 5-tuple), so args must
    stay a tuple of the same length.
    """

    def filter(self, record: logging.LogRecord) -> bool:
        try:
            if isinstance(record.msg, str):
                record.msg = scrub(record.msg)
            if isinstance(record.args, tuple):
                record.args = tuple(scrub(a) if isinstance(a, str) else a for a in record.args)
            elif isinstance(record.args, dict):
                record.args = {k: scrub(v) if isinstance(v, str) else v for k, v in record.args.items()}
        except Exception:  # pragma: no cover - never break logging
            pass
        return True


def install_cpr_scrub_filter() -> None:
    """Attach the filter to the root logger, uvicorn's loggers and their handlers."""
    f = CprScrubFilter()
    root = logging.getLogger()
    root.addFilter(f)
    for handler in root.handlers:
        handler.addFilter(f)
    for name in ("uvicorn", "uvicorn.error", "uvicorn.access", "httpx", "app"):
        lg = logging.getLogger(name)
        lg.addFilter(f)
        for handler in lg.handlers:
            handler.addFilter(f)
