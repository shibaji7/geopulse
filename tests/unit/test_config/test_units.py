"""Tests for :mod:`geopulse.units`."""

from __future__ import annotations

import pytest

from geopulse.exceptions import ConfigurationError
from geopulse.units import convert, parse_unit


class TestConvert:
    @pytest.mark.parametrize(
        ("value", "frm", "to", "expected"),
        [
            (2500.0, "V", "kV", 2.5),
            (800.0, "kvar/A", "Mvar/A", 0.8),
            (500.0, "nT", "T", 5e-7),
            (1.0, "km", "m", 1000.0),
            (0.5, "pu", "pu", 0.5),
            (3.0, "ohm m", "ohm m", 3.0),
            (100.0, "mV/km", "V/m", 1e-4),
        ],
    )
    def test_same_kind(self, value, frm, to, expected):
        assert convert(value, frm, to) == pytest.approx(expected)

    def test_different_kinds_are_rejected(self):
        with pytest.raises(ConfigurationError, match="different kinds"):
            convert(1.0, "mA", "V")

    def test_unknown_unit(self):
        with pytest.raises(ConfigurationError, match="unknown unit"):
            convert(1.0, "furlong", "m")

    def test_malformed_unit(self):
        with pytest.raises(ConfigurationError, match="cannot read unit"):
            convert(1.0, "V (", "V")

    def test_dimensionless_units_do_not_convert_to_physical_ones(self):
        with pytest.raises(ConfigurationError):
            convert(1.0, "pu", "V")


class TestParse:
    def test_scale_and_kinds(self):
        scale, kinds = parse_unit("kV")
        assert scale == 1000.0 and kinds == {"V": 1}

    def test_compound(self):
        scale, kinds = parse_unit("Mvar/A")
        assert scale == 1e6 and kinds == {"var": 1, "A": -1}

    def test_parenthesised_denominator(self):
        scale, kinds = parse_unit("1/(km2 s)")
        assert kinds == {"m": -2, "s": -1}
        assert scale == pytest.approx(1e-6)
