"""Read parameter files (TOML) and merge them in layers over the shipped defaults.

Layers, last wins:

0. **shipped defaults**: every ``config/defaults/*.toml``, one file per
   topic. Each entry must be a complete ``{value, unit, status, source}``
   table, so nothing enters the package without provenance.
1. **user file**: your own TOML. A bare value becomes status ``override``;
   a full table may state its own unit. A key that does not exist in the
   defaults is an error (a typo, not a new setting).
2. **overrides**: ``{"section.name": value}`` from code or ``--set``.

The merged set is then validated.
"""

from __future__ import annotations

import difflib
import logging
import tomllib
from functools import lru_cache
from importlib import resources
from importlib.resources.abc import Traversable
from pathlib import Path
from typing import Any

from geopulse.config.provenance import TBD, Param, Status
from geopulse.config.schema import ParameterSet
from geopulse.config.validate import validate
from geopulse.exceptions import ConfigurationError
from geopulse.units import convert

__all__ = ["TBD", "default_parameters", "load_parameters"]

log = logging.getLogger(__name__)


def _default_files() -> list[Traversable]:
    """Return the shipped defaults files, sorted by name."""
    root = resources.files("geopulse.config") / "defaults"
    return sorted((f for f in root.iterdir() if f.name.endswith(".toml")), key=lambda f: f.name)


def _read(source: Traversable | Path, label: str) -> dict[str, Any]:
    """Parse one TOML file (stdlib ``tomllib``, so no extra dependency)."""
    try:
        with source.open("rb") as f:
            return tomllib.load(f)
    except tomllib.TOMLDecodeError as e:
        raise ConfigurationError(f"{label}: invalid TOML: {e}") from e


def _parse_entry(section: str, name: str, raw: Any, *, from_user: bool) -> Param:
    """Turn one TOML entry into a :class:`Param`.

    Shipped defaults must be complete tables; user files may use a bare
    value, which becomes an ``override``.
    """
    key = f"{section}.{name}"
    if isinstance(raw, dict):
        if "value" not in raw:
            raise ConfigurationError(f"{key}: a table needs a 'value'")
        status = raw.get("status", Status.OVERRIDE.value if from_user else None)
        if status is None:
            raise ConfigurationError(f"{key}: missing 'status'")
        if "source" not in raw and not from_user:
            raise ConfigurationError(f"{key}: missing 'source'")
        try:
            st = Status(status)
        except ValueError as e:
            raise ConfigurationError(
                f"{key}: status {status!r} is not one of {[s.value for s in Status]}"
            ) from e
        return Param(
            section, name, raw["value"], raw.get("unit", ""), st, raw.get("source", "user file")
        )
    if not from_user:
        raise ConfigurationError(f"{key}: defaults must be tables with value, status and source")
    return Param(section, name, raw, "", Status.OVERRIDE, "user file")


def _in_stored_unit(key: str, new: Param, old: Param) -> tuple[Any, str]:
    """Return the user's value in the unit the parameter is stored in.

    A full table may give ``unit`` in another unit of the same kind
    (``{value = 2500, unit = "V"}`` for a parameter stored in kV) and the
    value is converted. A different kind, or a non-numeric value with a
    different unit, is an error. With no ``unit`` the stored one is kept.
    """
    if not new.unit or new.unit == old.unit or not old.unit:
        return new.value, new.unit or old.unit
    if isinstance(new.value, bool) or not isinstance(new.value, (int, float)):
        raise ConfigurationError(
            f"{key}: a value with unit {new.unit!r} must be a number (stored in {old.unit!r})"
        )
    try:
        return convert(float(new.value), new.unit, old.unit), old.unit
    except ConfigurationError as e:
        raise ConfigurationError(f"{key}: {e}") from e


def _suggest(word: str, choices: Any) -> str | None:
    """Return a "did you mean" hint for a mistyped key or section, if one is close."""
    close = difflib.get_close_matches(word, list(choices), n=1)
    return f"did you mean {close[0]!r}?" if close else None


def _merge_user_file(data: dict[str, dict[str, Param]], path: Path) -> None:
    """Merge a user TOML file over ``data`` in place (layer 1)."""
    if not path.exists():
        raise ConfigurationError(f"parameter file {path} not found")
    for sec, params in _read(path, path.name).items():
        if sec not in data:
            raise ConfigurationError(
                f"{path.name}: unknown section [{sec}]", hint=_suggest(sec, data)
            )
        if not isinstance(params, dict):
            raise ConfigurationError(f"{path.name}: [{sec}] must be a table of parameters")
        for name, raw in params.items():
            key = f"{sec}.{name}"
            if name not in data[sec]:
                raise ConfigurationError(
                    f"{path.name}: unknown parameter {key}", hint=_suggest(name, data[sec])
                )
            new = _parse_entry(sec, name, raw, from_user=True)
            value, unit = _in_stored_unit(key, new, data[sec][name])
            data[sec][name] = Param(sec, name, value, unit, new.status, new.source)


def _load_defaults() -> dict[str, dict[str, Param]]:
    """Read every shipped defaults file (layer 0)."""
    data: dict[str, dict[str, Param]] = {}
    for f in _default_files():
        for sec, params in _read(f, f.name).items():
            for name, raw in params.items():
                data.setdefault(sec, {})[name] = _parse_entry(sec, name, raw, from_user=False)
    return data


def load_parameters(
    path: str | Path | None = None, overrides: dict[str, Any] | None = None
) -> ParameterSet:
    """Load the parameter set: shipped defaults, then a user TOML file, then overrides.

    In a user file a parameter may be a full table
    (``{value, unit, status, source}``) or a bare value, which becomes an
    ``override``. Unknown (``TBD``) parameters stay unknown until somebody
    supplies them; using one raises
    :class:`~geopulse.exceptions.MissingParameterError` with the reason.

    Parameters
    ----------
    path : str or pathlib.Path, optional
        A user TOML file merged over the defaults. A key that does not
        exist in the defaults is an error.
    overrides : dict, optional
        ``{"section.name": value}`` applied last, for example
        ``{"acpf.v_tol": 1e-4}``.

    Returns
    -------
    ParameterSet
        Sections of :class:`~geopulse.config.provenance.Param` with
        ``get``, ``has``, ``param``, ``counts`` and ``fingerprint``.

    Raises
    ------
    ConfigurationError
        If the file does not exist or cannot be parsed, a key or section is
        not in the defaults, a table lacks ``value``/``status``/``source``,
        a unit does not convert, or the merged values fail validation.

    Examples
    --------
    >>> ps = load_parameters(overrides={"acpf.v_tol": 1e-4})
    >>> ps.get("acpf", "v_tol")
    0.0001
    >>> ps.param("acpf", "v_tol").status.value
    'override'
    """
    data = _load_defaults()
    log.debug("loaded %d shipped defaults files", len(_default_files()))
    if path is not None:
        _merge_user_file(data, Path(path))
        log.debug("merged user parameter file %s", path)
    ps = ParameterSet(data)
    if overrides:
        ps = ps.with_overrides(overrides)
        log.debug("applied %d override(s): %s", len(overrides), ", ".join(overrides))
    validate(ps)
    return ps


@lru_cache(maxsize=1)
def default_parameters() -> ParameterSet:
    """Return the shipped defaults, loaded once and cached.

    Functions that take an optional ``params`` argument fall back to this.
    Treat the result as read-only: derive changed copies with
    :meth:`ParameterSet.with_overrides`.
    """
    return load_parameters()
