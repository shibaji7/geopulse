"""Tests for :mod:`geopulse.cli`: logging flags and exception-to-exit-code mapping."""

from __future__ import annotations

import logging

import pytest

from geopulse import cli
from geopulse import exceptions as ex
from geopulse import log as gplog


@pytest.fixture(autouse=True)
def _restore_geopulse_logger():
    root = logging.getLogger("geopulse")
    handlers, level = list(root.handlers), root.level
    yield
    for h in list(root.handlers):
        if h not in handlers:
            root.removeHandler(h)
            h.close()
    root.setLevel(level)
    gplog._overridden.clear()


class TestBasics:
    def test_info_succeeds(self, capsys):
        assert cli.main(["info"]) == 0
        assert "GeoPulse v" in capsys.readouterr().out

    def test_earth_list_succeeds(self, capsys):
        assert cli.main(["earth", "list"]) == 0
        assert "quebec_7layer" in capsys.readouterr().out

    def test_missing_subcommand_exits_with_usage_error(self):
        with pytest.raises(SystemExit) as info:
            cli.main([])
        assert info.value.code == 2


class TestLoggingFlags:
    @pytest.mark.parametrize(
        ("flags", "level"),
        [
            ([], logging.WARNING),
            (["-v"], logging.INFO),
            (["-vv"], logging.DEBUG),
            (["-q"], logging.ERROR),
            (["--log-level", "debug"], logging.DEBUG),
            (["-q", "--log-level", "INFO"], logging.INFO),
        ],
    )
    def test_flags_set_the_geopulse_logger_level(self, flags, level, monkeypatch):
        monkeypatch.delenv(gplog.ENV_VAR, raising=False)
        assert cli.main(["info", *flags]) == 0
        assert logging.getLogger("geopulse").level == level

    def test_environment_variable_is_used_when_no_flag_is_given(self, monkeypatch):
        monkeypatch.setenv(gplog.ENV_VAR, "DEBUG")
        cli.main(["info"])
        assert logging.getLogger("geopulse").level == logging.DEBUG

    def test_a_flag_beats_the_environment(self, monkeypatch):
        monkeypatch.setenv(gplog.ENV_VAR, "DEBUG")
        cli.main(["info", "-q"])
        assert logging.getLogger("geopulse").level == logging.ERROR

    def test_log_file_receives_lines(self, tmp_path, monkeypatch):
        monkeypatch.delenv(gplog.ENV_VAR, raising=False)
        target = tmp_path / "run.log"
        cli.main(["run", str(tmp_path / "missing.toml"), "--log-file", str(target)])
        assert "Config file not found" in target.read_text(encoding="utf-8")


class TestErrorMapping:
    def test_missing_config_returns_2_and_logs_one_error_line(self, tmp_path, capsys):
        code = cli.main(["run", str(tmp_path / "missing.toml")])
        assert code == 2
        err = capsys.readouterr().err
        assert err.count("Config file not found") == 1
        assert "ERROR" in err
        assert "Traceback" not in err

    def test_traceback_only_with_vv(self, tmp_path, capsys):
        cli.main(["run", str(tmp_path / "missing.toml"), "-vv"])
        assert "Traceback" in capsys.readouterr().err

    @pytest.mark.parametrize(
        ("exc", "code"),
        [
            (ex.ConfigurationError("c"), 2),
            (ex.DataError("d"), 3),
            (ex.TopologyError("t"), 3),
            (ex.ConvergenceError("v"), 4),
            (ex.NotImplementedYetError("n"), 5),
            (ex.OptionalDependencyError("p", "x"), 6),
            (ex.GeoPulseError("g"), 1),
        ],
    )
    def test_each_error_class_maps_to_its_exit_code(self, exc, code, monkeypatch):
        def boom(_args):
            raise exc

        monkeypatch.setattr(cli, "_cmd_info", boom)
        assert cli.main(["info"]) == code

    def test_hint_is_shown(self, monkeypatch, capsys):
        def boom(_args):
            raise ex.ConfigurationError("bad", hint="fix it like so")

        monkeypatch.setattr(cli, "_cmd_info", boom)
        cli.main(["info"])
        assert "fix it like so" in capsys.readouterr().err

    def test_foreign_exceptions_are_not_swallowed(self, monkeypatch):
        def boom(_args):
            raise RuntimeError("a genuine bug")

        monkeypatch.setattr(cli, "_cmd_info", boom)
        with pytest.raises(RuntimeError, match="genuine bug"):
            cli.main(["info"])


SPEC = """\
parameters = "p.toml"

[source]
type = "synthetic"

[earth]
type = "layered_1d"

[network]
type = "powergrid"
"""


class TestParamsCommand:
    def test_table_lists_every_parameter_and_a_fingerprint(self, capsys):
        assert cli.main(["params"]) == 0
        out = capsys.readouterr().out
        assert "acpf.v_tol" in out and "devices.k_shell_form_Mvar_per_A" in out
        assert "15 parameters: 5 assumed, 10 setting; fingerprint " in out

    def test_status_filter(self, capsys):
        cli.main(["params", "--status", "assumed"])
        lines = [ln for ln in capsys.readouterr().out.splitlines() if ln.startswith("devices.")]
        assert len(lines) == 5
        assert all("assumed" in ln for ln in lines)

    def test_section_filter_and_json(self, capsys):
        import json

        cli.main(["params", "--section", "acpf", "--format", "json"])
        records = json.loads(capsys.readouterr().out)
        assert [r["key"] for r in records] == ["acpf.mode", "acpf.max_iter", "acpf.v_tol"]

    def test_markdown(self, capsys):
        cli.main(["params", "--section", "policy", "--format", "md"])
        out = capsys.readouterr().out.splitlines()
        assert out[0] == "| key | value | unit | status | source |"
        assert len(out) == 3

    def test_set_overrides_are_applied_and_marked(self, capsys):
        cli.main(["params", "--section", "acpf", "--set", "acpf.v_tol=1e-4"])
        assert "override" in capsys.readouterr().out

    def test_params_file_is_layered(self, tmp_path, capsys):
        f = tmp_path / "p.toml"
        f.write_text("[acpf]\nmax_iter = 7\n", encoding="utf-8")
        cli.main(["params", "--params", str(f), "--section", "acpf"])
        assert "7" in capsys.readouterr().out

    def test_typo_is_exit_2_with_a_hint_even_before_logging_exists(self, capsys):
        assert cli.main(["params", "--set", "acpf.v_tl=1"]) == 2
        err = capsys.readouterr().err
        assert "no parameter acpf.v_tl" in err and "hint:" in err

    def test_bad_params_file_is_exit_2(self, tmp_path, capsys):
        assert cli.main(["params", "--params", str(tmp_path / "gone.toml")]) == 2
        assert "not found" in capsys.readouterr().err

    def test_malformed_set_is_exit_2(self, capsys):
        assert cli.main(["params", "--set", "novalue"]) == 2
        assert "section.name=value" in capsys.readouterr().err


class TestRunCommand:
    def test_toml_spec_runs_and_reports_parameters(self, tmp_path, capsys, monkeypatch):
        monkeypatch.delenv(gplog.ENV_VAR, raising=False)
        spec = tmp_path / "run.toml"
        spec.write_text(SPEC.replace('parameters = "p.toml"\n', ""), encoding="utf-8")
        assert cli.main(["run", str(spec), "-v"]) == 0
        err = capsys.readouterr().err
        assert "Pipeline: source=synthetic" in err
        assert "Parameters: 5 assumed, 10 setting (fingerprint " in err

    def test_the_parameter_file_named_by_the_spec_configures_logging(
        self, tmp_path, monkeypatch, capsys
    ):
        monkeypatch.delenv(gplog.ENV_VAR, raising=False)
        (tmp_path / "p.toml").write_text('[logging]\nlevel = "INFO"\n', encoding="utf-8")
        spec = tmp_path / "run.toml"
        spec.write_text(SPEC, encoding="utf-8")
        assert cli.main(["run", str(spec)]) == 0
        assert logging.getLogger("geopulse").level == logging.INFO
        assert "1 override" in capsys.readouterr().err

    def test_set_flag_reaches_the_run(self, tmp_path, monkeypatch, capsys):
        monkeypatch.delenv(gplog.ENV_VAR, raising=False)
        spec = tmp_path / "run.toml"
        spec.write_text(SPEC.replace('parameters = "p.toml"\n', ""), encoding="utf-8")
        cli.main(["run", str(spec), "-v", "--set", "acpf.v_tol=1e-4"])
        assert "1 override" in capsys.readouterr().err

    def test_yaml_spec_is_rejected_with_exit_2(self, tmp_path, capsys):
        spec = tmp_path / "run.yaml"
        spec.write_text("geopulse: {}\n", encoding="utf-8")
        assert cli.main(["run", str(spec)]) == 2
        assert "no longer supported" in capsys.readouterr().err


class TestRunWithExplicitParams:
    def test_the_params_flag_wins_over_the_spec_and_logging_comes_from_it(
        self, tmp_path, monkeypatch, capsys
    ):
        monkeypatch.delenv(gplog.ENV_VAR, raising=False)
        (tmp_path / "p.toml").write_text('[logging]\nlevel = "ERROR"\n', encoding="utf-8")
        other = tmp_path / "other.toml"
        other.write_text('[logging]\nlevel = "INFO"\n', encoding="utf-8")
        spec = tmp_path / "run.toml"
        spec.write_text(SPEC, encoding="utf-8")
        assert cli.main(["run", str(spec), "--params", str(other)]) == 0
        assert logging.getLogger("geopulse").level == logging.INFO
        assert "Parameters:" in capsys.readouterr().err


class TestValidateCommand:
    def test_missing_directory_is_exit_1(self, tmp_path, capsys):
        assert cli.main(["validate", str(tmp_path / "nope")]) == 1
        assert "Benchmark directory not found" in capsys.readouterr().err

    def test_existing_directory_is_exit_0(self, tmp_path):
        assert cli.main(["validate", str(tmp_path)]) == 0
