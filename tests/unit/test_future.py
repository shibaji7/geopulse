"""Contract tests for :mod:`geopulse.future` (documented stubs).

Every module under ``geopulse.future`` must import, carry a docstring, and
raise :class:`~geopulse.exceptions.NotImplementedYetError` from at least one
function; any function that does not raise may only be trivial (a constant
property, or a constructor that records its arguments). That keeps the
package an honest list of what is not there yet.
"""

from __future__ import annotations

import ast
import importlib
import importlib.util
import pkgutil
from pathlib import Path

import pytest

import geopulse.future as future

MODULES = sorted(
    m.name for m in pkgutil.walk_packages(future.__path__, prefix="geopulse.future.") if not m.ispkg
)

# Real modules that were stubs, now moved: the old paths must be gone.
MOVED = [
    "geopulse.devices.cp_unit",
    "geopulse.devices.rectifier",
    "geopulse.earth.unstructured_3d",
    "geopulse.efield.coastal",
    "geopulse.efield.convolution",
    "geopulse.efield.nonuniform",
    "geopulse.io.geojson",
    "geopulse.metrics.exceedance",
    "geopulse.metrics.hotspot",
    "geopulse.network.cable",
    "geopulse.network.graph",
    "geopulse.network.thevenin",
    "geopulse.solver.pyspice_bridge",
    "geopulse.solver.sparse",
    "geopulse.sources.swmf_mhd",
    "geopulse.uq.distributions",
    "geopulse.uq.montecarlo",
    "geopulse.uq.sensitivity",
    "geopulse.viz.spectra",
]


def _functions(tree: ast.AST) -> list[ast.FunctionDef]:
    return [n for n in ast.walk(tree) if isinstance(n, ast.FunctionDef)]


def _raises_not_implemented(fn: ast.FunctionDef) -> bool:
    for node in ast.walk(fn):
        if isinstance(node, ast.Raise) and node.exc is not None:
            target = node.exc.func if isinstance(node.exc, ast.Call) else node.exc
            if getattr(target, "id", None) == "NotImplementedYetError":
                return True
    return False


def test_there_are_20_stub_modules():
    # The 19 moved from the real packages, plus devices.half_cycle_harmonics, which was born here.
    assert len(MOVED) == 19
    assert len(MODULES) == 20


@pytest.mark.parametrize("name", MODULES)
def test_module_imports_and_has_a_docstring(name):
    module = importlib.import_module(name)
    assert module.__doc__ and module.__doc__.strip()


def _is_trivial(fn: ast.FunctionDef) -> bool:
    """A body of at most one plain return or assignment (after the docstring)."""
    body = [
        n for n in fn.body if not (isinstance(n, ast.Expr) and isinstance(n.value, ast.Constant))
    ]
    return len(body) <= 1 and all(
        isinstance(n, (ast.Return, ast.Assign, ast.AnnAssign)) for n in body
    )


@pytest.mark.parametrize("name", MODULES)
def test_stub_functions_raise_not_implemented(name):
    module = importlib.import_module(name)
    tree = ast.parse(Path(module.__file__).read_text(encoding="utf-8"))
    functions = _functions(tree)
    raising = [fn for fn in functions if _raises_not_implemented(fn)]
    assert raising, f"{name} has no function raising NotImplementedYetError"
    offenders = [fn.name for fn in functions if fn not in raising and not _is_trivial(fn)]
    assert not offenders, f"{name}: non-trivial functions that do not raise: {offenders}"


@pytest.mark.parametrize("old", MOVED)
def test_old_stub_paths_are_gone(old):
    assert importlib.util.find_spec(old) is None


def test_every_subpackage_documents_itself():
    for m in pkgutil.walk_packages(future.__path__, prefix="geopulse.future."):
        if m.ispkg:
            assert importlib.import_module(m.name).__doc__


def test_cable_entry_point_target_resolves():
    from geopulse.future.network.cable import CableNetwork

    assert CableNetwork.__name__ == "CableNetwork"
