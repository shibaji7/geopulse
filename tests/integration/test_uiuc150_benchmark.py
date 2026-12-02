"""UIUC150 PSS/E + GIC benchmark against PowerWorld Simulator 23.

Builds the UIUC 150-bus synthetic grid (Tennessee footprint) from
``benchmarks/uiuc150/uiuc150bus.{raw,gic}`` with
:func:`geopulse.io.psse_gic.read`, drives it with a uniform 1 V/km eastward
field (PowerWorld direction 90°) and compares with PowerWorld's exported
solution, shipped by PowerModelsGMD.jl (``test/data/pw_csv/verification``,
commit ``e63305a``):

* bus DC voltages and substation neutral voltages,
* line induced voltages and per-phase line DC flows,
* per-phase effective transformer GIC (``GICXFIEffective1``).

Tolerance: 1 % relative, with an absolute floor of 0.01 V or 0.01 A so that
values near zero (a 0.09 A transformer, 0.0002 V neutrals) are not judged on
rounding.

Every UIUC150 substation has ``RG = 0``; PowerWorld then estimates a
resistance from an unpublished formula. The recovered values in
``powerworld_rg.csv`` (see ``derive_powerworld_rg.py``) are passed as
``rg_ohm``. The substation-voltage check therefore leans on PowerWorld's
own numbers; the bus, line and transformer checks do not.
"""

from __future__ import annotations

import csv
import warnings
from pathlib import Path

import numpy as np
import pytest

from geopulse.exceptions import AssumptionWarning
from geopulse.io.psse_gic import effective_gic, read
from geopulse.network.powergrid import PowerGridNetwork
from geopulse.solver.nam import NAMSolver

BENCH = Path(__file__).parent.parent.parent / "benchmarks" / "uiuc150"
RAW = BENCH / "uiuc150bus.raw"
GIC = BENCH / "uiuc150bus.gic"

RTOL = 1e-2
ATOL = 1e-2

pytestmark = [
    pytest.mark.integration,
    pytest.mark.skipif(
        not RAW.is_file() or not GIC.is_file(), reason="UIUC150 benchmark data not present"
    ),
]


def _rows(name: str) -> list[list[str]]:
    with (BENCH / name).open() as fh:
        return [r for r in csv.reader(fh) if r and not r[0].startswith("#")]


def _powerworld_rg() -> dict[int, float]:
    return {int(r[0]): float(r[1]) for r in _rows("powerworld_rg.csv")[1:]}


@pytest.fixture(scope="module")
def solved():
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", AssumptionWarning)
        case = read(RAW, GIC, rg_ohm=_powerworld_rg(), rg_rule="regression")
    net = PowerGridNetwork(case)
    v_th = net.compute_thevenin_voltages(ex_Vm=1e-3, ey_Vm=0.0)
    res = NAMSolver().solve(
        net, net.assemble_network_admittance(), net.assemble_earthing_impedance(), v_th
    )
    return case, net, res, v_th


def _check(label: str, pairs: list[tuple[str, float, float]]) -> None:
    bad = [
        f"{key}: PowerWorld {ref:.6g}, GeoPulse {got:.6g}"
        for key, ref, got in pairs
        if not np.isclose(got, ref, rtol=RTOL, atol=ATOL)
    ]
    assert not bad, f"{label}: {len(bad)} of {len(pairs)} outside tolerance\n" + "\n".join(bad)


def test_bus_dc_voltages(solved):
    _, _, res, _ = solved
    v = dict(zip(res.node_ids, res.node_voltages_V, strict=True))
    rows = _rows("expected_bus.csv")[2:]
    assert len(rows) == 150
    _check("bus", [(r[0], float(r[1]), v[f"dc_bus{r[0]}"]) for r in rows])


def test_substation_neutral_voltages(solved):
    _, _, res, _ = solved
    v = dict(zip(res.node_ids, res.node_voltages_V, strict=True))
    rows = _rows("expected_substation.csv")[2:]
    assert len(rows) == 98
    _check("substation", [(r[0], float(r[1]), v[f"dc_sub{r[0]}"]) for r in rows])


def test_line_induced_voltages_and_flows(solved):
    case, net, res, v_th = solved
    names = [b.branch_id for b in net.get_branches()]
    vth = dict(zip(names, v_th, strict=True))
    current = dict(zip(res.branch_ids, res.branch_currents_A, strict=True))
    rows = [r for r in _rows("expected_branch.csv")[2:] if r[3] == "Line"]
    assert len(rows) == 157
    volts, flows = [], []
    for f, t, ckt, _, v_in, flow in rows:
        name = f"dc_line_{f}_{t}_{ckt}"
        volts.append((name, float(v_in), vth[name]))
        flows.append((name, float(flow), current[name] / 3.0))  # per phase
    _check("line induced voltage", volts)
    _check("line DC flow", flows)


def test_transformer_effective_gic(solved):
    case, _, res, _ = solved
    ieff = effective_gic(case, res)
    rows = _rows("expected_transformer.csv")[2:]
    assert len(rows) == 60
    pairs = []
    for hi, lo, ter, ckt, i_eff, _ in rows:
        # PowerWorld lists the high-voltage bus first; the reader keeps .raw order.
        label = next(
            lab for lab in (f"{hi}_{lo}_{ter}_{ckt}", f"{lo}_{hi}_{ter}_{ckt}") if lab in ieff
        )
        pairs.append((label, float(i_eff), ieff[label]))
    _check("transformer effective GIC", pairs)


def test_powerworld_grounding_is_close_to_the_regression_rule():
    """The recovered PowerWorld RG agrees with PowerModelsGMD's regression to 2.5 %."""
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", AssumptionWarning)
        case = read(RAW, GIC, rg_rule="regression")
    rg = {dn["substation"]: dn["rg_ohm"] for dn in case.dc_nodes if dn["kind"] == "substation"}
    for s, pw in _powerworld_rg().items():
        assert rg[s] == pytest.approx(pw, rel=2.5e-2), s
