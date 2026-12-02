# 04. Conductor networks

:::{warning}
**Alpha release: check before you use it.** GeoPulse is {term}`alpha software <alpha release>`: the equations, parameter values and results in these pages are not independently verified, some parameters are placeholders, and the models and API **will change in future versions**.
:::

> **Status:** partly implemented (power grid, pipeline, railway, helpers); planned (cable, graph utilities, standalone Thevenin) · **Code:** `geopulse.network`, `geopulse.geo`, `geopulse.io.matpower`, `geopulse.io.psse_gic` · **Next stage:** [05 The NAM solver](05_solver.md)

## The question

An electric field in the ground does nothing until a conductor lies in it. A transmission line, a pipeline, a cable or a rail is a long conductor earthed at its ends, and the field acts along its whole length as a voltage source. In the EPRI21 test system of Horton (2012), a field of 1 V/km northward puts between -178 V and +172 V on the 37 branches of its DC network, depending on how far north each one runs. Those voltages sit across resistances of an ohm or so, and the substation grounds that close the loop: the result is hundreds of amperes into the ground at a single substation (354 A at Sub 6 for an eastward field).

A {term}`conductor network` is the model that does this bookkeeping. Whatever the infrastructure, it reduces to nodes (grounding points), branches (conductors between them), a conductance matrix, an earthing impedance at each node, and one source voltage per branch. This chapter builds those pieces; [chapter 05](05_solver.md) solves them.

## The model

### Nodes, branches and the abstract contract

{py:class}`~geopulse.network.base.Node` carries an id, a latitude and longitude, and an earthing impedance to remote earth (0 for perfectly grounded, `inf` for floating). {py:class}`~geopulse.network.base.Branch` carries an id, two node ids, a DC resistance in ohms and a length in metres. A {py:class}`~geopulse.network.base.ConductorNetwork` must supply its nodes and branches, assemble $Y_n$ and $Z_e$, compute the Thevenin voltages, and load itself from a file. The solver sees only these, so a power grid and a pipeline are interchangeable to it.

### The Thevenin voltage

The {term}`Thevenin voltage` of a branch is the line integral of the field along it, $V_{th}=\int_a^b \mathbf{E}\cdot d\mathbf{l}$. For a field that is uniform over the branch it reduces to

$$
V_{th} = E_x\,L_E + E_y\,L_N ,
$$

where $L_E$ and $L_N$ are the east and north lengths of the branch. They are computed on the WGS84 ellipsoid at the branch's midpoint latitude $\phi$:

$$
L_N = M(\phi)\,\Delta\phi, \qquad L_E = N(\phi)\cos\phi\,\Delta\lambda, \qquad
M=\frac{a(1-e^2)}{(1-e^2\sin^2\phi)^{3/2}}, \quad N=\frac{a}{\sqrt{1-e^2\sin^2\phi}},
$$

with $\Delta\phi,\Delta\lambda$ in radians. This matches the appendix of Horton (2012) exactly; it is what brings the benchmark of [chapter 05](05_solver.md) to sub-percent agreement (the spherical alternative in `geopulse.geo` is accurate to about 0.3 percent). A positive $V_{th}$ drives current from the branch's `from_node` toward its `to_node`. Scalars give a uniform field; arrays of per-branch length give a spatially varying one. Branches with an end that has no coordinates (transformer windings inside a substation) get $V_{th}=0$.

### The matrices

With branch conductance $g_{ij}=1/R_{ij}$, the network admittance matrix has $Y_n[i,i]=\sum_j g_{ij}$ and $Y_n[i,j]=-g_{ij}$. The earthing impedance is the diagonal matrix $Z_e$ with $Z_e[i,i]=1/g_{gnd,i}$. A node with no earth connection gets **0** on the matrix diagonal, not infinity (while its `Node` reports `inf`), so the solver can treat it as carrying no ground current without a numerical workaround.

### Power grids from a MATPOWER-GMD file

{py:class}`~geopulse.network.powergrid.PowerGridNetwork` reads a MATPOWER file with the GMD extension through {py:func}`~geopulse.io.matpower.read_matpower_gmd`. It reads only the pieces a GIC calculation needs: the DC nodes (`gmd_bus`) with their grounding conductance, the DC branches (`gmd_branch`) with resistance and length, and the latitude and longitude of each AC bus. It is a narrow parser for files like `epri21.m`, not a general MATPOWER reader. The EPRI21 case has 27 DC nodes, 37 in-service branches and 8 grounded nodes (the substations `dc_sub1` to `dc_sub8`).

The DC node ids are the 1-based row positions in `gmd_bus`, not AC bus numbers, and `dc_sub` nodes inherit their coordinates from the AC buses they are joined to by zero-length transformer branches. Two nodes cannot do that: Substation 1 (its generator transformer is omitted) and Switching Station 7 (no transformer). They fall back to the coordinates in Horton (2012) Table I, which matter only for drawing a map because no current flows through either.

### Power grids from PSS/E and GIC files

Larger synthetic grids (UIUC150, ACTIVSg200, ACTIVSg500, ACTIVSg2000 from Texas A&M) are published as a PSS/E v33 `.raw` case plus a version-3 `.gic` file, with no DC network in them. {py:func}`~geopulse.io.psse_gic.read` builds one with the rules PowerWorld Simulator uses, as ported from PowerModelsGMD.jl, and returns the same case object as the MATPOWER reader, so `PowerGridNetwork.from_psse(raw, gic)` works like `from_file`.

Every DC element is a three-phase equivalent: resistances are per-phase values divided by 3 and currents are three times the per-phase current. Each substation gets a grounded node and each AC bus an ungrounded one. A line's DC resistance is $R_{pu} Z_{base}/3$; lines shorter than 1 km get no induced voltage. A grounded-wye winding joins its bus to the substation neutral; an autotransformer is a series winding (high bus to low bus) plus a common winding (low bus to neutral); delta windings carry no DC. When the `.gic` file gives no winding resistance, it comes from the AC resistance, split equally between the windings in per unit. A blank vector group is assumed from the voltages and whether the low side is a generator or load bus (a 500/13.8 kV generator transformer is YNd, a 500/230 kV unit is an auto), and a generator at 30 kV or more with no step-up transformer gets an implicit one.

A substation with no grounding resistance in the file gets an assumed one (`rg_rule`): by default the regression PowerModelsGMD fits to PowerWorld's estimate from the substation's bus count and highest voltage. Every assumption is recorded in `case.meta["assumptions"]`, flagged on the node (`rg_status`), and announced once with an `AssumptionWarning`. {py:func}`~geopulse.io.psse_gic.effective_gic` turns a solution into PowerWorld's per-phase effective transformer GIC.

On UIUC150 (`benchmarks/uiuc150/`), with PowerWorld's own grounding values, all 150 bus voltages, 157 line flows and 60 effective transformer currents agree with PowerWorld 23 to within 0.25 %. With the default regression the worst errors are about 4 % (voltages) and 1.6 % (currents); with a flat 0.1 Ω they exceed 100 %, so the grounding assumption dominates the answer.

### Pipelines and the DSTL

A buried pipeline is a transmission line whose series impedance $z$ (ohm/m) is the steel and whose shunt admittance $y$ (S/m) is leakage through the coating. In {term}`DSTL` theory (Boteler 1997) the field acts as a distributed source along it. With

$$
\gamma=\sqrt{zy},\qquad Z_0=\sqrt{z/y},
$$

a uniform longitudinal field $E$ and insulated ends give the pipe-to-soil voltage in closed form,

$$
V(x)=\frac{E}{\gamma}\,\frac{\sinh\!\big(\gamma(x-L/2)\big)}{\cosh(\gamma L/2)},\qquad
|V|_\mathrm{max}=\frac{E}{\gamma}\tanh\frac{\gamma L}{2}\ \text{at the ends}.
$$

{py:func}`~geopulse.network.pipeline.pipe_to_soil_voltage_analytic` evaluates it. {py:class}`~geopulse.network.pipeline.PipelineNetwork` instead cuts the pipe into $n$ equivalent-pi segments of length $\Delta\ell$, each a branch of resistance $Z_0\sinh(\gamma\Delta\ell)$ with a shunt $Y_{sh}=\tanh(\gamma\Delta\ell/2)/Z_0$ at each end; interior nodes carry two shunts and the end nodes one, so the ends are earthed only through the coating. The solver then treats it as any other network.

For $z=3\times10^{-4}$ ohm/m, $y=10^{-6}$ S/m and $L=100$ km: $\gamma=1.73\times10^{-5}$ per metre (so $1/\gamma=57.7$ km), $Z_0=17.3$ ohm, and a 1 V/km field gives $|V|_\mathrm{max}=40.38$ V at the two ends, with opposite signs: for an eastward field on an eastward pipe, $V(0)=-40.4$ V at the west end and $V(L)=+40.4$ V at the east end. With 40 segments each has $Z_{ser}=0.7502$ ohm and $Y_{sh}=1.250\times10^{-3}$ S.

![Pipe-to-soil voltage along a 100 km pipeline: closed form and the 40-segment network](../figures/ex_pipeline_dstl.png)

*Look at the ends, where the voltage is largest, and at the middle, where it crosses zero. The markers (the network solved by NAM) lie on the closed-form curve.*

In the shipped example the network gives 40.55 V against 40.38 V, +0.42 percent. Almost all of that is the example's own geometry, not the discretisation: it converts degrees to metres with a rounded 111 km per degree, so its "100 km" pipe is 100.46 km along the WGS84 ellipsoid and the same 1 V/km acts over 0.46 percent more length. With the field matched to the true path length the 40-segment error is 0.03 percent, and 0.50 percent with only 10 segments, so the error does fall as the discretisation is refined. The repository test builds the pipe with an exact WGS84 length.

### Editing a network: blockers, ties and open lines

The helpers in {py:mod}`geopulse.network.helpers` return **copies** of the assembled matrices, so one loaded network can drive many scenarios:

| Helper | What it changes | Notes |
|---|---|---|
| {py:func}`~geopulse.network.helpers.apply_resistive_blocker` | sets $Z_e[i,i]$ at chosen nodes | $10^{12}$ ohm models an open neutral (a DC-blocking capacitor); a few ohms a neutral resistor |
| {py:func}`~geopulse.network.helpers.add_tie` | adds a conductance between two nodes | a tie has no source voltage |
| {py:func}`~geopulse.network.helpers.open_line` | removes a line's conductance from $Y_n$ | the solver then drops that line's source too (below) |
| {py:func}`~geopulse.network.helpers.evaluate_field_at_branch_midpoints` | samples `field_fn(x_km, y_km)` at each branch midpoint | returns the per-branch arrays `compute_thevenin_voltages` accepts |

Blocking one substation does not remove current; it moves it. A blocker at Sub 6 of EPRI21 under the same 1 V/km eastward field takes that substation's GIC from 354.1 A to 0, changes Sub 3 from -109.1 A to +10.5 A (the sign flips), and raises Sub 8 from 134.0 A to 205.4 A. The GIC into the ground still sums to zero over the eight substations.

:::{note}
**How an opened line is treated.** `open_line` edits only $Y_n$; the solver reads that matrix as the record of which lines are in service ({py:func}`~geopulse.solver.nam.in_service_conductances`). A line whose conductance is fully removed injects no source and carries no current; when one of several parallel lines between the same two nodes is opened, the conductance left is shared among them in proportion; conductance added by `add_tie` carries no source. Before this was fixed, an opened line still injected its source: in a 3-segment pipeline test it left 142 A in the opened segment and node voltages of up to 226 V instead of at most 6.6 V. Matrices you have not edited give the same results as before, to the bit.
:::

### Railway track circuits

{py:class}`~geopulse.network.railway.RailwayNetwork` uses the same equivalent-pi discretisation for a section of two-rail signalling track, treated as one conductor: $z$ is the rails' series impedance and $y$ the leakage to the ballast. The difference from a pipeline is the grounding: any number of bonds to earth (relay stations, traction substations) can sit along the track at `ground_positions_m`, each adding `ground_resistance_Ohm` in parallel with the shunt at the nearest node. The node voltages are rail-to-earth potentials; whether a signalling relay misoperates is left to the caller (Boteler 2021; Patterson et al. 2023). A track is built from {py:class}`~geopulse.network.railway.RailwayParameters` or read from a TOML file with `RailwayNetwork.from_file`.

## Parameters

Networks take their data from constructor arguments and files; there are no layered TOML parameters here (see [Parameters](../user/parameters.md)).

| Parameter | Meaning | Unit | Where set |
|---|---|---|---|
| `length_m` | pipeline length | m | `PipelineParameters` |
| `series_impedance_Ohm_per_m` ($z$) | steel series impedance, positive | ohm/m | `PipelineParameters` |
| `shunt_admittance_S_per_m` ($y$) | coating leakage, positive | S/m | `PipelineParameters` |
| `start_lat_deg`, `start_lon_deg`, `end_lat_deg`, `end_lon_deg` | end coordinates | deg | `PipelineParameters` |
| `n_segments` | equivalent-pi segments (default 40) | | `PipelineParameters` |
| `g_gnd_S`, `resistance_Ohm`, `length_km`, `status` | per-node and per-branch data | S, ohm, km | the MATPOWER-GMD file |
| `r_blocker_Ohm` | blocker resistance, finite and positive | ohm | `apply_resistive_blocker` |

## Using it

A pipeline against its closed form:

```python
import numpy as np
from geopulse.network.pipeline import PipelineNetwork, PipelineParameters, pipe_to_soil_voltage_analytic
from geopulse.solver.nam import NAMSolver

L, z, y = 100_000.0, 3e-4, 1e-6                         # m, ohm/m, S/m
dlon = L / (111_000.0 * np.cos(np.radians(45.0)))       # about 100 km east at 45 N
net = PipelineNetwork(PipelineParameters(L, z, y, 45.0, -75.0, 45.0, -75.0 + dlon, n_segments=40))
Y, Ze = net.assemble_network_admittance(), net.assemble_earthing_impedance()
Vth = net.compute_thevenin_voltages(ex_Vm=1e-3, ey_Vm=0.0)          # 1 V/km eastward
res = NAMSolver().solve(net, Y, Ze, Vth)
exact = pipe_to_soil_voltage_analytic(1e-3, L, z, y, net.node_positions_m)
print(f"{exact[-1]:.2f} V closed form, {res.node_voltages_V[-1]:.2f} V network")
# 40.38 V closed form, 40.55 V network
```

A blocker on the EPRI21 grid (run from the repository root, where `benchmarks/` lives):

```python
import numpy as np
from geopulse.network.helpers import apply_resistive_blocker
from geopulse.network.powergrid import PowerGridNetwork
from geopulse.solver.nam import NAMSolver

net = PowerGridNetwork.from_file("benchmarks/horton2012/epri21.m")
Y, Ze = net.assemble_network_admittance(), net.assemble_earthing_impedance()
Vth = net.compute_thevenin_voltages(ex_Vm=1e-3, ey_Vm=0.0)          # 1 V/km eastward

def substation_gic(Z):
    r = NAMSolver().solve(net, Y, Z, Vth)
    z = np.diag(Z)
    gic = np.where(z > 0, r.node_voltages_V / np.where(z > 0, z, 1.0), 0.0)
    return dict(zip(r.node_ids, gic))

base = substation_gic(Ze)
k = [n.node_id for n in net.get_nodes()].index("dc_sub6")
blocked = substation_gic(apply_resistive_blocker(Ze, [k], 1e12))
for s in ("dc_sub3", "dc_sub6", "dc_sub8"):
    print(s, round(base[s], 2), round(blocked[s], 2))
# dc_sub3 -109.14 10.55
# dc_sub6 354.1 0.0
# dc_sub8 134.03 205.43
```

Bad inputs raise {py:class}`~geopulse.exceptions.DataError` (non-positive pipeline parameters, an out-of-range node index, a non-positive blocker) or {py:class}`~geopulse.exceptions.ShapeMismatchError` (a non-square matrix). The voltage-sensitive load model on the AC side, {py:class}`~geopulse.network.loads.TripCapableLoad`, belongs to [chapter 07](07_acpf.md).

## Where it lives in the code

| Item | Location | Tests |
|---|---|---|
| `Node`, `Branch`, `ConductorNetwork` | `geopulse.network.base` | `tests/unit/test_network/test_base.py` |
| power grid | `geopulse.network.powergrid` | `tests/unit/test_network/test_powergrid.py` |
| MATPOWER-GMD reader | `geopulse.io.matpower` | `tests/unit/test_io/test_matpower.py` |
| PSS/E + GIC reader | `geopulse.io.psse_gic` | `tests/unit/test_io/test_psse_gic.py`, `tests/integration/test_uiuc150_benchmark.py` |
| pipeline (DSTL) | `geopulse.network.pipeline` | `tests/unit/test_network/test_pipeline.py` |
| projections and WGS84 radii | `geopulse.geo` | `tests/test_geo.py` |
| blockers, ties, open lines, field sampling | `geopulse.network.helpers` | `tests/unit/test_network/test_helpers.py` |
| trip-capable loads (chapter 07) | `geopulse.network.loads` | `tests/unit/test_network/test_loads.py` |
| railway track circuit (DSTL) | `geopulse.network.railway` | `tests/unit/test_network/test_railway.py` |
| cable network, graph utilities, standalone Thevenin | `geopulse.future.network.{cable,graph,thevenin}` (stubs, WP2) | none yet |

## Assumptions and limits

- **DC and quasi-DC only.** Every conductor is a resistance and every earth connection a real conductance. There is no reactance, no multi-phase detail, and no frequency dependence in the network.
- **The field is uniform over each branch.** The Thevenin voltage uses one field value per branch (or one for the whole network). A strongly varying field along a long branch is not integrated.
- **Pipelines are straight.** `PipelineNetwork` interpolates latitude and longitude linearly between the two end points and takes uniform $z$ and $y$. Bends, junctions, insulating flanges and changing coating are not modelled, and `from_file` is a stub (WP4).
- **The pipeline discretisation needs care.** Keep $\gamma\,\Delta\ell$ well below one; about 30 segments for a 100 km pipe gives sub-percent agreement with the closed form once the geometry is consistent.
- **The MATPOWER reader is narrow.** It understands the GMD sections of files like `epri21.m`; other MATPOWER files are out of scope.
- **Two substations are placed from a paper, not a file.** The Horton Table I coordinates for Sub 1 and Switching Station 7 are a hard-coded fallback, used for maps only.
- **Three network types are not available.** Submarine cable, graph utilities and a standalone Thevenin function are stubs ({py:class}`~geopulse.exceptions.NotImplementedYetError`, WP2). The railway model treats the two rails as one conductor and leaves out AC traction feeders, rectifier return currents and relay saturation; it reports the rail-to-earth potential and leaves the relay decision to the caller.
- **A documentation inconsistency.** The `powergrid` module docstring says line integrals use a local projection about the network mean; the code actually uses per-branch midpoint radii of curvature, as described above.

Next: [05 The NAM solver](05_solver.md).
