"""Recover the substation grounding resistances PowerWorld assumed for UIUC150.

Every substation in ``uiuc150bus.gic`` has ``RG = 0``, so PowerWorld estimated
each one from the number of buses and the highest kV in the substation. It
does not export those estimates, and the formula is not published. This script
recovers them from PowerWorld's own solution: for every substation that has a
grounded transformer winding,

    RG = V_neutral / I_ground,   I_ground = sum over windings of (V_bus - V_neutral) / R_winding

with ``V_bus`` and ``V_neutral`` from ``expected_bus.csv`` and
``expected_substation.csv`` and the winding resistances from
:func:`geopulse.io.psse_gic.read`. The result is written to
``powerworld_rg.csv``. Substations without a grounded winding carry no GIC and
are left to the reader's ``rg_rule``.

This uses the PowerWorld substation voltages, so the benchmark's substation
check is not independent of it; the bus voltages, line flows and transformer
currents are the independent checks (see README.md).

Run from the repository root::

    python benchmarks/uiuc150/derive_powerworld_rg.py
"""

from __future__ import annotations

import csv
import warnings
from collections import defaultdict
from pathlib import Path

from geopulse.exceptions import AssumptionWarning
from geopulse.io.psse_gic import read

HERE = Path(__file__).parent
MIN_GROUND_CURRENT_A = 1.0  # three-phase-equivalent amperes


def _rows(name: str) -> list[list[str]]:
    with (HERE / name).open() as fh:
        return list(csv.reader(fh))[2:]


def main() -> None:
    """Write ``powerworld_rg.csv`` next to this script."""
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", AssumptionWarning)
        case = read(HERE / "uiuc150bus.raw", HERE / "uiuc150bus.gic")
    v_bus = {int(r[0]): float(r[1]) for r in _rows("expected_bus.csv")}
    v_sub = {int(r[0]): float(r[1]) for r in _rows("expected_substation.csv")}
    nodes = {dn["row"]: dn for dn in case.dc_nodes}

    i_ground: dict[int, float] = defaultdict(float)
    for br in case.dc_branches:
        if br["status"] != 1 or not br["kind"].startswith(("xf_", "implicit_gsu")):
            continue
        to = nodes[br["to_row"]]
        if to["kind"] != "substation":
            continue
        frm = nodes[br["from_row"]]
        s = to["substation"]
        i_ground[s] += (v_bus[frm["parent_ac_bus"]] - v_sub[s]) / br["resistance_Ohm"]

    out = HERE / "powerworld_rg.csv"
    with out.open("w", newline="") as fh:
        w = csv.writer(fh)
        fh.write("# Substation grounding resistance PowerWorld 23 assumed for UIUC150 (RG = 0\n")
        fh.write("# in the .gic file), recovered by derive_powerworld_rg.py. Ohms.\n")
        w.writerow(["substation", "rg_ohm"])
        for s in sorted(i_ground):
            if abs(i_ground[s]) < MIN_GROUND_CURRENT_A:
                continue
            w.writerow([s, f"{v_sub[s] / i_ground[s]:.6f}"])
    print(f"wrote {out}")


if __name__ == "__main__":
    main()
