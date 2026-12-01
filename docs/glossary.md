# Glossary

Every acronym, symbol and technical term used in the documentation is explained here. In the chapters a term is linked to its entry with the `{term}` role on first use, for example {term}`GIC`; the same role works in your own Sphinx pages.

## Symbols

SI units throughout (see [Conventions](dev/conventions.md)); quantities in code carry their unit in the name (`thickness_m`, `amplitude_nT`).

| Symbol | Meaning | Unit | Where |
|---|---|---|---|
| $\mathbf{B}(t)$, $B_x$, $B_y$ | horizontal magnetic field at the Earth's surface | T (inputs often in nT) | [01](theory/01_sources.md) |
| $\sigma$, $h_n$ | conductivity and thickness of Earth layer $n$ | S/m, m | [02](theory/02_earth_models.md) |
| $Z(\omega)$ | {term}`surface impedance`: the transfer function from $B$ to $E$ ($E = Z B/\mu_0$) | ohm | [02](theory/02_earth_models.md) |
| $\mu_0$ | vacuum permeability | H/m | [02](theory/02_earth_models.md), [03](theory/03_efield.md) |
| $\mathbf{E}(t)$, $E_x$, $E_y$ | horizontal geoelectric field | V/m | [03](theory/03_efield.md) |
| $V_\mathrm{th}$ | {term}`Thevenin voltage` of a branch: the line integral of $E$ along it | V | [04](theory/04_networks.md) |
| $R$, $g = 1/R$ | branch resistance and conductance | ohm, S | [04](theory/04_networks.md) |
| $Y^n$ | network admittance matrix (line conductances) | S | [05](theory/05_solver.md) |
| $Y^e$ | diagonal earthing-admittance matrix, $1/Z^e$ on the diagonal | S | [05](theory/05_solver.md) |
| $J^e$ | injected-current vector built from $g\,V_\mathrm{th}$ | A | [05](theory/05_solver.md) |
| $V$ | ground-potential rise at every node | V | [05](theory/05_solver.md) |
| $I_\mathrm{eff}$ | effective per-phase DC current through a transformer ($I_\mathrm{neutral}/3$) | A | [06](theory/06_devices.md), [07](theory/07_acpf.md) |
| $K$ | {term}`K-factor`: reactive absorption per ampere | Mvar/A | [06](theory/06_devices.md) |
| $V_\mathrm{pu}$ | bus voltage magnitude in per unit of its nominal value | pu | [06](theory/06_devices.md), [07](theory/07_acpf.md) |
| $\Delta Q$ | reactive power a saturated transformer absorbs: $K\,\lvert I_\mathrm{eff}\rvert\,V_\mathrm{pu}$ | Mvar | [06](theory/06_devices.md) |
| $H_n$ | harmonic current of order $n$ as a percentage of the fundamental (`order_n_pct` in the table) | % | [06](theory/06_devices.md) |
| $\mathrm{THD}$ | total harmonic distortion, here the root-sum-square of the tabulated orders | % | [06](theory/06_devices.md), [07](theory/07_acpf.md) |
| $\rho$, $\delta_r$, $\tau_e$, $R_e$, $k(t)$ | ambient temperature, top-oil rise at rated load, top-oil time constant, hot-spot coefficient, fractional loading | degC, degC, min, degC/A, 1 | [06](theory/06_devices.md) |
| $f_Z, f_I, f_P$ | ZIP weights of a load: constant impedance, constant current, constant power | 1 | [07](theory/07_acpf.md) |
| $v_\mathrm{tol}$, $N_\mathrm{max}$ | voltage tolerance and iteration cap of the coupling loop (`acpf.v_tol`, `acpf.max_iter`) | pu, 1 | [07](theory/07_acpf.md) |
| $\lambda$ | continuation-power-flow parameter (planned) | 1 | [07](theory/07_acpf.md) |

## Terms and acronyms

```{glossary}
alpha release
  A pre-1.0 version whose equations, parameter values and API are not independently verified and **will change**. Every theory page opens with this warning. Some parameters are {term}`placeholders <placeholder>`; the [publication policy](user/parameters.md#publication-policy) tells you which and can refuse to run on them.

GIC
  Geomagnetically induced current: the quasi-DC current driven through grounded conductors (power-grid neutrals, pipelines, cables, rail) by the geoelectric field of a {term}`GMD`. Typically amperes to hundreds of amperes, varying over seconds to minutes. See [chapter 05](theory/05_solver.md).

GMD
  Geomagnetic disturbance: a rapid change of the Earth's magnetic field caused by magnetospheric and ionospheric currents during a space-weather event. By Faraday's law it induces the geoelectric field that drives {term}`GIC`. See [chapter 01](theory/01_sources.md).

surface impedance
  The complex transfer function $Z(\omega)$ that turns the horizontal magnetic field at the surface into the horizontal electric field, $E = Z B/\mu_0$. It depends on the conductivity structure below: a complex scalar per frequency for a 1-D Earth, a 2x2 tensor for 2-D, a spatial kernel for 3-D (planned). Unit: ohm. See [chapter 02](theory/02_earth_models.md).

Wait recursion
  The bottom-up algorithm that computes the surface impedance of a horizontally layered half-space from the layer conductivities and thicknesses (Wait 1954). See [chapter 02](theory/02_earth_models.md).

plane-wave assumption
  The approximation that the source magnetic field is spatially uniform over the footprint of the network, so the field computation reduces to a one-dimensional frequency-domain transfer function per site. It fails near sharp source gradients such as the auroral electrojet edge. See [chapter 03](theory/03_efield.md).

NAM
  Nodal Admittance Matrix: the standard power-industry method for GIC. It solves the symmetric positive-definite system $(Y^n + Y^e)\,V = J^e$ for the ground-potential rise at every node. Identical in content to {term}`LPm`. See [chapter 05](theory/05_solver.md).

LPm
  Lehtinen-Pirjola method, modified (Pirjola et al. 2022): a re-derivation of the 1985 Lehtinen-Pirjola method that avoids the fictitious very large earthing impedance for ungrounded nodes. Mathematically the same linear system as {term}`NAM`; GeoPulse exposes both labels on one solver.

Thevenin voltage
  The equivalent voltage source of a network branch in a geoelectric field: $V_\mathrm{th} = \int \mathbf{E}\cdot d\boldsymbol{\ell}$ along the branch, in volts. It is the forcing term of the {term}`NAM` solve. See [chapter 04](theory/04_networks.md).

DSTL
  Distributed-Source Transmission Line theory (Boteler 1997): a buried pipeline (or rail) is a transmission line with series impedance, shunt leakage to the soil and a distributed source equal to the electric field along it. GeoPulse discretises it into equivalent-pi sections. See [chapter 04](theory/04_networks.md).

earthing impedance
  The impedance $Z^e$ (ohm) between a node and remote Earth: the grounding resistance of a substation, or the leakage of a pipeline section. Its inverse fills the diagonal of $Y^e$. A node with no earthing path has zero earthing admittance. See [chapter 05](theory/05_solver.md).

conductor network
  The graph of nodes and branches that stands for a grounded infrastructure (power grid, pipeline, cable, railway) in a GIC calculation. All networks share the {py:class}`~geopulse.network.base.ConductorNetwork` interface. See [chapter 04](theory/04_networks.md).

hot-spot temperature
  The temperature of the hottest spot in a transformer winding. GeoPulse follows Mate et al. (2021): $\rho_h = \rho + \delta_e + R_e\,\lvert I_e\rvert$, the top-oil temperature plus a rise proportional to the effective GIC. See [chapter 06](theory/06_devices.md).

THD
  Total harmonic distortion: the ratio of the harmonic content of a waveform to its fundamental, in percent. In the coupled AC solve GeoPulse approximates it as the root-sum-square of the tabulated harmonic-injection percentages. See [chapter 06](theory/06_devices.md) and [chapter 07](theory/07_acpf.md).

Uncertain
  GeoPulse's wrapper type {py:class}`~geopulse.uq.uncertain.Uncertain` for a value that may carry a distribution (`deterministic`, `gaussian`, `uniform` or `ensemble`) and Monte-Carlo samples. A deterministic value has no overhead. See [chapter 08](theory/08_uq.md).

half-cycle saturation
  The mechanism by which a quasi-DC current in a transformer neutral offsets the core flux so that the core saturates during one half of each AC cycle. The magnetising current becomes large and distorted: mostly reactive (see {term}`reactive power`), with even harmonics. See [chapter 06](theory/06_devices.md).

reactive power
  The out-of-phase component of AC power, in var (Mvar here). A saturated transformer absorbs it, which depresses bus voltages; it is the main way {term}`GIC` threatens the AC grid. Absorption is positive in GeoPulse.

K-factor
  The coefficient $K$ (Mvar/A) in $\Delta Q = K\,\lvert I_\mathrm{eff}\rvert V_\mathrm{pu}$ that turns effective DC current into reactive absorption. It depends strongly on core type. The shipped values are order-of-magnitude {term}`placeholders <placeholder>`. See [chapter 06](theory/06_devices.md).

cathodic protection
  An electrochemical corrosion-prevention system on buried steel pipelines that holds the pipe at a negative potential against the soil. {term}`GIC` shifts that potential outside its protective window; the device model is planned.

PSP
  Pipe-to-soil potential: the DC voltage between a buried pipeline and the soil, in volts, measured against a reference electrode. {term}`GIC` makes it swing; the swing is what reduces corrosion protection. See [chapter 04](theory/04_networks.md).

IAGA-2002
  The text format in which magnetometer observatories (INTERMAGNET and others) publish their time series. GeoPulse reads it in {py:func}`geopulse.io.iaga2002.read_iaga2002`. See [chapter 01](theory/01_sources.md).

exceedance curve
  The fraction of time (or the probability) that a quantity such as the GIC exceeds each level, plotted against the level. Used to express risk without a single worst case. See [chapter 09](theory/09_metrics.md).

ACPF
  AC power flow: the steady-state solution of the AC network (bus voltages, angles, power flows) for given loads and generation. In GeoPulse the {term}`GIC`-induced reactive load is added to an ACPF solve to find the voltage impact. See [chapter 07](theory/07_acpf.md).

limit cycle
  A repeating sequence of states. In the iterated coupling loop it means the set of tripped loads has recurred, so further iteration cannot settle. GeoPulse reports it (`CoupledResult.limit_cycle`) instead of iterating forever. See [chapter 07](theory/07_acpf.md) for what the current check does and does not distinguish.

provenance
  Where a number came from. Every GeoPulse parameter is a table `{value, unit, status, source}`, so you can always ask. See [Parameters](user/parameters.md).

status
  The standing of a parameter: `sourced` (from a document), `assumed` (a physical {term}`placeholder`), `unknown` (`TBD`; using it raises an error), `override` (set by you), or `setting` (a numerical knob such as a tolerance, with no physical claim).

fingerprint
  A short hash of every parameter key, value and status (`ParameterSet.fingerprint()`), used to tie a result to the exact inputs that produced it.

placeholder
  A physical parameter whose shipped value is an order-of-magnitude stand-in, with status `assumed`: the transformer {term}`K-factors <K-factor>` and the harmonic table. It must be replaced before a published result. See {term}`publication policy`.

AssumptionWarning
  The warning ({py:class}`geopulse.exceptions.AssumptionWarning`) emitted when a calculation reads an `assumed` {term}`placeholder`. It is an ordinary `UserWarning`, so you can filter it or turn it into an error. See [Errors](user/errors.md).

publication policy
  The parameter `policy.assumed`: `warn` (default) emits an {term}`AssumptionWarning`, `error` raises `ConfigurationError` so a run that feeds a paper cannot use a {term}`placeholder`, `ignore` is silent. See [Parameters](user/parameters.md#publication-policy).

MNA
  Modified Nodal Analysis: nodal analysis extended with extra unknowns (the currents of ideal voltage sources) so that sources with no series resistance can be handled. GeoPulse's MNA solver ({py:mod}`geopulse.solver.mna`) handles ideal voltage sources in the DC problem; reactive elements are planned.
```
