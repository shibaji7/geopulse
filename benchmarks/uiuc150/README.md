# UIUC 150-bus GIC benchmark (PowerWorld 23)

`uiuc150bus.raw` (PSS/E v33) and `uiuc150bus.gic` (GIC file version 3) are the
UIUC 150-bus synthetic grid on a Tennessee footprint: 150 buses (500, 230 and
13.8 kV), 98 substations, 157 lines and 60 transformers. The grid is from the
Texas A&M synthetic grid repository (Birchfield et al. 2017).

## Source

All files come from
[lanl-ansi/PowerModelsGMD.jl](https://github.com/lanl-ansi/PowerModelsGMD.jl)
(BSD-3-Clause) at commit `e63305a`, unchanged except for their names:

| Here | PowerModelsGMD.jl |
|---|---|
| `uiuc150bus.raw` | `test/data/pti/uiuc150bus.raw` |
| `uiuc150bus.gic` | `test/data/gic/uiuc150bus.gic` |
| `expected_bus.csv` | `test/data/pw_csv/verification/uiuc150bus_GIC_Bus.csv` |
| `expected_substation.csv` | `.../uiuc150bus_GIC_Substation.csv` |
| `expected_branch.csv` | `.../uiuc150bus_GIC_Branch.csv` |
| `expected_transformer.csv` | `.../uiuc150bus_GIC_Transformer.csv` |
| `powerworld_metadata.toml` | `.../uiuc150bus_Metadata.toml` |

The expected files are PowerWorld Simulator 23's GIC solution for a uniform
1 V/km field at 90° (eastward), without the power flow. Currents are **per
phase** (GeoPulse's three-phase-equivalent currents divided by 3); voltages in
volts.

## Substation grounding

Every substation in the `.gic` file has `RG = 0`, so PowerWorld estimated a
grounding resistance from the substation's number of buses and highest kV. It
does not export the estimate, and the formula is not published.
`derive_powerworld_rg.py` recovers it for the 26 substations that carry GIC,
from PowerWorld's own voltages: `RG = V_neutral / I_ground`. The result is
`powerworld_rg.csv`. The remaining 72 substations have no grounded winding
and carry no GIC; they use the reader's default rule.

Because those values come from PowerWorld's substation voltages, the
substation-voltage comparison is not an independent check. The bus voltages,
line flows and effective transformer currents are.

## Result

`tests/integration/test_uiuc150_benchmark.py` passes at 1 % relative tolerance
with a 0.01 V / 0.01 A floor for values near zero. Worst cases:

| Grounding | Bus voltage | Line flow | Transformer GIC |
|---|---|---|---|
| PowerWorld's (`powerworld_rg.csv`) | 0.006 V (0.21 %) | 0.003 A (0.02 %) | 0.004 A (0.06 %) |
| `rg_rule="regression"` (default) | 0.16 V (4.3 %) | 0.17 A (1.6 %) | 0.07 A (1.3 %) |
| `rg_rule="pmgmd"` (0.1 Ω) | 8.5 V (100 %) | 4.3 A (35 %) | 5.0 A (144 %) |

The regression rule is within 2.5 % of PowerWorld's values on every
substation; a flat 0.1 Ω is not a usable stand-in for this grid.

## Reproduce

```python
from geopulse.io.psse_gic import read, effective_gic
from geopulse.network.powergrid import PowerGridNetwork
from geopulse.solver.nam import NAMSolver

case = read("benchmarks/uiuc150/uiuc150bus.raw", "benchmarks/uiuc150/uiuc150bus.gic")
net = PowerGridNetwork(case)
v_th = net.compute_thevenin_voltages(ex_Vm=1e-3, ey_Vm=0.0)   # 1 V/km east
res = NAMSolver().solve(net, net.assemble_network_admittance(),
                        net.assemble_earthing_impedance(), v_th)
ieff = effective_gic(case, res)   # A per phase, keyed "I_J_K_CKT"
```

## Citation

Birchfield, A. B., Xu, T., Gegner, K. M., Shetye, K. S., & Overbye, T. J.
(2017). Grid structural characteristics as validation criteria for synthetic
networks. *IEEE Transactions on Power Systems*, 32(4), 3258-3265.
