"""Masking of displayed metadata values (``metadata_columns[].mask``).

The mask is a PCRE pattern as in 1.0's YAML (``'/\\d{4}$/'``) and a PHP-style
replacement (``$1`` back references). It is converted to Python's ``re``.
"""

from __future__ import annotations

import re
from typing import Any

_DELIMS = {"(": ")", "[": "]", "{": "}", "<": ">"}


def _pcre_to_python(pattern: str) -> re.Pattern[str]:
    pattern = pattern.lstrip()
    start = pattern[0]
    end = _DELIMS.get(start, start)
    last = pattern.rindex(end)
    body, mods = pattern[1:last], pattern[last + 1 :]
    flags = 0
    for mod in mods:
        flags |= {"i": re.I, "m": re.M, "s": re.S, "x": re.X, "u": re.U}.get(mod, 0)
    return re.compile(body, flags)


def _php_replacement(replace: str) -> str:
    # $1 / ${1} / \1  ->  \g<1>; keep other backslashes literal.
    out = re.sub(r"\\\\", "\x00", replace)
    out = re.sub(r"\$\{(\d{1,2})\}|\$(\d{1,2})|\\(\d{1,2})", lambda m: f"\\g<{m.group(1) or m.group(2) or m.group(3)}>", out)
    out = re.sub(r"\\(?!g<)", r"\\\\", out)
    return out.replace("\x00", "\\\\")


def preg_replace(pattern: str, replace: str, value: Any) -> Any:
    """``@preg_replace($search, $replace, $value)`` incl. PHP's coercions.

    null -> "" , scalars -> string, invalid pattern -> null (warning suppressed by @).
    """
    if isinstance(value, list):
        return [preg_replace(pattern, replace, v) for v in value]
    if value is None:
        subject = ""
    elif isinstance(value, bool):
        subject = "1" if value else ""
    else:
        subject = str(value)
    try:
        return _pcre_to_python(pattern).sub(_php_replacement(replace), subject)
    except (re.error, ValueError, IndexError):
        return None



def apply_mask(pattern: str, replace: str, value: Any) -> Any:
    """Mask ``value``. None stays None, an invalid pattern hides the value."""
    if value is None:
        return None
    if isinstance(value, list):
        return [apply_mask(pattern, replace, v) for v in value]
    try:
        return _pcre_to_python(pattern).sub(_php_replacement(replace), str(value))
    except (re.error, ValueError, IndexError):
        return None


def get_path(data: Any, key: str) -> Any:
    """Dotted path into nested dicts/lists (``meta.cpr``); None when missing."""
    node = data
    for part in key.split("."):
        if isinstance(node, dict) and part in node:
            node = node[part]
        elif isinstance(node, list) and part.isdigit() and int(part) < len(node):
            node = node[int(part)]
        else:
            return None
    return node
