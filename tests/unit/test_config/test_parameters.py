"""Tests for the layered parameters: defaults, user files, overrides, policy, fingerprint."""

from __future__ import annotations

import tomllib
import warnings

import pytest

from geopulse.config import (
    Param,
    ParameterSet,
    Status,
    default_parameters,
    load_parameters,
    parse_overrides,
)
from geopulse.config.loader import _default_files
from geopulse.exceptions import (
    AssumptionWarning,
    ConfigurationError,
    MissingParameterError,
)

K_SHELL = ("devices", "k_shell_form_Mvar_per_A")


def write(tmp_path, text, name="params.toml"):
    path = tmp_path / name
    path.write_text(text, encoding="utf-8")
    return path


class TestShippedDefaults:
    def test_every_entry_is_a_complete_table(self):
        """Nothing enters the package without a value, a valid status and a source."""
        valid = {s.value for s in Status}
        files = _default_files()
        assert len(files) >= 4
        for f in files:
            with f.open("rb") as fh:
                data = tomllib.load(fh)
            for section, params in data.items():
                for name, raw in params.items():
                    where = f"{f.name}: {section}.{name}"
                    assert isinstance(raw, dict), where
                    assert {"value", "status", "source"} <= set(raw), where
                    assert raw["status"] in valid, where
                    assert str(raw["source"]).strip(), where

    def test_sections(self):
        assert set(default_parameters().sections()) == {
            "acpf",
            "devices",
            "logging",
            "policy",
            "viz",
        }

    def test_default_values_match_the_old_hard_coded_ones(self):
        """Moving numbers into TOML must not change the physics."""
        ps = default_parameters()
        assert ps.get("acpf", "mode") == "single_pass"
        assert ps.get("acpf", "max_iter") == 20
        assert ps.get("acpf", "v_tol") == 1e-3
        assert ps.get("logging", "level") == "WARNING"
        assert ps.get("policy", "assumed") == "warn"

    def test_statuses(self):
        ps = default_parameters()
        assert ps.param("acpf", "v_tol").status is Status.SETTING
        assert ps.param(*K_SHELL).status is Status.ASSUMED
        assert ps.counts() == {
            "sourced": 0,
            "assumed": 5,
            "unknown": 0,
            "override": 0,
            "setting": 10,
        }

    def test_default_parameters_is_cached(self):
        assert default_parameters() is default_parameters()


class TestUserFile:
    def test_bare_value_becomes_an_override(self, tmp_path):
        ps = load_parameters(write(tmp_path, "[acpf]\nv_tol = 1e-5\n"))
        p = ps.param("acpf", "v_tol")
        assert (p.value, p.status, p.source) == (1e-5, Status.OVERRIDE, "user file")
        assert p.unit == "pu"  # the stored unit is kept

    def test_full_table_keeps_its_status_and_source(self, tmp_path):
        text = (
            "[devices]\nk_shell_form_Mvar_per_A = "
            '{ value = 0.9, status = "sourced", source = "Kappenman 2010, table 3" }\n'
        )
        p = load_parameters(write(tmp_path, text)).param(*K_SHELL)
        assert (p.value, p.status, p.source) == (0.9, Status.SOURCED, "Kappenman 2010, table 3")

    def test_other_values_are_untouched(self, tmp_path):
        ps = load_parameters(write(tmp_path, "[acpf]\nv_tol = 1e-5\n"))
        assert ps.get("acpf", "max_iter") == 20

    def test_unit_is_converted_to_the_stored_unit(self, tmp_path):
        text = '[devices]\nk_shell_form_Mvar_per_A = { value = 900.0, unit = "kvar/A" }\n'
        p = load_parameters(write(tmp_path, text)).param(*K_SHELL)
        assert p.value == pytest.approx(0.9)
        assert p.unit == "Mvar/A"

    def test_unit_of_another_kind_is_an_error_naming_the_parameter(self, tmp_path):
        text = '[devices]\nk_shell_form_Mvar_per_A = { value = 1.0, unit = "V" }\n'
        with pytest.raises(ConfigurationError, match=r"devices\.k_shell_form_Mvar_per_A"):
            load_parameters(write(tmp_path, text))

    def test_unit_on_a_non_number_is_an_error(self, tmp_path):
        text = '[acpf]\nv_tol = { value = "tight", unit = "V" }\n'
        with pytest.raises(ConfigurationError, match="must be a number"):
            load_parameters(write(tmp_path, text))

    def test_typo_in_a_key_suggests_the_right_one(self, tmp_path):
        with pytest.raises(ConfigurationError, match=r"unknown parameter acpf\.v_tl") as info:
            load_parameters(write(tmp_path, "[acpf]\nv_tl = 1\n"))
        assert "v_tol" in (info.value.hint or "")

    def test_typo_in_a_section_suggests_the_right_one(self, tmp_path):
        with pytest.raises(ConfigurationError, match=r"unknown section \[acpff\]") as info:
            load_parameters(write(tmp_path, "[acpff]\nv_tol = 1\n"))
        assert "acpf" in (info.value.hint or "")

    def test_a_section_must_be_a_table(self, tmp_path):
        with pytest.raises(ConfigurationError):
            load_parameters(write(tmp_path, 'acpf = "x"\n'))

    def test_missing_file(self, tmp_path):
        with pytest.raises(ConfigurationError, match="not found"):
            load_parameters(tmp_path / "nope.toml")

    def test_invalid_toml(self, tmp_path):
        with pytest.raises(ConfigurationError, match="invalid TOML"):
            load_parameters(write(tmp_path, "[acpf\nv_tol = "))

    def test_table_without_value(self, tmp_path):
        with pytest.raises(ConfigurationError, match="needs a 'value'"):
            load_parameters(write(tmp_path, '[acpf]\nv_tol = { status = "override" }\n'))

    def test_unknown_status_is_listed(self, tmp_path):
        with pytest.raises(ConfigurationError, match="not one of"):
            load_parameters(write(tmp_path, '[acpf]\nv_tol = { value = 1.0, status = "guess" }\n'))


class TestOverrides:
    def test_applied_last_and_marked(self, tmp_path):
        path = write(tmp_path, "[acpf]\nv_tol = 1e-5\n")
        ps = load_parameters(path, overrides={"acpf.v_tol": 1e-2})
        p = ps.param("acpf", "v_tol")
        assert p.value == 1e-2
        assert p.status is Status.OVERRIDE
        assert p.source.startswith("override of:")

    def test_the_original_set_is_not_mutated(self):
        base = load_parameters()
        changed = base.with_overrides({"acpf.max_iter": 3})
        assert base.get("acpf", "max_iter") == 20
        assert changed.get("acpf", "max_iter") == 3

    def test_key_must_be_section_dot_name(self):
        with pytest.raises(ConfigurationError, match="section.name"):
            load_parameters(overrides={"v_tol": 1})

    def test_unknown_parameter(self):
        with pytest.raises(ConfigurationError, match="no parameter acpf.nope"):
            load_parameters(overrides={"acpf.nope": 1})

    def test_parse_overrides_reads_json_and_falls_back_to_strings(self):
        out = parse_overrides(
            ["acpf.v_tol=1e-4", "acpf.max_iter=7", "logging.level=DEBUG", 'a.b="x"']
        )
        assert out == {"acpf.v_tol": 1e-4, "acpf.max_iter": 7, "logging.level": "DEBUG", "a.b": "x"}

    def test_parse_overrides_needs_an_equals_sign(self):
        with pytest.raises(ConfigurationError, match="section.name=value"):
            parse_overrides(["acpf.v_tol"])

    def test_parse_overrides_none(self):
        assert parse_overrides(None) == {}


class TestValidation:
    @pytest.mark.parametrize(
        ("key", "value", "match"),
        [
            ("acpf.v_tol", -1.0, "must be positive"),
            ("acpf.v_tol", 0.0, "must be positive"),
            ("acpf.max_iter", 0, "integer of at least 1"),
            ("acpf.max_iter", 2.5, "integer of at least 1"),
            ("acpf.max_iter", True, "integer of at least 1"),
            ("acpf.mode", "fast", "acpf.mode must be one of"),
            ("policy.assumed", "loud", "policy.assumed must be one of"),
            ("logging.level", "LOUD", "must be one of"),
            ("logging.levels", "solver", "package=LEVEL"),
            ("devices.k_shell_form_Mvar_per_A", -0.1, "non-negative"),
            ("devices.k_shell_form_Mvar_per_A", "big", "non-negative"),
            ("devices.harmonic_table_path", "", "builtin"),
        ],
    )
    def test_bad_values_are_rejected(self, key, value, match):
        with pytest.raises(ConfigurationError, match=match):
            load_parameters(overrides={key: value})

    def test_good_non_default_values_pass(self):
        ps = load_parameters(
            overrides={"acpf.mode": "iterated", "acpf.max_iter": 5, "logging.levels": "acpf=DEBUG"}
        )
        assert ps.get("acpf", "mode") == "iterated"


class TestLookup:
    def test_missing_parameter_is_a_configuration_error_with_a_hint(self):
        with pytest.raises(ConfigurationError, match=r"no parameter acpf\.nope") as info:
            default_parameters().get("acpf", "nope")
        assert "geopulse params" in info.value.hint

    def test_has(self):
        ps = default_parameters()
        assert ps.has("acpf", "v_tol")
        assert not ps.has("acpf", "nope")
        assert not ps.has("nowhere", "v_tol")

    def test_unknown_value_refuses_to_guess(self):
        unknown = Param("s", "n", "TBD", "m", Status.UNKNOWN, "no source has it yet")
        ps = ParameterSet({"s": {"n": unknown}})
        assert ps.has("s", "n") is False
        with pytest.raises(MissingParameterError, match="no source has it yet") as info:
            ps.get("s", "n")
        assert "[s] n" in info.value.hint

    def test_params_and_sections_keep_file_order(self):
        ps = default_parameters()
        assert ps.sections()[0] == "acpf"
        assert ps.params()[0].key == "acpf.mode"


class TestPublicationPolicy:
    def test_warn_is_the_default_and_names_the_parameter_and_its_source(self):
        with pytest.warns(AssumptionWarning, match=r"devices\.k_shell_form_Mvar_per_A = 0\.8") as w:
            default_parameters().get(*K_SHELL)
        assert "placeholder" in str(w[0].message)

    def test_warning_points_at_the_caller(self):
        with pytest.warns(AssumptionWarning) as w:
            default_parameters().get(*K_SHELL)
        assert w[0].filename == __file__

    def test_error_raises_with_exit_code_2_and_a_hint(self):
        ps = load_parameters(overrides={"policy.assumed": "error"})
        with pytest.raises(ConfigurationError, match="assumed placeholder") as info:
            ps.get(*K_SHELL)
        assert info.value.exit_code == 2
        assert "policy.assumed" in info.value.hint

    def test_ignore_is_silent(self):
        ps = load_parameters(overrides={"policy.assumed": "ignore"})
        with warnings.catch_warnings():
            warnings.simplefilter("error")
            assert ps.get(*K_SHELL) == 0.8

    def test_a_value_you_supply_is_never_flagged(self, tmp_path):
        ps = load_parameters(
            write(tmp_path, "[devices]\nk_shell_form_Mvar_per_A = 1.1\n"),
            overrides={"policy.assumed": "error"},
        )
        with warnings.catch_warnings():
            warnings.simplefilter("error")
            assert ps.get(*K_SHELL) == 1.1

    def test_settings_are_never_flagged(self):
        ps = load_parameters(overrides={"policy.assumed": "error"})
        with warnings.catch_warnings():
            warnings.simplefilter("error")
            assert ps.get("acpf", "v_tol") == 1e-3

    def test_param_lookup_does_not_apply_the_policy(self):
        ps = load_parameters(overrides={"policy.assumed": "error"})
        assert ps.param(*K_SHELL).value == 0.8


class TestReporting:
    def test_fingerprint_is_stable_and_sensitive(self):
        a, b = load_parameters(), load_parameters()
        assert a.fingerprint() == b.fingerprint()
        assert len(a.fingerprint()) == 12
        assert a.fingerprint() != a.with_overrides({"acpf.v_tol": 1e-2}).fingerprint()

    def test_counts_follow_overrides(self):
        counts = load_parameters(overrides={"acpf.v_tol": 1e-2}).counts()
        assert counts["override"] == 1 and counts["setting"] == 9

    def test_table_md_lists_every_parameter(self):
        md = default_parameters().table_md()
        assert md.splitlines()[0] == "| key | value | unit | status | source |"
        assert len(md.splitlines()) == 2 + 15
        assert "| `acpf.v_tol` | 0.001 | pu | setting |" in md

    def test_table_md_subset(self):
        ps = default_parameters()
        md = ps.table_md([ps.param("acpf", "v_tol")])
        assert len(md.splitlines()) == 3

    def test_to_records(self):
        rec = default_parameters().to_records()
        assert len(rec) == 15
        assert {"key", "value", "unit", "status", "source"} == set(rec[0])


class TestShippedDefaultGuards:
    """A malformed *shipped* default must fail loudly (the package must never ship one)."""

    def test_default_must_be_a_table(self):
        from geopulse.config.loader import _parse_entry

        with pytest.raises(ConfigurationError, match="defaults must be tables"):
            _parse_entry("s", "n", 1.0, from_user=False)

    def test_default_needs_a_status(self):
        from geopulse.config.loader import _parse_entry

        with pytest.raises(ConfigurationError, match="missing 'status'"):
            _parse_entry("s", "n", {"value": 1.0, "source": "x"}, from_user=False)

    def test_default_needs_a_source(self):
        from geopulse.config.loader import _parse_entry

        with pytest.raises(ConfigurationError, match="missing 'source'"):
            _parse_entry("s", "n", {"value": 1.0, "status": "assumed"}, from_user=False)

    def test_the_same_table_is_fine_in_a_user_file(self):
        from geopulse.config.loader import _parse_entry

        p = _parse_entry("s", "n", {"value": 1.0}, from_user=True)
        assert (p.status, p.source) == (Status.OVERRIDE, "user file")


def test_compound_units_may_use_dot_or_star_multiplication():
    from geopulse.units import convert

    assert convert(1.0, "ohm.m", "ohm*m") == 1.0
    assert convert(2.0, "kohm.m", "ohm m") == pytest.approx(2000.0)
