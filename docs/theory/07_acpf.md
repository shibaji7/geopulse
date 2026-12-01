# 07. AC power-flow coupling

:::{warning}
**Alpha release: check before you use it.** GeoPulse is {term}`alpha software <alpha release>`: the equations, parameter values and results in these pages are not independently verified, some parameters are placeholders, and the models and API **will change in future versions**.
:::

> **Status:** implemented (continuation power flow is a stub) · **Code:** `geopulse.acpf` (`base`, `pandapower_backend`, `coupling`), `geopulse.network.loads` · **Figures:** the coupling loop

## The question

Amperes in a neutral do not trip anything. What trips equipment is the AC grid's response: the {term}`reactive power` a saturated transformer absorbs depresses voltage, the harmonics it injects distort it, and voltage-sensitive load disconnects on its own protection. That chain was the mechanism of the Hydro-Quebec collapse in 1989 (harmonic-driven SVC trips, not transformer failure). This chapter closes the gap between the [DC solve](05_solver.md) and that impact.

A two-bus example shows the scale. A 138 kV line feeds a 10 MW, 2 Mvar load at 0.9991 pu. Put a shell-form transformer at the load bus with 30 A in its neutral and the model adds 8 Mvar of absorption: the bus drops to 0.9974 pu. At 900 A it adds 240 Mvar and the bus is at 0.9457 pu; at 3000 A, 800 Mvar and 0.7829 pu. At 30 000 A the {term}`ACPF` has no solution at all, and GeoPulse returns that as a result, not an exception. (Those currents are far outside the range where the linear absorption model is credible; they show the machinery, not a prediction.)

![The coupling loop: GIC to reactive absorption and harmonics, AC solve, load check, and the iterated feedback.](../figures/acpf_coupling_loop.png)

*Follow the arrows from the DC solve to the load check; the feedback path from the load check back to the AC solve is the iterated mode.*

## The model

The coupling is five subsystems, each its own module:

| # | Subsystem | Module | What it adds |
|---|---|---|---|
| 1 | backend abstraction | `geopulse.acpf.base`, `geopulse.acpf.pandapower_backend` | one contract for any AC engine, and the pandapower implementation |
| 2 | GIC to reactive absorption | `geopulse.devices.transformer.gic_to_reactive` | $\Delta Q$ per transformer ([chapter 06](06_devices.md)) |
| 3 | saturation to harmonics | `geopulse.devices.transformer.saturation_harmonics` | per-order injection (chapter 06) |
| 4 | trip-capable load | `geopulse.network.loads` | ZIP load with a trip and reconnect state machine |
| 5 | the coupling loop | `geopulse.acpf.coupling.solve_coupled` | ties 1 to 4 together |

### The backend contract

{py:class}`~geopulse.acpf.base.ACPFBackend` has four methods: `build` (translate a case into the engine's form), `inject_reactive` (apply a per-bus $\Delta Q$ map as extra load; idempotent, so a second call replaces the first), `solve` (one snapshot) and `continuation` (trace the PV curve to the nose point). The key rule is the non-convergence policy: **`solve` returns an {py:class}`~geopulse.acpf.base.ACPFResult` with `converged=False` instead of raising**, because a system pushed past its voltage-stability limit is the physical outcome a study looks for. {py:class}`~geopulse.acpf.pandapower_backend.PandapowerBackend` implements it with pandapower's Newton-Raphson; `continuation` raises `NotImplementedYetError` (work package `acpf-continuation-pf`).

pandapower is an optional extra, `pip install 'geopulse[acpf]'`. Importing GeoPulse never imports it; constructing the backend does, and raises {py:class}`~geopulse.exceptions.OptionalDependencyError` (an `ImportError` that names the extra) if it is missing. `build` accepts a path to a MATPOWER `.m` file or a pandapower net (which is deep-copied, so your net is never mutated); buses are addressed by their `name`.

### The load model

{py:class}`~geopulse.network.loads.TripCapableLoad` splits its draw into constant-impedance, constant-current and constant-power parts (the ZIP model, Kundur 1994 Sec. 7.2), with weights $f_Z + f_I + f_P = 1$:

$$
P(V) = P_0\,\big[f_Z V^2 + f_I V + f_P\big], \qquad Q(V) = Q_0\,\big[f_Z V^2 + f_I V + f_P\big]
$$

The property that matters is the current. For the 10 MW, 2 Mvar load, a constant-power load draws 10.20, 11.33 and 12.75 pu of current at 1.0, 0.9 and 0.8 pu voltage: **more current as voltage falls**, which is destabilising. A constant-impedance load draws 10.20, 9.18 and 8.16. The default is $f_P = 1$, the worst case.

The trip logic is a state machine over `CONNECTED`, `TRIPPED` and `RECONNECTING`. A trip needs the voltage (or the THD) to stay beyond its threshold for a **cumulative** time of at least the delay, and a recovery resets the timer; reconnection is explicit, with its own threshold and delay, because uncontrolled mass reconnection is itself a hazard. With a trip at 0.85 pu after 0.1 s and a reconnect at 0.95 pu after 5 s, evaluating at 0.80 pu for 0.2 s gives `TRIPPED`; then 0.97 pu for 3 s keeps it `TRIPPED`, a further 3 s gives `RECONNECTING`, and the next call gives `CONNECTED`. Every threshold defaults to `None` (the load is immortal until you supply the physics): the module is a mechanism, and application-specific thresholds do not belong here.

### The coupled solve

{py:func}`~geopulse.acpf.coupling.solve_coupled` takes a list of {py:class}`~geopulse.acpf.coupling.TransformerContribution` (bus, neutral current, core type), a list of loads and a built backend. For each transformer it computes $I_\mathrm{eff} = I_\mathrm{neutral}/n_\mathrm{phases}$, then $\Delta Q$ and the harmonic row; contributions at the same bus add. The bus {term}`THD` is the root-sum-square of the summed injection percentages:

$$
\mathrm{THD}_b \;=\; \sqrt{\sum_{n=2}^{N} H_{n,b}^{2}} \quad [\%]
$$

At 30 A in a shell-form neutral: $\sqrt{4.0^2 + 1.4^2 + 2.2^2 + 0.8^2} = 4.84\ \%$. Then:

- **`mode="single_pass"`** injects $\Delta Q$, solves once, and evaluates each load against its bus voltage and THD.
- **`mode="iterated"`** repeats: before each solve it adds a negative injection equal to the nominal `q_mvar` of every tripped load, so the next solve sees it as off. It stops when the largest bus-voltage change between two iterations is below $v_\mathrm{tol}$, when `max_iter` is reached, or when the set of tripped loads repeats (a {term}`limit cycle`).

The result, {py:class}`~geopulse.acpf.coupling.CoupledResult`, holds the `ACPFResult`, per-bus `delta_q_mvar`, `harmonic_pct` and `thd_pct`, every load's state, `unserved_mw` (the pre-trip real power of loads not `CONNECTED`), `iterations` and `limit_cycle`.

**Collapse is a result.** If the solve diverges, `acpf.converged` is `False`, `v_bus_pu` is empty, `acpf.metadata["reason"]` is `"LoadflowNotConverged"`, the per-bus $\Delta Q$ is still reported, and a `WARNING` is logged. Nothing raises.

## Parameters

| Parameter | Meaning | Unit | Where set |
|---|---|---|---|
| `acpf.mode` | `single_pass` or `iterated` | none | TOML, status `setting`; or the `mode` argument |
| `acpf.max_iter` | iteration cap of the iterated mode | none | TOML, status `setting`; or `max_iter` |
| `acpf.v_tol` | bus-voltage convergence tolerance | pu | TOML, status `setting`; or `v_tol` |
| `devices.k_*_Mvar_per_A`, `devices.harmonic_table_path` | K-factors and harmonic table | Mvar/A | TOML, status `assumed`; see [chapter 06](06_devices.md) |
| `policy.assumed` | warn, error or ignore on placeholders | none | TOML, status `setting` |
| `dt_s`, `harmonic_max_order` | time step of the load timers (1.0 s); highest harmonic order (5) | s, 1 | arguments of `solve_coupled` |

An explicit argument beats the parameter; the parameters beat the built-in defaults. See [Parameters](../user/parameters.md).

## Using it

```python
import pandapower as pp
from geopulse.acpf import TransformerContribution, solve_coupled
from geopulse.acpf.pandapower_backend import PandapowerBackend
from geopulse.devices.transformer import CoreType
from geopulse.network.loads import TripCapableLoad

net = pp.create_empty_network()
slack = pp.create_bus(net, vn_kv=138.0, name="slack")
bus = pp.create_bus(net, vn_kv=138.0, name="load_bus")
pp.create_ext_grid(net, slack)
pp.create_line_from_parameters(net, slack, bus, length_km=10.0, r_ohm_per_km=0.1,
                               x_ohm_per_km=0.4, c_nf_per_km=10.0, max_i_ka=1.0)
pp.create_load(net, bus, p_mw=10.0, q_mvar=2.0)

backend = PandapowerBackend()
backend.build(network=None, ac_case=net)

base = solve_coupled([], [], backend)                  # zero GIC reproduces the base case
print(round(base.acpf.v_bus_pu["load_bus"], 4))        # 0.9991

xfmr = [TransformerContribution("T1", "load_bus", neutral_gic_A=900.0,
                                core_type=CoreType.SHELL_FORM)]
load = TripCapableLoad(bus_id="load_bus", p_mw=10.0, q_mvar=2.0,
                       v_trip_pu=0.95, v_trip_delay_s=0.0)
r = solve_coupled(xfmr, [load], backend)
print(r.delta_q_mvar, round(r.acpf.v_bus_pu["load_bus"], 4))   # {'load_bus': 240.0} 0.9457
print(r.load_states["load_bus"].name, r.unserved_mw)           # TRIPPED 10.0
```

Driving it to collapse returns a normal result:

```python
big = [TransformerContribution("T1", "load_bus", 30000.0, CoreType.SHELL_FORM)]
r = solve_coupled(big, [], backend)
print(r.acpf.converged, r.acpf.v_bus_pu, r.delta_q_mvar)       # False {} {'load_bus': 8000.0}
```

The transformer K-factors and harmonic table are placeholders, so these calls emit an `AssumptionWarning`. For a paper run, pass `params=load_parameters(my_file, overrides={"policy.assumed": "error"})` with your calibrated values in `my_file`. Use `-v` or `-vv` (or `configure_logging`) to see the per-iteration lines, see [Logging](../user/logging.md).

## Where it lives in the code

| Item | Location | Tests |
|---|---|---|
| `ACPFBackend`, `ACPFResult`, `LoadDirection`, `PVCurve` | `geopulse.acpf.base` | `tests/unit/test_acpf/test_base.py` |
| `PandapowerBackend` | `geopulse.acpf.pandapower_backend` | `tests/unit/test_acpf/test_pandapower_backend.py` |
| `TransformerContribution`, `CoupledResult`, `solve_coupled` | `geopulse.acpf.coupling` | `tests/unit/test_acpf/test_coupling.py`, `test_coupling_params.py` |
| `LoadState`, `TripCapableLoad` | `geopulse.network.loads` | `tests/unit/test_network/test_loads.py` |
| log lines and warnings | `geopulse.acpf.coupling`, `geopulse.acpf.pandapower_backend` | `tests/unit/test_instrumentation.py` |

## Assumptions and limits

- **Quasi-static snapshots.** The load timers advance by `dt_s` per solve; sub-second trip logic on a 10 s step fires late by up to one step. There are no dynamics.
- **Balanced positive sequence.** GIC is zero-sequence; the bookkeeping collapses it into one effective per-phase current.
- **$\Delta Q$ is computed once** from each transformer's `v_pu_nominal` and not recomputed with the solved bus voltage during iteration, although the `TransformerContribution` docstring says it is refined.
- **Linear absorption, placeholder table.** Beyond roughly 30 to 50 A per phase the linear model should not be trusted, and the table is clamped at 50 A (so the THD in the example stops growing: 900 A in the neutral is 300 A per phase and gives $H_2 = 16\ \%$ and THD 19.4 %).
- **THD is an approximation.** It uses the injection percentage as if it were terminal-voltage distortion. A proper harmonic power flow is future work; every result records this in `metadata["thd_approximation"]`.
- **Iterated mode cancels only $Q$.** The pandapower net still holds a tripped load's $P$, so remaining real-power demand is overstated; results with a tripped load carry `metadata["iterated_p_cancellation"] = "unmodelled..."`.
- **The limit-cycle test is coarse.** It flags any non-empty tripped set that occurs twice. A load that trips and stays tripped (no reconnect configured) therefore also yields `limit_cycle=True` after two iterations, even though nothing oscillates. Read it together with `load_states`.
- **Uncertainty is not propagated through the coupled solve.** `neutral_gic_A` may be an `Uncertain`, but only its nominal value enters, and the per-bus results are plain floats ([chapter 08](08_uq.md)).
- **No loading scenario and no continuation.** The pre-disturbance loading is whatever is in the case you build; `continuation` (the PV curve and nose point) is a stub.
- **The DC network argument of `build` is unused.** The ABC says it validates identifiers, but today the backend stores it and checks only bus names against the pandapower net.
- **Only pandapower** is implemented as a backend.

Next: [08 Uncertainty quantification](08_uq.md).
