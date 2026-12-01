"""The harmonic-injection table (TOML), its validation, and ``devices.harmonic_table_path``."""

from __future__ import annotations

import tomllib
import warnings
from importlib import resources

import numpy as np
import pytest

from geopulse.config import load_parameters
from geopulse.devices.transformer import (
    K_FACTOR_PLACEHOLDERS_MVAR_PER_A,
    CoreType,
    _builtin_harmonic_table,
    gic_to_reactive,
    saturation_harmonics,
    validate_harmonic_table,
)
from geopulse.exceptions import AssumptionWarning, ConfigurationError, DataError

# The numbers the shipped YAML table held before it became TOML. Pinned literally so a
# future edit to the data file cannot silently change the physics.
OLD_TABLE = {
    "three_limb_core": {
        "breakpoints_A": [0.0, 5.0, 10.0, 20.0, 50.0],
        "order_2_pct": [0.0, 0.8, 1.6, 3.2, 6.4],
        "order_3_pct": [0.0, 0.3, 0.6, 1.2, 2.4],
        "order_4_pct": [0.0, 0.4, 0.9, 1.8, 3.6],
        "order_5_pct": [0.0, 0.2, 0.4, 0.8, 1.6],
    },
    "five_limb_core": {
        "breakpoints_A": [0.0, 5.0, 10.0, 20.0, 50.0],
        "order_2_pct": [0.0, 1.5, 3.0, 6.0, 12.0],
        "order_3_pct": [0.0, 0.5, 1.0, 2.0, 4.0],
        "order_4_pct": [0.0, 0.8, 1.6, 3.2, 6.4],
        "order_5_pct": [0.0, 0.3, 0.6, 1.2, 2.4],
    },
    "shell_form": {
        "breakpoints_A": [0.0, 5.0, 10.0, 20.0, 50.0],
        "order_2_pct": [0.0, 2.0, 4.0, 8.0, 16.0],
        "order_3_pct": [0.0, 0.7, 1.4, 2.8, 5.6],
        "order_4_pct": [0.0, 1.1, 2.2, 4.4, 8.8],
        "order_5_pct": [0.0, 0.4, 0.8, 1.6, 3.2],
    },
    "single_phase_bank": {
        "breakpoints_A": [0.0, 5.0, 10.0, 20.0, 50.0],
        "order_2_pct": [0.0, 2.5, 5.0, 10.0, 20.0],
        "order_3_pct": [0.0, 0.9, 1.8, 3.6, 7.2],
        "order_4_pct": [0.0, 1.4, 2.8, 5.6, 11.2],
        "order_5_pct": [0.0, 0.5, 1.0, 2.0, 4.0],
    },
}

GOOD = """\
[shell_form]
breakpoints_A = [0.0, 10.0, 40.0]
order_2_pct = [0.0, 10.0, 40.0]
order_3_pct = [0.0, 1.0, 4.0]
"""


def write(tmp_path, text, name="table.toml"):
    path = tmp_path / name
    path.write_text(text, encoding="utf-8")
    return str(path)


class TestShippedTable:
    def test_numbers_are_unchanged_by_the_yaml_to_toml_move(self):
        assert _builtin_harmonic_table() == OLD_TABLE

    def test_the_file_is_toml_and_there_is_no_yaml_left(self):
        data = resources.files("geopulse.devices.data")
        names = {p.name for p in data.iterdir()}
        assert "harmonic_injection.toml" in names
        assert not any(n.endswith((".yaml", ".yml")) for n in names)

    def test_it_validates(self):
        validate_harmonic_table(OLD_TABLE)


class TestKFactorsUnchanged:
    def test_the_view_equals_the_old_hard_coded_table(self):
        assert K_FACTOR_PLACEHOLDERS_MVAR_PER_A == {
            CoreType.THREE_LIMB_CORE: 0.3,
            CoreType.FIVE_LIMB_CORE: 0.6,
            CoreType.SHELL_FORM: 0.8,
            CoreType.SINGLE_PHASE_BANK: 1.0,
        }

    def test_reactive_power_is_unchanged(self):
        dq = gic_to_reactive(25.0, CoreType.SINGLE_PHASE_BANK, v_pu=1.02)
        assert float(dq.nominal) == pytest.approx(25.5)


class TestPolicyAppliesToPlaceholders:
    def test_default_k_warns(self):
        with pytest.warns(AssumptionWarning, match="k_shell_form"):
            gic_to_reactive(10.0, CoreType.SHELL_FORM)

    def test_default_table_warns(self):
        with pytest.warns(AssumptionWarning, match="harmonic_table_path"):
            saturation_harmonics(10.0, CoreType.SHELL_FORM)

    def test_k_override_does_not_warn(self):
        with warnings.catch_warnings():
            warnings.simplefilter("error")
            gic_to_reactive(10.0, CoreType.SHELL_FORM, k_override=0.9)

    def test_error_policy_aborts_with_exit_code_2(self):
        strict = load_parameters(overrides={"policy.assumed": "error"})
        with pytest.raises(ConfigurationError) as info:
            gic_to_reactive(10.0, CoreType.SHELL_FORM, params=strict)
        assert info.value.exit_code == 2
        with pytest.raises(ConfigurationError):
            saturation_harmonics(10.0, CoreType.SHELL_FORM, params=strict)

    def test_your_own_k_in_a_parameter_file_is_never_flagged(self, tmp_path):
        path = tmp_path / "p.toml"
        path.write_text("[devices]\nk_shell_form_Mvar_per_A = 1.5\n", encoding="utf-8")
        ps = load_parameters(path, overrides={"policy.assumed": "error"})
        dq = gic_to_reactive(10.0, CoreType.SHELL_FORM, params=ps)
        assert float(dq.nominal) == pytest.approx(15.0)

    def test_autotransformer_still_needs_an_explicit_k(self):
        with pytest.raises(DataError, match="requires k_override"):
            gic_to_reactive(10.0, CoreType.AUTOTRANSFORMER)


class TestCustomTable:
    def test_used_instead_of_the_builtin_without_a_warning(self, tmp_path):
        ps = load_parameters(overrides={"devices.harmonic_table_path": write(tmp_path, GOOD)})
        with warnings.catch_warnings():
            warnings.simplefilter("error")
            h = saturation_harmonics(10.0, CoreType.SHELL_FORM, max_order=5, params=ps)
        np.testing.assert_allclose(h, [100.0, 10.0, 1.0, 0.0, 0.0])

    def test_interpolates_and_clamps(self, tmp_path):
        ps = load_parameters(overrides={"devices.harmonic_table_path": write(tmp_path, GOOD)})
        mid = saturation_harmonics(5.0, CoreType.SHELL_FORM, params=ps)
        assert mid[1] == pytest.approx(5.0)
        top = saturation_harmonics(400.0, CoreType.SHELL_FORM, params=ps)
        assert top[1] == pytest.approx(40.0)

    def test_core_type_missing_from_the_table(self, tmp_path):
        ps = load_parameters(overrides={"devices.harmonic_table_path": write(tmp_path, GOOD)})
        with pytest.raises(DataError, match=r"no \[three_limb_core\] section"):
            saturation_harmonics(5.0, CoreType.THREE_LIMB_CORE, params=ps)

    def test_missing_file_is_a_configuration_error(self, tmp_path):
        ps = load_parameters(overrides={"devices.harmonic_table_path": str(tmp_path / "gone.toml")})
        with pytest.raises(ConfigurationError, match="file not found"):
            saturation_harmonics(5.0, CoreType.SHELL_FORM, params=ps)

    def test_invalid_toml_is_a_data_error(self, tmp_path):
        ps = load_parameters(
            overrides={"devices.harmonic_table_path": write(tmp_path, "[shell_form\nx =")}
        )
        with pytest.raises(DataError, match="invalid TOML"):
            saturation_harmonics(5.0, CoreType.SHELL_FORM, params=ps)

    def test_a_malformed_table_is_rejected_before_use(self, tmp_path):
        bad = GOOD.replace("0.0, 10.0, 40.0]\norder_2", "0.0, 10.0]\norder_2", 1)
        ps = load_parameters(overrides={"devices.harmonic_table_path": write(tmp_path, bad)})
        with pytest.raises(DataError, match="order_2_pct must be 2 numbers"):
            saturation_harmonics(5.0, CoreType.SHELL_FORM, params=ps)


class TestValidateHarmonicTable:
    def test_good(self):
        validate_harmonic_table(tomllib.loads(GOOD))

    @pytest.mark.parametrize(
        ("table", "match"),
        [
            ({}, "non-empty"),
            ("x", "non-empty"),
            ({"shell_form": 3}, "must be a table"),
            ({"shell_form": {}}, "needs breakpoints_A"),
            ({"shell_form": {"breakpoints_A": [0.0]}}, "at least 2 numbers"),
            ({"shell_form": {"breakpoints_A": [0.0, "x"]}}, "at least 2 numbers"),
            ({"shell_form": {"breakpoints_A": [0.0, True]}}, "at least 2 numbers"),
            ({"shell_form": {"breakpoints_A": [1.0, 5.0]}}, "start at 0 A"),
            ({"shell_form": {"breakpoints_A": [0.0, 5.0, 5.0]}}, "strictly increase"),
            (
                {"shell_form": {"breakpoints_A": [0.0, 5.0], "order_1_pct": [0.0, 1.0]}},
                "unknown key",
            ),
            ({"shell_form": {"breakpoints_A": [0.0, 5.0], "extra": [0.0, 1.0]}}, "unknown key"),
            (
                {"shell_form": {"breakpoints_A": [0.0, 5.0], "order_2_pct": [0.0, -1.0]}},
                "non-negative",
            ),
            (
                {"shell_form": {"breakpoints_A": [0.0, 5.0], "order_2_pct": [0.5, 1.0]}},
                "zero at 0 A",
            ),
            (
                {"shell_form": {"breakpoints_A": [0.0, 5.0], "order_2_pct": [0.0, 1.0, 2.0]}},
                "2 numbers",
            ),
        ],
    )
    def test_rejects(self, table, match):
        with pytest.raises(DataError, match=match):
            validate_harmonic_table(table, "t.toml")

    def test_error_names_the_source(self):
        with pytest.raises(DataError, match=r"^my\.toml: "):
            validate_harmonic_table({}, "my.toml")
