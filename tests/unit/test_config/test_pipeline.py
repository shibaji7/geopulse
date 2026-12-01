"""Tests for the TOML pipeline spec (:mod:`geopulse.config.pipeline`)."""

from __future__ import annotations

import pytest

from geopulse.config import GeoPulseConfig, load_config
from geopulse.exceptions import ConfigurationError

VALID = """\
[source]
type = "synthetic"
waveform = "gaussian_pulse"
amplitude_nT = 500.0
duration_s = 3600.0
dt_s = 1.0

[earth]
type = "layered_1d"
model = "quebec_7layer"

[network]
type = "powergrid"
file = "benchmarks/horton2012/network.json"

[solver]
type = "lpm"

[output]
file = "results.hdf5"
format = "hdf5"
"""


def write(tmp_path, text, name="run.toml"):
    path = tmp_path / name
    path.write_text(text, encoding="utf-8")
    return path


class TestLoad:
    def test_valid_spec(self, tmp_path):
        cfg = load_config(write(tmp_path, VALID))
        assert isinstance(cfg, GeoPulseConfig)
        assert cfg.source.waveform == "gaussian_pulse"
        assert cfg.source.amplitude_nT == 500.0
        assert cfg.earth.model == "quebec_7layer"
        assert cfg.network.file == "benchmarks/horton2012/network.json"
        assert cfg.solver.type == "lpm"
        assert cfg.output.format == "hdf5"
        assert cfg.parameters is None

    def test_defaults_for_optional_sections(self, tmp_path):
        text = '[source]\ntype = "synthetic"\n[earth]\ntype = "x"\n[network]\ntype = "y"\n'
        cfg = load_config(write(tmp_path, text))
        assert cfg.solver.type == "lpm" and cfg.solver.options == {}
        assert cfg.output.file == "results.hdf5"
        assert cfg.source.station_id == "SYN"

    def test_geopulse_wrapper_table_is_accepted(self, tmp_path):
        wrapped = "[geopulse.source]\ntype='s'\n[geopulse.earth]\ntype='e'\n[geopulse.network]\ntype='n'\n"
        cfg = load_config(write(tmp_path, wrapped))
        assert cfg.source.type == "s"

    def test_solver_options_table(self, tmp_path):
        text = VALID.replace(
            '[solver]\ntype = "lpm"', '[solver]\ntype = "lpm"\n[solver.options]\ntol = 1e-9'
        )
        assert load_config(write(tmp_path, text)).solver.options == {"tol": 1e-9}

    def test_accepts_a_str_path(self, tmp_path):
        assert load_config(str(write(tmp_path, VALID))).source.type == "synthetic"


class TestParametersKey:
    def test_resolved_relative_to_the_spec_file_not_the_cwd(self, tmp_path, monkeypatch):
        sub = tmp_path / "study"
        sub.mkdir()
        spec = write(sub, 'parameters = "my_params.toml"\n' + VALID)
        monkeypatch.chdir(tmp_path.parent)  # somewhere else entirely
        assert load_config(spec).parameters == sub.resolve() / "my_params.toml"

    def test_inside_the_wrapper_table(self, tmp_path):
        text = (
            '[geopulse]\nparameters = "p.toml"\n[geopulse.source]\ntype="s"\n'
            '[geopulse.earth]\ntype="e"\n[geopulse.network]\ntype="n"\n'
        )
        assert load_config(write(tmp_path, text)).parameters.name == "p.toml"

    def test_must_be_a_string(self, tmp_path):
        with pytest.raises(ConfigurationError, match="file path string"):
            load_config(write(tmp_path, "parameters = 3\n" + VALID))


class TestErrors:
    def test_missing_file(self, tmp_path):
        with pytest.raises(ConfigurationError, match="not found"):
            load_config(tmp_path / "nope.toml")

    @pytest.mark.parametrize("suffix", [".yaml", ".yml", ".YAML"])
    def test_yaml_is_rejected_with_a_migration_hint(self, tmp_path, suffix):
        path = write(tmp_path, "geopulse:\n  source: {}\n", f"run{suffix}")
        with pytest.raises(ConfigurationError, match="no longer supported") as info:
            load_config(path)
        assert "TOML" in info.value.hint

    def test_invalid_toml(self, tmp_path):
        with pytest.raises(ConfigurationError, match="TOML parse error"):
            load_config(write(tmp_path, "[source\ntype ="))

    def test_missing_required_sections_are_listed(self, tmp_path):
        with pytest.raises(ConfigurationError, match=r"\['earth', 'network'\]"):
            load_config(write(tmp_path, '[source]\ntype = "s"\n'))

    def test_unknown_key_names_the_section_and_the_allowed_keys(self, tmp_path):
        text = VALID.replace('model = "quebec_7layer"', 'model = "q"\nmodle = "typo"')
        with pytest.raises(ConfigurationError, match=r"\[earth\] has unknown key") as info:
            load_config(write(tmp_path, text))
        assert "model" in info.value.hint

    def test_missing_required_key_in_a_section(self, tmp_path):
        text = '[source]\namplitude_nT = 1.0\n[earth]\ntype="e"\n[network]\ntype="n"\n'
        with pytest.raises(ConfigurationError, match=r"\[source\]"):
            load_config(write(tmp_path, text))

    def test_section_must_be_a_table(self, tmp_path):
        text = 'source = "x"\n[earth]\ntype="e"\n[network]\ntype="n"\n'
        with pytest.raises(ConfigurationError, match="must be a table"):
            load_config(write(tmp_path, text))


def test_geopulse_wrapper_must_be_a_table(tmp_path):
    with pytest.raises(ConfigurationError, match=r"\[geopulse\] must be a table"):
        load_config(write(tmp_path, "geopulse = 3\n"))
