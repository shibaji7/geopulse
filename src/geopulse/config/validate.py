"""Sanity checks on a parameter set: ranges that would make the physics meaningless, and allowed choices."""

from __future__ import annotations

from geopulse.config.schema import ParameterSet
from geopulse.exceptions import ConfigurationError
from geopulse.log import level_number, parse_levels

__all__ = ["validate"]

_POLICIES = ("warn", "error", "ignore")
_COUPLING_MODES = ("single_pass", "iterated")
_POSITIVE = [("acpf", "v_tol")]
_POSITIVE_INTEGER = [("acpf", "max_iter")]


def _check_numbers(ps: ParameterSet) -> None:
    """Positive tolerances, positive integer caps, non-negative K-factors."""
    for sec, name in _POSITIVE:
        p = ps.param(sec, name)
        if not p.is_unknown and not (float(p.value) > 0):
            raise ConfigurationError(f"{p.key} must be positive, got {p.value}")
    for sec, name in _POSITIVE_INTEGER:
        p = ps.param(sec, name)
        if not p.is_unknown and (
            isinstance(p.value, bool) or not isinstance(p.value, int) or p.value < 1
        ):
            raise ConfigurationError(f"{p.key} must be an integer of at least 1, got {p.value!r}")
    for p in ps.params():
        if p.section == "devices" and p.name.startswith("k_") and not p.is_unknown:
            if not isinstance(p.value, (int, float)) or isinstance(p.value, bool) or p.value < 0:
                raise ConfigurationError(f"{p.key} must be a non-negative number, got {p.value!r}")


def _check_choices(ps: ParameterSet) -> None:
    """Switch values that exist, and a logging section the logger can use."""
    policy = ps.param("policy", "assumed")
    if policy.value not in _POLICIES:
        raise ConfigurationError(
            f"policy.assumed must be one of {list(_POLICIES)}, got {policy.value!r}"
        )
    mode = ps.param("acpf", "mode")
    if mode.value not in _COUPLING_MODES:
        raise ConfigurationError(
            f"acpf.mode must be one of {list(_COUPLING_MODES)}, got {mode.value!r}"
        )
    if ps.has("logging", "level"):
        level_number(str(ps.param("logging", "level").value))
    if ps.has("logging", "levels"):
        parse_levels(str(ps.param("logging", "levels").value))
    path = ps.param("devices", "harmonic_table_path")
    if not isinstance(path.value, str) or not path.value:
        raise ConfigurationError(
            f"devices.harmonic_table_path must be 'builtin' or a file path, got {path.value!r}"
        )


def validate(ps: ParameterSet) -> None:
    """Raise :class:`ConfigurationError` for a value that would make the model meaningless.

    ``TBD`` values are skipped (they raise when used).

    Parameters
    ----------
    ps : ParameterSet
        The parameter set to check.

    Raises
    ------
    ConfigurationError
        If a number is out of range, a switch has a name that does not
        exist, or the logging level or per-package levels are invalid.
    """
    _check_numbers(ps)
    _check_choices(ps)
