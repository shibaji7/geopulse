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
        cli.main(["run", str(tmp_path / "missing.yaml"), "--log-file", str(target)])
        assert "Config file not found" in target.read_text(encoding="utf-8")


class TestErrorMapping:
    def test_missing_config_returns_2_and_logs_one_error_line(self, tmp_path, capsys):
        code = cli.main(["run", str(tmp_path / "missing.yaml")])
        assert code == 2
        err = capsys.readouterr().err
        assert err.count("Config file not found") == 1
        assert "ERROR" in err
        assert "Traceback" not in err

    def test_traceback_only_with_vv(self, tmp_path, capsys):
        cli.main(["run", str(tmp_path / "missing.yaml"), "-vv"])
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
