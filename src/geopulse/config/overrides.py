"""Parse ``section.name=value`` strings (the command line's ``--set``) into overrides."""

from __future__ import annotations

import json
from typing import Any

from geopulse.exceptions import ConfigurationError

__all__ = ["parse_overrides"]


def parse_overrides(items: list[str] | None) -> dict[str, Any]:
    """Turn ``["acpf.v_tol=1e-4", ...]`` into ``{"acpf.v_tol": 0.0001}``.

    The value is read as JSON (numbers, ``true``/``false``, lists, quoted
    strings); anything that is not valid JSON stays a plain string, so
    ``logging.level=DEBUG`` works without quotes.

    Raises
    ------
    ConfigurationError
        If an item has no ``=``.
    """
    out: dict[str, Any] = {}
    for item in items or []:
        if "=" not in item:
            raise ConfigurationError(
                f"override {item!r} must look like section.name=value",
                hint="for example: --set acpf.v_tol=1e-4",
            )
        key, raw = item.split("=", 1)
        try:
            out[key.strip()] = json.loads(raw)
        except json.JSONDecodeError:
            out[key.strip()] = raw
    return out
