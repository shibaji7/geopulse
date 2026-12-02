# 05. The NAM solver

:::{warning}
**Alpha release: check before you use it.** GeoPulse is {term}`alpha software <alpha release>`: the equations, parameter values and results in these pages are not independently verified, some parameters are placeholders, and the models and API **will change in future versions**.
:::

> **Status:** implemented (NAM / LPm; MNA with ideal voltage sources); planned (MNA reactive elements, SPICE bridge, sparse solver) · **Code:** `geopulse.solver` · **Next stage:** [06 Devices](06_devices.md)

## The question

A network of earthed conductors in an electric field is a circuit: each branch is a resistor in series with a voltage source (the Thevenin voltage of [chapter 04](04_networks.md)), and each substation has a path to ground. What is the current into the ground at each substation? That current, flowing through a transformer neutral, is the {term}`GIC`.

The problem is small and linear. For the EPRI21 test system it is a system of 27 equations. A uniform 1 V/km eastward field puts 354 A into the ground at Substation 6 and drives 189 A the other way at Substation 2; with a northward field the pattern is different. The solver has to get these right to a fraction of a percent for the model to be worth using, and it has to say plainly when a network cannot be solved because part of it has no path to ground.

## The model

### The nodal equation

Let $V_i$ be the ground-potential rise at node $i$, $g_{gnd,i}$ its conductance to remote earth, and for each branch from node $i$ to node $j$ let $g_{ij}=1/R_{ij}$ and let $V_{th,ij}$ be its Thevenin voltage. The branch current, positive from $i$ to $j$, is

$$
I_{ij}=g_{ij}\,\big(V_i-V_j+V_{th,ij}\big),
$$

and the current into the ground at node $i$ is $I_{gnd,i}=g_{gnd,i}\,V_i$. Kirchhoff's current law at every node gives one linear system, the {term}`NAM` (nodal admittance matrix) equation:

$$
\big([Y^n]+[Y^e]\big)\,V = J^e .
$$

$[Y^n]$ is the network admittance matrix of [chapter 04](04_networks.md), $[Y^e]$ is the diagonal matrix of $g_{gnd,i}$, and the driving vector collects the branch sources: for each branch add $+g_{ij}V_{th,ij}$ at node $j$ and $-g_{ij}V_{th,ij}$ at node $i$. In the code, `J[i] -= g*V_th; J[j] += g*V_th`. The matrix is symmetric and, when every connected piece of the network has an earth path, positive definite (Pirjola et al. 2022).

### NAM and LPm are one calculation

Pirjola, Boteler, Tuck and Marsal (2022) re-derived the older Lehtinen-Pirjola method (1985) as the {term}`LPm` ("modified") method, which avoids giving an ungrounded node a huge fake earthing impedance. The result is the same equation as the NAM the power industry has used for decades. {py:class}`~geopulse.solver.nam.NAMSolver` therefore takes a `method_label` of `"NAM"` or `"LPm"` that is only written into `SolverResult.metadata["solver_method"]`; both settings execute identical numerics. Pick the name your publication cites.

### Ungrounded nodes

A node with a zero on the diagonal of $Z_e$ is taken to have no earth connection: it contributes nothing to $[Y^e]$, it simply passes current between its branches. The AC-bus nodes of EPRI21 are like this (19 of its 27 nodes); only the eight substation nodes are earthed. A node with no branch and no earth at all would give a zero row, so the solver solves on the subset of nodes whose diagonal is non-zero and leaves the others at zero volts.

### A hand-calculable case

Two nodes joined by a 1 ohm branch with $V_{th}=100$ V, each earthed through 10 ohm ($g_{gnd}=0.1$ S):

$$
[Y^n]+[Y^e]=\begin{pmatrix}1.1&-1\\-1&1.1\end{pmatrix},\qquad J^e=\begin{pmatrix}-100\\+100\end{pmatrix},\qquad
V=\pm\frac{100}{2.1}=\pm47.619\ \text{V}.
$$

The branch current is $1\times(-47.619-47.619+100)=4.762$ A, and the ground currents are $\mp4.762$ A. This is the series loop the problem describes: a 100 V source in a 1 + 10 + 10 = 21 ohm circuit carries $100/21=4.762$ A, down into the earth at one end and back up at the other. It is the first test in `tests/unit/test_solver/test_nam.py`.

### Validation against Horton (2012)

The standard check is Table VII of Horton, Boteler, Overbye, Pirjola and Dugan (2012): the GIC into the ground at each substation of the EPRI21 test system for a uniform 1 V/km field, northward and eastward. `benchmarks/horton2012/` holds the network (`epri21.m`) and the paper's numbers (`expected_gic.csv`); case study 23 and `tests/integration/test_nam_benchmark.py` run the comparison, with a pass tolerance of 1 percent.

| Substation | Paper N (A) | GeoPulse N (A) | Error (%) | Paper E (A) | GeoPulse E (A) | Error (%) |
|---|---|---|---|---|---|---|
| 1 | 0.00 | 0.00 | | 0.00 | 0.00 | |
| 2 | 115.63 | 115.41 | 0.19 | -189.29 | -189.00 | 0.15 |
| 3 | 139.85 | 140.44 | 0.42 | -109.49 | -109.14 | 0.32 |
| 4 | 19.98 | 19.83 | 0.77 | -124.58 | -124.49 | 0.07 |
| 5 | -279.08 | -279.24 | 0.06 | -65.46 | -65.51 | 0.07 |
| 6 | -57.29 | -57.24 | 0.08 | 354.52 | 354.10 | 0.12 |
| 7 | 0.00 | 0.00 | | 0.00 | 0.00 | |
| 8 | 60.90 | 60.81 | 0.15 | 134.30 | 134.03 | 0.20 |

![The Horton (2012) benchmark: GeoPulse against the published GIC at each substation](../figures/ex_horton_benchmark.png)

*Top: northward field; bottom: eastward. For each of the six substations with non-zero GIC, the left bar is the published value and the right bar GeoPulse's (Substations 1 and 7 are zero in both and are left out). Look for any pair that differs visibly: the largest relative difference is at Substation 4 northward, the shortest bar.*

The worst relative error is 0.77 percent, at Substation 4 for the northward field (19.83 A against 19.98 A, a 0.15 A difference). Every other entry is below 0.45 percent. Substations 1 and 7 come out as zero, as in the paper, although both are earthed nodes: Substation 1 has a blocking capacitor that breaks its DC path, and Switching Station 7 has no grounded transformer, so no current can flow through either.

### From a snapshot to a time series

The network is linear, so a GIC time series needs two solves, not one per time step. Solve once for a 1 V/km eastward field and once for 1 V/km northward, giving $G_E$ and $G_N$ (amperes per V/km at each substation). Then, for the field of [chapter 03](03_efield.md),

$$
I_{gnd}(t)=\frac{E_x(t)}{1\ \mathrm{V/km}}\,G_E+\frac{E_y(t)}{1\ \mathrm{V/km}}\,G_N .
$$

For an arbitrary field of (0.7, -0.4) V/km on EPRI21 this combination agrees with a direct solve to $6\times10^{-14}$ A (the largest GIC is 271 A). It holds because the system is linear in the source voltages; it fails as soon as the network itself changes between steps.

## Parameters

The solver has no tolerances or iteration limits (it is a direct solve) and no layered TOML parameters; see [Parameters](../user/parameters.md).

| Argument | Meaning | Unit |
|---|---|---|
| `method_label` | `"NAM"` (default) or `"LPm"`; label only | |
| `network_admittance` | $[Y^n]$, shape `(n_nodes, n_nodes)` | S |
| `earthing_impedance` | diagonal $Z_e$; a 0 entry means ungrounded | ohm |
| `thevenin_voltages` | $V_{th}$ per branch, shape `(n_branches,)` | V |

{py:meth}`~geopulse.solver.nam.NAMSolver.solve` returns a {py:class}`~geopulse.solver.base.SolverResult` with `node_voltages_V`, `branch_currents_A`, the matching `node_ids` and `branch_ids`, and `metadata`. The GIC into the ground at a grounded node is `node_voltages_V / Z_e`.

## Using it

The two-node case through the functional core:

```python
import numpy as np
from geopulse.solver.nam import solve_nam

Y = np.array([[1.0, -1.0], [-1.0, 1.0]])
Ze = np.diag([10.0, 10.0])
V, I = solve_nam(Y, Ze, np.array([100.0]), np.array([[0, 1]]), np.array([1.0]))
print(np.round(V, 3), np.round(I, 3), np.round(V / 10.0, 3))
# [-47.619  47.619] [4.762] [-4.762  4.762]
```

A real network, and the superposition shortcut (run from the repository root):

```python
import numpy as np
from geopulse.network.powergrid import PowerGridNetwork
from geopulse.solver.nam import NAMSolver

net = PowerGridNetwork.from_file("benchmarks/horton2012/epri21.m")
Y, Ze = net.assemble_network_admittance(), net.assemble_earthing_impedance()
z = np.diag(Ze)

def gic(ex, ey):
    r = NAMSolver().solve(net, Y, Ze, net.compute_thevenin_voltages(ex_Vm=ex, ey_Vm=ey))
    return np.where(z > 0, r.node_voltages_V / np.where(z > 0, z, 1.0), 0.0)

g_east, g_north = gic(1e-3, 0.0), gic(0.0, 1e-3)
print(round(g_east[5], 2), round(g_north[5], 2))                 # 354.1 -57.24  (Sub 6)
direct = gic(0.7e-3, -0.4e-3)
combo = 0.7 * g_east - 0.4 * g_north
print(f"{np.abs(direct - combo).max():.0e}")                      # 6e-14: rounding only
```

A network with a piece that has no earth path cannot be solved, and says so with a hint:

```python
import numpy as np
from geopulse.exceptions import TopologyError
from geopulse.solver.nam import solve_nam

Y = np.array([[1.0, -1.0], [-1.0, 1.0]])
try:
    solve_nam(Y, np.diag([0.0, 0.0]), np.array([100.0]), np.array([[0, 1]]), np.array([1.0]))
except TopologyError as exc:
    print(type(exc).__name__, "exit code", exc.exit_code)       # TopologyError exit code 3
```

Wrong array shapes raise {py:class}`~geopulse.exceptions.ShapeMismatchError`; an invalid `method_label` raises {py:class}`~geopulse.exceptions.DataError`. Each solve is logged at INFO under `geopulse.solver.nam` (node and branch counts); see [Logging](../user/logging.md) and [Errors](../user/errors.md).

## Where it lives in the code

| Item | Location | Tests |
|---|---|---|
| `solve_nam`, `NAMSolver` | `geopulse.solver.nam` | `tests/unit/test_solver/test_nam.py` |
| `Solver`, `SolverResult` | `geopulse.solver.base` | `tests/unit/test_solver/test_nam.py` |
| Horton (2012) Table VII benchmark | `benchmarks/horton2012/`, `examples/case_studies/case_23_horton_benchmark.py` | `tests/integration/test_nam_benchmark.py` |
| UIUC150 against PowerWorld 23 | `benchmarks/uiuc150/` | `tests/integration/test_uiuc150_benchmark.py` |
| MNA solver with ideal voltage sources: `solve_mna`, `MNASolver`, `VoltageSource` | `geopulse.solver.mna` | `tests/unit/test_solver/test_mna.py` |
| SPICE bridge (nonlinear transient) | `geopulse.future.solver.pyspice_bridge` (stub, WP3) | none yet |
| sparse solve | `geopulse.future.solver.sparse` (stub, WP2) | none yet |

## Assumptions and limits

- **It is DC and single-phase.** The equation is real and resistive. The {term}`MNA` solver adds ideal voltage sources (zero-impedance connections and forced potentials; with none it reduces to NAM exactly) but is still DC; reactive elements, multi-phase detail and transients are planned for it and for the SPICE bridge (WP3).
- **The solve is dense.** The matrix is symmetric positive definite and so admits a Cholesky or sparse solve, but the code uses a dense `numpy.linalg.solve`, which scales as the cube of the node count. That is instant for EPRI21 and will not suit a continental network; the sparse solver is a stub (WP2).
- **One snapshot at a time.** `NAMSolver.solve` takes one `V_th` vector. The superposition above makes a time series cheap, but only for a fixed network.
- **A floating piece is an error.** A connected sub-network with no earth path gives a singular matrix and raises {py:class}`~geopulse.exceptions.TopologyError` (exit code 3). The solver does not check conditioning, so a very weakly earthed network is solved without comment.
- **Zero means ungrounded, which differs from `Node`.** In $Z_e$ and in the solver a diagonal entry of 0 is a floating node, but the {py:class}`~geopulse.network.base.Node` docstring says an earthing impedance of 0.0 is "perfectly grounded" and `inf` is ungrounded. A perfect ground cannot be expressed as 0 in $Z_e$; give it a small positive impedance.
- **The matrix decides which lines are in service.** The solver builds its driving vector from the network's branches and the `V_th` you pass, but takes each branch's conductance from the $Y_n$ you hand it ({py:func}`~geopulse.solver.nam.in_service_conductances`), so a line removed with `open_line` injects no source ([chapter 04](04_networks.md)). A matrix edited in some other way that removes only part of a line's conductance scales that line's source by the share left.
- **The benchmark is one test system.** Agreement with Horton (2012) is to 0.77 percent worst case on EPRI21, in two field directions. That is good evidence for the resistive solve and the WGS84 geometry, and no evidence about transformers, multi-phase models or other networks. The test module's docstring attributes the residual to the rounding of Table VII; the observed worst error (0.15 A on 19.98 A) is larger than rounding alone would give.
- **Sign convention.** Positive $V_{th}$ drives current from `from_node` to `to_node`, and positive $I_{gnd}$ flows from the node into the earth.

Next: [06 Devices](06_devices.md).
