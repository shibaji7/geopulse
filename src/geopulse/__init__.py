"""GeoPulse — Unified engine for geomagnetically induced currents.

A modular, extensible Python engine that computes GIC, induced voltages, and
total harmonic distortion across grounded infrastructure — submarine cables,
power grids, oil/gas pipelines, and railways — from a single core.

The top-level namespace intentionally exposes only the version string; heavy
submodules are imported lazily on first attribute access to keep ``import
geopulse`` fast (< 0.5 s cold start).

Logging
-------
GeoPulse uses the standard :mod:`logging` module and never configures it:
the ``geopulse`` logger only carries a ``NullHandler``, so importing the
package prints nothing and leaves the host application's handlers alone.
Ask for output with :func:`geopulse.log.configure_logging` or the
``GEOPULSE_LOG_LEVEL`` environment variable on the command line.
"""

from __future__ import annotations

import logging
from typing import TYPE_CHECKING, Any

from geopulse._version import __version__

__all__ = ["__version__"]

logging.getLogger("geopulse").addHandler(logging.NullHandler())


# --- Lazy submodule imports ----------------------------------------------
# Heavy submodules (scipy.sparse in solver, h5py in io, matplotlib in viz)
# are only imported when the user first touches them. This keeps `python -c
# "import geopulse"` under half a second even on slow filesystems.
_LAZY_SUBMODULES = {
    "constants",
    "exceptions",
    "types",
    "sources",
    "earth",
    "efield",
    "network",
    "solver",
    "devices",
    "metrics",
    "uq",
    "io",
    "viz",
    "config",
    "cli",
    "log",
    "future",
    "acpf",
}


def __getattr__(name: str) -> Any:
    """Lazy import of registered submodules."""
    if name in _LAZY_SUBMODULES:
        import importlib

        module = importlib.import_module(f"geopulse.{name}")
        globals()[name] = module
        return module
    raise AttributeError(f"module 'geopulse' has no attribute {name!r}")


if TYPE_CHECKING:  # pragma: no cover - typing only
    from geopulse import (  # noqa: F401
        acpf,
        cli,
        config,
        constants,
        devices,
        earth,
        efield,
        exceptions,
        future,
        io,
        log,
        metrics,
        network,
        solver,
        sources,
        types,
        uq,
        viz,
    )
