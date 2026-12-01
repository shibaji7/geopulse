# Architecture

![The seven stages of the engine, the quantity each hands on, and the shared services](../figures/pipeline_architecture.png)

*Read left to right: each stage turns the previous stage's quantity into the next one. `uq` and the
configuration layer run underneath all of them. Red marks the AC power-flow coupling, the stage that
closes the loop from GIC to grid impact.*

```text
B(t) -> Z(w) -> E(r, t) -> V_th = integral E.dl -> ([Yn] + [Ye]) V = Je -> dQ, harmonics, heat -> V_bus, trips
sources  earth    efield        network                  solver                devices            acpf
```

## The package map

| Package | Role | Key public names | Status |
|---|---|---|---|
| `geopulse.sources` | magnetic-field input | `BFieldSource`, `SyntheticSource`, `INTERMAGNETSource`, `SuperMAGSource` | implemented; `swmf_mhd` is planned |
| `geopulse.earth` | conductivity models and surface impedance | `EarthModel`, `Layered1D`, `ScalarImpedance`, `TensorImpedance`, `get_model` | 1-D and coast-effect 2-D implemented; finite-difference 2-D and 3-D planned |
| `geopulse.efield` | geoelectric field | `compute_efield_planewave` | plane wave implemented; coastal, convolution, non-uniform planned |
| `geopulse.network` | grounded-conductor graphs | `ConductorNetwork`, `Node`, `Branch`, `PowerGridNetwork`, `PipelineNetwork`, `RailwayNetwork`, `TripCapableLoad`, helpers | grid, pipeline and railway implemented; cable, graph, Thevenin planned |
| `geopulse.solver` | circuit solution | `Solver`, `NAMSolver`, `solve_nam` | NAM and MNA (DC, ideal voltage sources) implemented; SPICE bridge and sparse planned |
| `geopulse.devices` | what GIC does to equipment | `TransformerModel`, `CoreType`, `gic_to_reactive`, `saturation_harmonics`, `ResistiveBlocker` | transformer, blocker and FFT harmonics implemented; cathodic protection, rectifier planned |
| `geopulse.acpf` | AC power-flow coupling | `ACPFBackend`, `PandapowerBackend`, `solve_coupled`, `CoupledResult` | implemented (extra `[acpf]`) |
| `geopulse.metrics` | risk metrics | `summary_stats`, `exceedance_curve`, `compute_thd` | GIC statistics and THD implemented; return period, hot-spot proxy planned |
| `geopulse.uq` | uncertainty | `Uncertain`, `propagate_uncertainty` | core implemented; Monte-Carlo engine and Sobol planned |
| `geopulse.io` | files | `read_iaga2002`, `read_matpower_gmd`, `write_results`, `read_results` | implemented; GeoJSON planned |
| `geopulse.viz` | figures | `plot_network_map`, `plot_timeseries`, `apply_style`, `apply_preset`, `save_figure` | implemented |
| `geopulse.config` | layered TOML parameters and the pipeline spec | `load_parameters`, `ParameterSet`, `load_config` | implemented |
| `geopulse.log`, `geopulse.exceptions`, `geopulse.units` | plumbing | `configure_logging`, `GeoPulseError`, `convert` | implemented |
| `geopulse.future` | documented stubs | see [the API](../api.rst) | planned |

## The three abstract base classes

Three abstractions do most of the work; everything else plugs into them.

* **`Impedance`** (`geopulse.earth.impedance`): every Earth model returns one, and every E-field
  module calls `impedance.apply(Bx_f, By_f)`. The 1-D case is a complex scalar per frequency, the 2-D
  case a 2x2 tensor, a planned 3-D case a spatial kernel. Downstream code never branches on the tier.
* **`ConductorNetwork`** (`geopulse.network.base`): cables, grids, pipelines and railways all expose
  nodes, branches, an admittance matrix, an earthing-impedance matrix and Thevenin voltages. The
  solver sees only those.
* **`Uncertain`** (`geopulse.uq.uncertain`): wrap any value in it and it flows through the pipeline;
  a deterministic value costs nothing.

`Solver` and `ACPFBackend` are the other two plug-in points: a new circuit solver or a new AC engine
implements one ABC and the rest of the engine uses it unchanged.

## Where state lives

There is no global mutable state. Functions take their inputs and, where they need numbers from the
configuration, an optional `params` that falls back to a cached, read-only `default_parameters()`.
Matrix helpers return copies, so one loaded network can drive many scenarios. The only module-level
state is the logging handlers that `configure_logging` installs and replaces.

## Extending it

| To add | Do this |
|---|---|
| an Earth model | subclass `EarthModel` and return an `Impedance`; register it in `geopulse.earth.library` or the `geopulse.earth_models` entry-point group |
| an infrastructure type | subclass `ConductorNetwork`; register it in the `geopulse.networks` entry-point group |
| a circuit solver | subclass `Solver`; register it in the `geopulse.solvers` entry-point group |
| an AC engine | subclass `ACPFBackend` (`build`, `inject_reactive`, `solve`) |
| a planned feature | write the stub under `geopulse.future` mirroring its final path; see [ADR 0002](adr/0002-stubs-live-in-future.md) |
