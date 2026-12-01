"""Unit strings: parsing and conversion at the configuration edge.

Quantities inside GeoPulse carry their unit in the name (``thickness_m``,
``amplitude_nT``) and are SI floats; this module is the only place a
prefix is converted. :func:`convert` is used by the parameter loader: a
user may give a parameter in another unit of the same kind
(``{value = 2500, unit = "V"}`` for a parameter stored in kV) and the
value is converted, or rejected when the kinds differ.
"""

from __future__ import annotations

import re
from collections import Counter

from geopulse.exceptions import ConfigurationError

__all__ = ["convert", "parse_unit"]

_PREFIX = {
    "Y": 1e24, "Z": 1e21, "E": 1e18, "P": 1e15, "T": 1e12, "G": 1e9, "M": 1e6, "k": 1e3, "h": 1e2,
    "m": 1e-3, "u": 1e-6, "µ": 1e-6, "n": 1e-9, "p": 1e-12, "f": 1e-15,
}  # fmt: skip
# base unit symbol -> (scale to the SI unit of its kind, kind); a prefix may precede any of these
_BASE = {
    "V": (1.0, "V"), "A": (1.0, "A"), "ohm": (1.0, "ohm"), "Ω": (1.0, "ohm"), "S": (1.0, "S"),
    "F": (1.0, "F"), "H": (1.0, "H"), "W": (1.0, "W"), "var": (1.0, "var"), "VA": (1.0, "VA"),
    "s": (1.0, "s"), "m": (1.0, "m"), "Hz": (1.0, "Hz"), "K": (1.0, "K"), "g": (1e-3, "kg"),
    "T": (1.0, "T"), "rad": (1.0, "rad"),
}  # fmt: skip
# units that take no prefix and are not scaled: only identical strings convert
_ATOMIC = {"pu": "pu", "deg": "deg", "C": "degC", "%": "percent"}
_TOKEN = re.compile(r"[A-Za-zΩµ%]+-?\d*|\d+|[()/*.]")


def _atom(token: str) -> tuple[float, Counter[str]]:
    """Return the scale and kind of one factor such as ``km2``, ``uF`` or ``pu``."""
    m = re.fullmatch(r"([A-Za-zΩµ%]*)(-?\d*)", token)
    symbol, exponent = (m.group(1), int(m.group(2) or 1)) if m else ("", 1)
    if not symbol:  # a bare number such as the 1 in 1/K
        return 1.0, Counter()
    if symbol in _ATOMIC:
        return 1.0, Counter({_ATOMIC[symbol]: exponent})
    if symbol in _BASE:
        scale, kind = _BASE[symbol]
    elif symbol[0] in _PREFIX and symbol[1:] in _BASE:
        scale, kind = _BASE[symbol[1:]]
        scale *= _PREFIX[symbol[0]]
    else:
        raise ConfigurationError(f"unknown unit {symbol!r}")
    return scale**exponent, Counter({kind: exponent})


def _parse(tokens: list[str], i: int) -> tuple[float, Counter[str], int]:
    """Parse factors joined by ``/``, ``*``, ``.`` or a space, with parentheses; stop at ``)``."""
    scale, divide = 1.0, False
    kinds: Counter[str] = Counter()
    while i < len(tokens) and tokens[i] != ")":
        tok = tokens[i]
        i += 1
        if tok in "*.":
            continue
        if tok == "/":
            divide = True
            continue
        if tok == "(":
            s, k, i = _parse(tokens, i)
            i += 1  # the closing parenthesis
        else:
            s, k = _atom(tok)
        scale *= 1.0 / s if divide else s
        for kind, power in k.items():
            kinds[kind] += -power if divide else power
        divide = False
    return scale, kinds, i


def parse_unit(unit: str) -> tuple[float, dict[str, int]]:
    """Reduce a unit string to a scale and a kind.

    Parameters
    ----------
    unit : str
        A unit such as ``"kV"``, ``"Mvar/A"``, ``"ohm m"``, ``"mV/km"`` or
        ``"1/(km2 yr)"``. Prefixes Y to f (``u`` or the micro sign for micro)
        are accepted in front of V, A, ohm, S, F, H, W, var, VA, s, m, Hz, K, g
        and T; ``pu``, ``deg``, ``C`` and ``%`` take no prefix.

    Returns
    -------
    scale : float
        The factor to the SI unit of the same kind (``kV`` gives 1000).
    kinds : dict[str, int]
        The power of each kind (``V/s`` gives ``{"V": 1, "s": -1}``).

    Raises
    ------
    ConfigurationError
        If a unit symbol is not known or the string is malformed.
    """
    text = unit.strip()
    tokens = _TOKEN.findall(text)
    if "".join(tokens) != re.sub(r"\s+", "", text) or text.count("(") != text.count(")"):
        raise ConfigurationError(f"cannot read unit {unit!r}")
    scale, kinds, _ = _parse(tokens, 0)
    return scale, {k: v for k, v in kinds.items() if v}


def convert(value: float, from_unit: str, to_unit: str) -> float:
    """Convert a value between two units of the same kind.

    Parameters
    ----------
    value : float
        The number in ``from_unit``.
    from_unit, to_unit : str
        The unit it is in and the unit wanted.

    Returns
    -------
    float
        The number in ``to_unit``. Identical units return the value
        untouched, so ``pu`` and ``C`` pass.

    Raises
    ------
    ConfigurationError
        If a unit is unknown, or the two are not of the same kind
        (``mA`` to ``V``).

    Examples
    --------
    >>> convert(2500.0, "V", "kV")
    2.5
    >>> round(convert(1.0, "kvar/A", "Mvar/A"), 12)
    0.001
    """
    if from_unit.strip() == to_unit.strip():
        return value
    s_from, k_from = parse_unit(from_unit)
    s_to, k_to = parse_unit(to_unit)
    if k_from != k_to:
        raise ConfigurationError(
            f"cannot convert {from_unit!r} to {to_unit!r}: different kinds of quantity"
        )
    return value * s_from / s_to
