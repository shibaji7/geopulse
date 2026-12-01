"""Logging for GeoPulse: which levels exist, how one is chosen, where lines go.

Every module logs through ``logging.getLogger(__name__)``, so the loggers
form the tree ``geopulse``, ``geopulse.solver.nam``,
``geopulse.acpf.coupling`` and so on. The library never configures logging
and never touches the root logger: ``geopulse`` carries a ``NullHandler``,
so nothing is printed until somebody asks. The command line asks for you;
in Python call :func:`configure_logging` (level, console, file, per-package
levels) or :func:`set_log_level`.

Levels, from the most to the least chatty:

* ``DEBUG``: iteration detail, matrix sizes, files loaded.
* ``INFO``: one line per stage (a solve, a coupling run, a file read).
* ``WARNING``: something is wrong with the result (a limit cycle, a table
  clamped, an AC power flow that did not converge).
* ``ERROR``: a run failed; logged by the command line just before exit.
* ``CRITICAL``: not used by the library; accepted so every standard name works.

The level is chosen, first match wins: the ``level`` argument (command-line
``-v``, ``-vv``, ``-q``, ``--log-level``), then the environment variable
``GEOPULSE_LOG_LEVEL``, then ``logging.level`` of the parameters, then
``WARNING``.
"""

from __future__ import annotations

import logging
import os
import pathlib
import sys
from typing import IO, Any, Protocol

from geopulse.exceptions import ConfigurationError

__all__ = [
    "DEFAULT_LEVEL",
    "ENV_VAR",
    "LEVELS",
    "ROOT_NAME",
    "configure_logging",
    "level_number",
    "parse_levels",
    "resolve_level",
    "set_log_level",
]

LEVELS = ("DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL")
DEFAULT_LEVEL = "WARNING"
ENV_VAR = "GEOPULSE_LOG_LEVEL"
DEFAULT_FORMAT = "%(asctime)s %(levelname)-7s %(name)s: %(message)s"
ROOT_NAME = "geopulse"
_HANDLER_MARK = "_geopulse_handler"
# Packages whose level a previous configure_logging call set, so the next call can reset them.
_overridden: set[str] = set()


class _ParamsLike(Protocol):
    """The two methods of a parameter set this module reads (``[logging]`` keys)."""

    def has(self, section: str, name: str) -> bool:
        """Return whether the parameter exists and has a value."""
        ...

    def get(self, section: str, name: str) -> Any:
        """Return the parameter's value."""
        ...


def level_number(level: str | int) -> int:
    """Turn a level name (any case) or number into the standard-library number.

    Parameters
    ----------
    level : str or int
        ``"DEBUG"``, ``"info"``, ``30`` and so on.

    Returns
    -------
    int
        The numeric level.

    Raises
    ------
    ConfigurationError
        If the name is not one of :data:`LEVELS`.
    """
    if isinstance(level, int):
        return level
    name = str(level).strip().upper()
    if name not in LEVELS:
        raise ConfigurationError(f"logging level {level!r} must be one of {', '.join(LEVELS)}")
    return int(getattr(logging, name))


def _full_name(package: str) -> str:
    """``"solver"`` -> ``"geopulse.solver"``; a full name passes through."""
    if package == ROOT_NAME or package.startswith(ROOT_NAME + "."):
        return package
    return f"{ROOT_NAME}.{package}"


def parse_levels(text: str) -> dict[str, int]:
    """Parse per-package levels such as ``"solver=DEBUG, acpf=INFO"``.

    Parameters
    ----------
    text : str
        Comma-separated ``package=LEVEL`` items. A package is a name under
        ``geopulse`` (``solver``) or a full name (``geopulse.solver.nam``).

    Returns
    -------
    dict[str, int]
        ``{full logger name: numeric level}``; empty for empty text.

    Raises
    ------
    ConfigurationError
        If an item has no ``=`` or an unknown level.
    """
    out: dict[str, int] = {}
    for item in (s.strip() for s in str(text).split(",")):
        if not item:
            continue
        if "=" not in item:
            raise ConfigurationError(f"logging levels item {item!r} must look like package=LEVEL")
        pkg, lvl = (s.strip() for s in item.split("=", 1))
        out[_full_name(pkg)] = level_number(lvl)
    return out


def _param(params: _ParamsLike | None, name: str, default: str) -> str:
    """One ``[logging]`` value as text, or ``default`` when there is none."""
    if params is not None and params.has("logging", name):
        return str(params.get("logging", name))
    return default


def resolve_level(
    level: str | int | None = None,
    params: _ParamsLike | None = None,
    env: dict[str, str] | None = None,
) -> int:
    """Pick the level: argument, then ``GEOPULSE_LOG_LEVEL``, then parameters, then ``WARNING``.

    Parameters
    ----------
    level : str or int, optional
        An explicit level (for example from a command-line flag); wins over everything.
    params : parameter set, optional
        An object whose ``[logging]`` section may hold ``level``.
    env : dict, optional
        The environment to read; ``None`` means ``os.environ``.

    Returns
    -------
    int
        The numeric level.

    Raises
    ------
    ConfigurationError
        If the chosen level is not a valid name.
    """
    environ = os.environ if env is None else env
    if level not in (None, ""):
        return level_number(level)  # type: ignore[arg-type]
    return level_number(environ.get(ENV_VAR) or _param(params, "level", DEFAULT_LEVEL))


def _drop_our_handlers(logger: logging.Logger) -> None:
    """Remove (and close) handlers a previous call installed; the user's are left alone."""
    for h in list(logger.handlers):
        if getattr(h, _HANDLER_MARK, False):
            logger.removeHandler(h)
            h.close()


def _install(logger: logging.Logger, handler: logging.Handler, fmt: str) -> None:
    """Attach a handler marked as ours, with the given format."""
    handler.setFormatter(logging.Formatter(fmt))
    setattr(handler, _HANDLER_MARK, True)
    logger.addHandler(handler)


def configure_logging(
    params: _ParamsLike | None = None,
    level: str | int | None = None,
    file: str | pathlib.Path | None = None,
    levels: str | None = None,
    stream: IO[str] | None = None,
) -> logging.Logger:
    """Install console (and optional file) handlers on the ``geopulse`` logger and set levels.

    Safe to call again: handlers from the previous call are replaced, so
    lines are never doubled. The root logger is not touched.

    Parameters
    ----------
    params : parameter set, optional
        Its ``[logging]`` section supplies level, file, per-package levels
        and format unless an argument overrides them.
    level : str or int, optional
        Overall level; see :func:`resolve_level` for the order of precedence.
    file : str or pathlib.Path, optional
        A log file that receives the same lines (appended). Default:
        ``logging.file`` of ``params``; empty means none.
    levels : str, optional
        Per-package levels such as ``"solver=DEBUG,acpf=INFO"``.
    stream : file-like, optional
        Where console lines go. Default: standard error.

    Returns
    -------
    logging.Logger
        The ``geopulse`` logger.

    Raises
    ------
    ConfigurationError
        If a level name or the ``levels`` text is invalid.
    """
    logger = logging.getLogger(ROOT_NAME)
    number = resolve_level(level, params)
    per_package = parse_levels(levels if levels is not None else _param(params, "levels", ""))
    fmt = _param(params, "format", DEFAULT_FORMAT)
    path = str(file) if file is not None else _param(params, "file", "")
    _drop_our_handlers(logger)
    _install(logger, logging.StreamHandler(stream if stream is not None else sys.stderr), fmt)
    if path:
        target = pathlib.Path(path)
        target.parent.mkdir(parents=True, exist_ok=True)
        _install(logger, logging.FileHandler(target, encoding="utf-8"), fmt)
    logger.setLevel(number)
    for name in _overridden - per_package.keys():
        logging.getLogger(name).setLevel(logging.NOTSET)
    for name, num in per_package.items():
        logging.getLogger(name).setLevel(num)
    _overridden.clear()
    _overridden.update(per_package)
    return logger


def set_log_level(level: str | int, package: str | None = None) -> None:
    """Set the level of the whole library or one package, and make sure something prints.

    If no handler of ours is installed yet, a console handler is added so
    that asking for ``DEBUG`` shows something.

    Parameters
    ----------
    level : str or int
        A level name (any case) or number.
    package : str, optional
        A name under ``geopulse`` (``"solver"``) or a full name; ``None``
        means the whole library.

    Raises
    ------
    ConfigurationError
        If the level name is invalid.
    """
    number = level_number(level)
    root = logging.getLogger(ROOT_NAME)
    if not any(getattr(h, _HANDLER_MARK, False) for h in root.handlers):
        _install(root, logging.StreamHandler(sys.stderr), DEFAULT_FORMAT)
    if package is None:
        root.setLevel(number)
    else:
        name = _full_name(package)
        logging.getLogger(name).setLevel(number)
        _overridden.add(name)
