"""GeoPulse command-line interface.

Uses :mod:`argparse` (stdlib only). Deliberately no Click / Typer to keep the
core dependency list small.

Subcommands
-----------
``run``
    Execute a pipeline described by a TOML spec file.
``params``
    List the parameters (value, unit, status, source) after layering your
    own file and ``--set`` overrides over the shipped defaults.
``validate``
    Validate the current build against a published benchmark directory.
``info``
    Print version, install location, and detected optional extras.
``earth list``
    List the built-in 1-D Earth models.

Every subcommand takes the logging flags (``-v``, ``-vv``, ``-q``,
``--log-level``, ``--log-file``); ``run`` and ``params`` also take
``--params FILE`` and ``--set section.name=value``.
"""

from __future__ import annotations

import argparse
import importlib.util
import json
import logging
import sys
from pathlib import Path

from geopulse._version import __version__
from geopulse.config import (
    ParameterSet,
    Status,
    default_parameters,
    load_config,
    load_parameters,
    parse_overrides,
)
from geopulse.exceptions import GeoPulseError
from geopulse.log import LEVELS, configure_logging

__all__ = ["main", "build_parser"]

log = logging.getLogger("geopulse.cli")  # explicit: __name__ is "__main__" under python -m


# --- Detect which optional extras are installed at import time ------------
_EXTRAS = {
    "data": ("xarray", "netCDF4", "pandas"),
    "viz": ("cartopy", "geopandas", "shapely"),
    "earth3d": ("SimPEG",),
    "spice": ("PySpice",),
    "acpf": ("pandapower",),
    "service": ("fastapi", "uvicorn"),
    "dev": ("pytest", "ruff", "mypy"),
}


def _extras_installed() -> dict[str, bool]:
    """Return ``{extra_name: True/False}`` reflecting import availability."""
    status: dict[str, bool] = {}
    for name, modules in _EXTRAS.items():
        status[name] = all(importlib.util.find_spec(m) is not None for m in modules)
    return status


def _load_params(path: str | None, sets: list[str] | None) -> ParameterSet | None:
    """Return the layered parameters the flags ask for, or ``None`` when none were given."""
    if not path and not sets:
        return None
    return load_parameters(path, parse_overrides(sets))


def _cmd_info(_args: argparse.Namespace) -> int:
    """``geopulse info`` — print version and optional-extras status."""
    print(f"GeoPulse v{__version__}")
    print(f"Install location: {Path(__file__).resolve().parent}")
    print(f"Python: {sys.version.split()[0]}")
    print("Installed optional extras:")
    for name, present in _extras_installed().items():
        mark = "yes" if present else "no "
        print(f"  [{mark}] {name}")
    return 0


def _cmd_run(args: argparse.Namespace) -> int:
    """``geopulse run <run.toml>`` — execute a pipeline."""
    cfg = load_config(args.config)
    log.info("Loaded config from %s", args.config)
    log.info(
        "Pipeline: source=%s earth=%s network=%s solver=%s",
        cfg.source.type,
        cfg.earth.type,
        cfg.network.type,
        cfg.solver.type,
    )
    path = args.params or (str(cfg.parameters) if cfg.parameters else None)
    if path is not None or args.set:
        params = load_parameters(path, parse_overrides(args.set))
        if not args.params:  # the spec named the file: its [logging] section applies now
            configure_logging(params, level=_level_from_args(args), file=args.log_file)
    else:
        params = default_parameters()
    counts = ", ".join(f"{n} {k}" for k, n in params.counts().items() if n)
    log.info("Parameters: %s (fingerprint %s)", counts, params.fingerprint())
    # Full pipeline execution ships with Phase 1+.
    log.warning("Pipeline execution is not implemented in Phase 0 (WP1).")
    return 0


def _cmd_params(args: argparse.Namespace) -> int:
    """``geopulse params`` — list the layered parameters."""
    ps = load_parameters(args.params, parse_overrides(args.set))
    shown = [
        p
        for p in ps.params()
        if (not args.status or p.status.value == args.status)
        and (not args.section or p.section == args.section)
    ]
    if args.format == "json":
        wanted = {p.key for p in shown}
        print(json.dumps([r for r in ps.to_records() if r["key"] in wanted], indent=2, default=str))
    elif args.format == "md":
        print(ps.table_md(shown))
    else:
        width = max((len(p.key) for p in shown), default=3)
        for p in shown:
            unit = f" {p.unit}" if p.unit else ""
            print(f"{p.key:<{width}}  {p.status.value:<8}  {p.value!r}{unit}")
        counts = ", ".join(f"{n} {k}" for k, n in ps.counts().items() if n)
        print(f"\n{len(ps.params())} parameters: {counts}; fingerprint {ps.fingerprint()}")
    return 0


def _cmd_validate(args: argparse.Namespace) -> int:
    """``geopulse validate <benchmark_dir>`` — validate against a benchmark."""
    p = Path(args.benchmark_dir)
    if not p.is_dir():
        log.error("Benchmark directory not found: %s", p)
        return 1
    log.info("Benchmark validation is not implemented in Phase 0 (WP2).")
    return 0


def _cmd_earth_list(_args: argparse.Namespace) -> int:
    """``geopulse earth list`` — list built-in 1-D Earth models."""
    try:
        from geopulse.earth.library import list_models

        for name in list_models():
            print(name)
    except Exception as exc:  # pragma: no cover - library ships in Phase 1
        log.error("Cannot list models: %s", exc)
        return 1
    return 0


def _log_flags() -> argparse.ArgumentParser:
    """Parent parser that adds the logging flags to every subcommand."""
    parent = argparse.ArgumentParser(add_help=False)
    group = parent.add_argument_group("logging")
    group.add_argument(
        "-v", "--verbose", action="count", default=0, help="-v shows INFO, -vv shows DEBUG"
    )
    group.add_argument("-q", "--quiet", action="store_true", help="show errors only")
    group.add_argument(
        "--log-level", choices=LEVELS, type=str.upper, help="explicit level; wins over -v and -q"
    )
    group.add_argument("--log-file", help="also append the log lines to this file")
    return parent


def _param_flags() -> argparse.ArgumentParser:
    """Parent parser that adds the parameter-layer flags (``--params``, ``--set``)."""
    parent = argparse.ArgumentParser(add_help=False)
    group = parent.add_argument_group("parameters")
    group.add_argument("--params", metavar="FILE", help="parameter TOML merged over the defaults")
    group.add_argument(
        "--set",
        action="append",
        metavar="SECTION.NAME=VALUE",
        help="override one parameter (repeatable), e.g. --set acpf.v_tol=1e-4",
    )
    return parent


def _level_from_args(args: argparse.Namespace) -> str | None:
    """Return the log level the flags ask for, or ``None`` to fall back to env / parameters."""
    if args.log_level:
        return str(args.log_level)
    if args.quiet:
        return "ERROR"
    if args.verbose:
        return "DEBUG" if args.verbose >= 2 else "INFO"
    return None


def build_parser() -> argparse.ArgumentParser:
    """Construct the argparse parser used by :func:`main`."""
    flags = _log_flags()
    param_flags = _param_flags()
    parser = argparse.ArgumentParser(
        prog="geopulse",
        description="GeoPulse — geomagnetically induced current engine.",
    )
    parser.add_argument("--version", action="version", version=f"geopulse {__version__}")
    subparsers = parser.add_subparsers(dest="command", required=True)

    p_run = subparsers.add_parser(
        "run", parents=[flags, param_flags], help="Run a pipeline from a TOML spec."
    )
    p_run.add_argument("config", help="Path to the pipeline spec (TOML).")
    p_run.set_defaults(func=_cmd_run)

    p_params = subparsers.add_parser(
        "params",
        parents=[flags, param_flags],
        help="List parameters with unit, status and source.",
    )
    p_params.add_argument("--status", choices=[s.value for s in Status], help="only this status")
    p_params.add_argument("--section", help="only this section, e.g. acpf")
    p_params.add_argument("--format", choices=["table", "md", "json"], default="table")
    p_params.set_defaults(func=_cmd_params)

    p_val = subparsers.add_parser("validate", parents=[flags], help="Validate against a benchmark.")
    p_val.add_argument("benchmark_dir", help="Path to a benchmark directory.")
    p_val.set_defaults(func=_cmd_validate)

    p_info = subparsers.add_parser(
        "info", parents=[flags], help="Show version and installed extras."
    )
    p_info.set_defaults(func=_cmd_info)

    p_earth = subparsers.add_parser("earth", parents=[flags], help="Earth-model commands.")
    earth_sub = p_earth.add_subparsers(dest="earth_command", required=True)
    p_earth_list = earth_sub.add_parser("list", parents=[flags], help="List built-in earth models.")
    p_earth_list.set_defaults(func=_cmd_earth_list)

    return parser


def main(argv: list[str] | None = None) -> int:
    """CLI entry point.

    Parameters
    ----------
    argv : list of str, optional
        Argument vector for testing. Defaults to :data:`sys.argv[1:]`.

    Returns
    -------
    int
        Process exit code: 0 on success; on a :class:`~geopulse.exceptions.GeoPulseError`
        the error's ``exit_code`` (2 configuration, 3 data/topology, 4 convergence,
        5 not implemented, 6 missing optional dependency, 1 otherwise).
    """
    parser = build_parser()
    args = parser.parse_args(argv)
    configured = False
    try:
        params = _load_params(getattr(args, "params", None), getattr(args, "set", None))
        configure_logging(params, level=_level_from_args(args), file=args.log_file)
        configured = True
        return int(args.func(args))
    except GeoPulseError as exc:
        if configured:
            # The one place an error is logged: here, at the run boundary, never inside the library.
            log.error("%s", exc, exc_info=args.verbose >= 2)
        else:  # logging itself could not be set up (bad parameter file, bad level)
            print(f"geopulse: error: {exc}", file=sys.stderr)
        return exc.exit_code


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
