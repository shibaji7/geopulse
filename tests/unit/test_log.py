"""Tests for :mod:`geopulse.log`: levels, precedence, handlers, and import hygiene."""

from __future__ import annotations

import io
import logging
import subprocess
import sys

import pytest

from geopulse import log as gplog
from geopulse.exceptions import ConfigurationError


class FakeParams:
    """Minimal parameter-set stand-in: ``has`` / ``get`` over ``(section, name)`` keys."""

    def __init__(self, **values: str) -> None:
        self._v = {("logging", k): v for k, v in values.items()}

    def has(self, section: str, name: str) -> bool:
        return (section, name) in self._v

    def get(self, section: str, name: str) -> str:
        return self._v[(section, name)]


@pytest.fixture(autouse=True)
def _restore_geopulse_logger():
    """Undo whatever a test did to the shared ``geopulse`` logger tree."""
    root = logging.getLogger("geopulse")
    handlers, level = list(root.handlers), root.level
    yield
    for h in list(root.handlers):
        if h not in handlers:
            root.removeHandler(h)
            h.close()
    root.setLevel(level)
    for name in list(gplog._overridden):
        logging.getLogger(name).setLevel(logging.NOTSET)
    gplog._overridden.clear()


class TestLevelNumber:
    @pytest.mark.parametrize(
        ("given", "expected"),
        [("DEBUG", 10), ("info", 20), (" Warning ", 30), ("ERROR", 40), ("critical", 50), (25, 25)],
    )
    def test_names_and_numbers(self, given, expected):
        assert gplog.level_number(given) == expected

    def test_unknown_name_is_a_configuration_error(self):
        with pytest.raises(ConfigurationError, match="must be one of"):
            gplog.level_number("LOUD")


class TestParseLevels:
    def test_short_and_full_names(self):
        out = gplog.parse_levels("solver=DEBUG, geopulse.acpf.coupling=info")
        assert out == {"geopulse.solver": logging.DEBUG, "geopulse.acpf.coupling": logging.INFO}

    def test_empty_text(self):
        assert gplog.parse_levels("") == {}
        assert gplog.parse_levels(" , ") == {}

    def test_item_without_equals(self):
        with pytest.raises(ConfigurationError, match="package=LEVEL"):
            gplog.parse_levels("solver")

    def test_bad_level(self):
        with pytest.raises(ConfigurationError):
            gplog.parse_levels("solver=LOUD")


class TestResolveLevel:
    def test_default_is_warning(self):
        assert gplog.resolve_level(env={}) == logging.WARNING

    def test_parameters_beat_the_default(self):
        assert gplog.resolve_level(params=FakeParams(level="INFO"), env={}) == logging.INFO

    def test_environment_beats_parameters(self):
        env = {gplog.ENV_VAR: "ERROR"}
        assert gplog.resolve_level(params=FakeParams(level="INFO"), env=env) == logging.ERROR

    def test_argument_beats_environment(self):
        env = {gplog.ENV_VAR: "ERROR"}
        assert gplog.resolve_level("DEBUG", FakeParams(level="INFO"), env) == logging.DEBUG

    def test_empty_argument_falls_through(self):
        assert gplog.resolve_level("", env={gplog.ENV_VAR: "INFO"}) == logging.INFO

    def test_bad_environment_value(self):
        with pytest.raises(ConfigurationError):
            gplog.resolve_level(env={gplog.ENV_VAR: "LOUD"})


class TestConfigureLogging:
    def test_console_lines_use_the_stream_and_level(self):
        buf = io.StringIO()
        logger = gplog.configure_logging(level="INFO", stream=buf)
        logging.getLogger("geopulse.solver.nam").info("hello %s", "world")
        logging.getLogger("geopulse.solver.nam").debug("hidden")
        assert logger.name == "geopulse"
        out = buf.getvalue()
        assert "hello world" in out
        assert "hidden" not in out
        assert "geopulse.solver.nam" in out

    def test_calling_twice_does_not_double_lines(self):
        buf = io.StringIO()
        gplog.configure_logging(level="INFO", stream=buf)
        gplog.configure_logging(level="INFO", stream=buf)
        logging.getLogger("geopulse.x").info("once")
        assert buf.getvalue().count("once") == 1

    def test_users_own_handlers_are_left_alone(self):
        mine = logging.NullHandler()
        logging.getLogger("geopulse").addHandler(mine)
        gplog.configure_logging(level="INFO", stream=io.StringIO())
        gplog.configure_logging(level="INFO", stream=io.StringIO())
        assert mine in logging.getLogger("geopulse").handlers

    def test_root_logger_is_not_touched(self):
        root = logging.getLogger()
        before = (list(root.handlers), root.level)
        gplog.configure_logging(level="DEBUG", stream=io.StringIO())
        assert (list(root.handlers), root.level) == before

    def test_file_receives_the_same_lines_and_appends(self, tmp_path):
        target = tmp_path / "logs" / "run.log"
        gplog.configure_logging(level="INFO", file=target, stream=io.StringIO())
        logging.getLogger("geopulse.io").info("first")
        gplog.configure_logging(level="INFO", file=target, stream=io.StringIO())
        logging.getLogger("geopulse.io").info("second")
        text = target.read_text(encoding="utf-8")
        assert "first" in text
        assert "second" in text

    def test_per_package_levels_then_reset(self):
        buf = io.StringIO()
        gplog.configure_logging(level="WARNING", levels="solver=DEBUG", stream=buf)
        logging.getLogger("geopulse.solver.nam").debug("solver detail")
        logging.getLogger("geopulse.acpf").debug("acpf detail")
        assert "solver detail" in buf.getvalue()
        assert "acpf detail" not in buf.getvalue()
        gplog.configure_logging(level="WARNING", stream=buf)
        assert logging.getLogger("geopulse.solver").level == logging.NOTSET

    def test_everything_can_come_from_the_parameters(self, tmp_path):
        target = tmp_path / "p.log"
        params = FakeParams(
            level="INFO", file=str(target), levels="acpf=DEBUG", format="%(levelname)s|%(message)s"
        )
        buf = io.StringIO()
        gplog.configure_logging(params, stream=buf)
        logging.getLogger("geopulse.acpf.coupling").debug("detail")
        assert buf.getvalue().strip() == "DEBUG|detail"
        assert "DEBUG|detail" in target.read_text(encoding="utf-8")

    def test_bad_level_raises_before_installing_handlers(self):
        before = list(logging.getLogger("geopulse").handlers)
        with pytest.raises(ConfigurationError):
            gplog.configure_logging(level="LOUD")
        assert list(logging.getLogger("geopulse").handlers) == before


class TestSetLogLevel:
    def test_adds_a_console_handler_when_none_is_ours(self):
        gplog.set_log_level("DEBUG")
        root = logging.getLogger("geopulse")
        assert any(getattr(h, gplog._HANDLER_MARK, False) for h in root.handlers)
        assert root.level == logging.DEBUG

    def test_package_level(self):
        gplog.set_log_level("INFO", package="acpf")
        assert logging.getLogger("geopulse.acpf").level == logging.INFO

    def test_bad_level(self):
        with pytest.raises(ConfigurationError):
            gplog.set_log_level("LOUD")


class TestImportHygiene:
    def test_geopulse_logger_has_only_a_null_handler(self):
        handlers = logging.getLogger("geopulse").handlers
        assert any(isinstance(h, logging.NullHandler) for h in handlers)

    def test_importing_geopulse_prints_nothing_and_leaves_the_root_alone(self):
        code = (
            "import logging, sys\n"
            "before = (list(logging.getLogger().handlers), logging.getLogger().level)\n"
            "import geopulse, geopulse.solver.nam, geopulse.acpf.coupling\n"
            "after = (list(logging.getLogger().handlers), logging.getLogger().level)\n"
            "assert before == after\n"
            "logging.getLogger('geopulse.solver.nam').warning('never shown without configuration')\n"
        )
        proc = subprocess.run(
            [sys.executable, "-W", "error", "-c", code], capture_output=True, text=True, check=False
        )
        assert proc.returncode == 0, proc.stderr
        assert proc.stdout == ""
        # The stdlib "last resort" handler is bypassed because geopulse carries a NullHandler.
        assert proc.stderr == ""

    def test_loguru_is_not_imported(self):
        code = "import sys, geopulse; sys.exit('loguru' in sys.modules)"
        proc = subprocess.run([sys.executable, "-c", code], check=False)
        assert proc.returncode == 0
