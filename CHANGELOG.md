# Changelog

All notable changes to GeoPulse will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

## [0.3.0a3] - 2026-12-02

Reads PSS/E + GIC network files, so grids larger than EPRI21 (UIUC150 and
the ACTIVSg cases) can be solved; validated against PowerWorld 23 on UIUC150.

### Added
- `geopulse.io.psse_gic`: read a PSS/E v33 `.raw` case and its version-3 `.gic`
  file into the DC (GIC) network, with PowerWorld's rules as ported from
  PowerModelsGMD.jl: substation grounding (given, overridden or assumed and
  flagged), line resistances and a minimum coupled length, grounded-wye,
  delta and autotransformer windings, three-winding units, blocking devices,
  neutral resistors and implicit generator step-ups. `effective_gic` gives
  PowerWorld's per-phase effective transformer GIC, and
  `PowerGridNetwork.from_psse(raw, gic)` loads a network in one call (#41).
- `benchmarks/uiuc150/`: the UIUC 150-bus grid and PowerWorld 23's solution for
  a 1 V/km eastward field; bus voltages, line flows and transformer GIC agree
  within 0.25 % (`tests/integration/test_uiuc150_benchmark.py`).
- `MatpowerGMDCase.meta` for reader-specific extras, and a `coupled = False`
  branch flag that `PowerGridNetwork` honours (no induced voltage).

## [0.3.0a2] - 2026-12-01

A packaging release that exercises the new release automation; the library
code is unchanged from 0.3.0a1.

### Changed
- Every `v*` tag now publishes to TestPyPI first, and PyPI publishing waits for
  it to succeed (and for the `pypi` environment approval).
- Read the Docs rebuilds `latest` on every push to `main` and builds a
  versioned docs page for every release tag (`.github/workflows/docs.yml`,
  using the `RTD_TOKEN` repository secret).

## [0.3.0a1] - 2026-12-01

The foundations release. Typed errors, standard logging and layered TOML
parameters with provenance and a publication policy; Python 3.11 or newer.
The documentation site is rebuilt around nine theory chapters. New: an MNA
solver with ideal voltage sources, railway track circuits, GIC statistics and
exceedance curves, FFT harmonics and IEEE 519 THD, time-series plots and
DC-equivalent circuit schematics. Planned features live in `geopulse.future`.
Breaking changes are listed below; still alpha.

### Added
- **MNA solver** (`geopulse.solver.mna`): `solve_mna`, `MNASolver` and
  `VoltageSource` extend NAM with ideal voltage sources (zero-impedance
  connections, forced potentials), solving the augmented system
  `[[G, B^T], [B, 0]] [V, I_vs] = [J, V_s]`. With no sources it reduces to NAM
  bit for bit. Source currents are reported in
  `SolverResult.metadata["voltage_source_currents_A"]`. A singular system (no
  earth path, or a loop made only of voltage sources) raises `TopologyError`.
  Still DC: reactive elements are planned.
- **GIC metrics** (`geopulse.metrics.gic`): `summary_stats` returns a
  `GICStats` (peak, RMS, the 50th/90th/99th percentiles of `|x|` with the 90th
  following NERC GIC-90, the finite-sample count, and the time above each
  threshold); `exceedance_curve` returns the empirical `P(|X| >= x)` of
  Pulkkinen et al. (2012) on a log or linear grid. NaN and inf samples are
  dropped.
- **Harmonics and THD**: `geopulse.devices.harmonics.extract_harmonics`
  returns a `HarmonicSpectrum` (RMS amplitude at each integer multiple of the
  fundamental from an FFT, DC kept separately), and
  `geopulse.metrics.thd.compute_thd` gives the IEEE 519-2014 THD as a ratio,
  DC excluded unless `include_dc=True`. `compute_thd` moved from
  `devices.harmonics` (a stub) to `metrics.thd`.
- `geopulse.future.devices.half_cycle_harmonics` reserves the API for
  predicting a transformer's excitation-current harmonics from a DC bias
  with the Walling & Khan (1991) curves (stub, WP3.b; it raises
  `NotImplementedYetError`). `benchmarks/walling_khan_1991/README.md`
  describes the CSV format the implementation needs.
- **Railway track circuits** (`geopulse.network.railway`): `RailwayNetwork`
  and `RailwayParameters` model a two-rail signalling section as one DSTL
  conductor (the pipeline's equivalent-pi discretisation) with any number of
  bonded grounds along the track; node voltages are rail-to-earth potentials.
  `RailwayNetwork.from_file` reads a TOML file. The shared WGS84 segment
  geometry moved to `geopulse.geo.segment_offsets_m`, also used by
  `PipelineNetwork`.
- **Stacked time-series plots** (`geopulse.viz.timeseries`):
  `plot_timeseries` draws one `TimeSeriesPanel` per row on a shared time
  axis (seconds, minutes, hours or UTC datetimes), with per-panel unit
  scaling, y-limits and legends, into new or supplied axes. Colours follow
  the active theme, and `savepath` output is byte-identical on rerun.
- **Documentation site.** A new landing page, nine theory chapters
  (`docs/theory/01..09`, every code snippet run), a glossary of terms and
  symbols linked with the `{term}` role, a reference list, a gallery of
  example pages generated from the example scripts, and a developer guide
  (`docs/dev/`: architecture, conventions, testing, tooling, figures). The API
  reference lists every module, documents each object once where it is
  defined (re-exports are no longer repeated), and builds with zero Sphinx
  warnings.
- **Figure style** (`geopulse.viz.style`): themes `scubas` and `tol`, a named
  `PALETTE`, `apply_style`, `style_context`, `panel_label`, and `save`, which
  writes figures without volatile metadata so they are byte-identical on
  rerun. A `docs` preset, and `viz.theme` / `viz.preset` parameters
  (`config/defaults/viz.toml`).
- **Figure pipeline**: `scripts/make_doc_figures.py` regenerates the eleven
  figures in `docs/figures/` (six concept figures drawn from the library,
  five from the examples); `scripts/gen_example_docs.py` regenerates
  `docs/examples/` and has a `--check` mode. A `Makefile` wraps these and the
  usual checks (`make help`).
- Tests for the site (`tests/docs/`): relative links resolve, referenced
  figures exist and stay under 500 KB, every `{term}` has a glossary entry,
  the example pages are current, and each concept figure renders headless.
- **Layered TOML parameters with provenance** (`geopulse.config`,
  `geopulse.units`). Every number a calculation uses is a table
  `{value, unit, status, source}` with status `sourced`, `assumed`,
  `unknown` (`"TBD"`: using it raises `MissingParameterError`), `override`
  or `setting` (a numerical knob with no physical claim). Three layers, last
  wins: shipped defaults (`config/defaults/*.toml`, each entry a complete
  table), your TOML file (a bare value becomes `override`; a typo key is an
  error with a "did you mean" hint; a value may give its own unit of the same
  kind), then `--set` / `overrides=`. `load_parameters`, `default_parameters`,
  `ParameterSet` (`get`, `has`, `param`, `with_overrides`, `counts`,
  `fingerprint`, `table_md`). Migrated, with no change to the physics: the
  transformer K-factors, the ACPF `mode`, `max_iter` and `v_tol`, and the
  logging keys; regression tests pin the old values.
- **Publication policy** `policy.assumed = warn | error | ignore`. Reading an
  `assumed` placeholder (the K-factors, the harmonic table) emits an
  `AssumptionWarning` by default, or raises `ConfigurationError` under
  `error`, so a clean run under `error` proves every placeholder was replaced.
  `gic_to_reactive`, `saturation_harmonics` and `solve_coupled` take an
  optional `params`; `solve_coupled`'s `mode`, `max_iter` and `v_tol` now
  default from it.
- **CLI**: `--params FILE` and repeatable `--set section.name=value` on `run`
  and `params`; new `geopulse params [--status] [--section] [--format
  table|md|json]`; `geopulse run run.toml` reads the parameter file named by
  its `parameters` key (relative to the spec) and applies its `[logging]`.
- `devices.harmonic_table_path` lets you replace the shipped harmonic table with
  your own calibrated one (validated by `validate_harmonic_table`) instead of
  editing a file inside `site-packages`.
- Docs: `docs/user/parameters.md` (with a generated table of every parameter that
  a test keeps in sync), `docs/user/cli.md`, ADRs 0005 and 0006.
- **`geopulse.future`** — the documented stubs now live in one place,
  mirroring the package each will move to (`geopulse.future.network.cable`
  becomes `geopulse.network.cable` when implemented), so the real packages
  hold only working code. 19 pure stubs moved:
  `devices.{cp_unit,rectifier}`, `earth.unstructured_3d`,
  `efield.{coastal,convolution,nonuniform}`, `io.geojson`,
  `metrics.{exceedance,hotspot}`, `network.{cable,graph,thevenin}`,
  `solver.{pyspice_bridge,sparse}`, `sources.swmf_mhd`,
  `uq.{distributions,montecarlo,sensitivity}`, `viz.spectra`. Stubs that
  open pull requests implement (`viz.timeseries`, `metrics.gic`,
  `metrics.thd`, `devices.harmonics`, `network.railway`, `solver.mna`) stay
  in place. The old stub paths never worked, so no aliases are kept; the
  `geopulse.networks` `cable` entry point now targets
  `geopulse.future.network.cable`. See ADR 0002.
- **Error taxonomy** (`geopulse.exceptions`). New `MissingParameterError`,
  `TopologyError`, `OptionalDependencyError`, `UnknownNameError`,
  `GeoPulseWarning` and `AssumptionWarning`. Errors take an optional `hint=`,
  carry an `exit_code`, and all pickle correctly (Monte-Carlo workers).
  `DataError` is now also a `ValueError`, `NotImplementedYetError` a
  `NotImplementedError`, so existing handlers keep working. See ADR 0001 and
  `docs/user/errors.md`.
- **Logging** (`geopulse.log`): `configure_logging`, `set_log_level`,
  `resolve_level`, `parse_levels`, with per-package levels, an optional log
  file, and the precedence flag > `GEOPULSE_LOG_LEVEL` > parameters >
  `WARNING`. The CLI gains `-v`, `-vv`, `-q`, `--log-level` and `--log-file`
  on every subcommand, and maps errors to exit codes (documented). New log
  lines in the NAM solver, the ACPF coupling loop and pandapower backend,
  the harmonic-table clamp, the HDF5/IAGA/MATPOWER readers and the B-field
  sources. See ADR 0003 and `docs/user/logging.md`.
- Docs: `docs/user/logging.md`, `docs/user/errors.md`, `docs/dev/adr/`
  (ADRs 0001-0004), and the `geopulse.future` and `geopulse.log` entries in
  the API reference.
- Tests: 170 new tests for the exceptions, logging, CLI, `future` contract
  and instrumentation (302 -> 472 passing).
- `geopulse.viz.network_schematic` — publication-style DC-equivalent
  circuit schematics for GIC modelling. Three complementary renderers:
  - `plot_transformer_dc_equivalent(config)` — reproduces
    Mate, Barnes, Bent & Cotilla-Sanchez (2021) Fig 1 panels a/b/c
    (`gywe-delta`, `gywe-gywe`, `gywe-gywe-auto`) as fixed-layout
    reference figures. Data-free; ideal for a methods-section figure.
  - `plot_substation_dc_equivalent(network, sub_id, ...)` — one
    substation from a real parsed `PowerGridNetwork` as its
    DC-equivalent circuit, with real transformer winding resistances,
    real `R_gnd`, outgoing transmission-line stubs annotated with
    induced voltage `V_e = E·L`, and live `I_GIC` on the grounding
    leg when a solver result is supplied.
  - `plot_network_dc_equivalent(network, ...)` — whole-network
    schematic: every live substation as a compact `R_gnd`-to-ground
    block laid out by geographic coords, connected by transmission-
    line elements labelled with real `Ω` values, with live GIC per
    substation.
  All three share the same IEEE-symbol backend (`schemdraw`), so
  `geopulse.viz.presets` continues to apply for column-width sizing
  and font choices.
- `schemdraw>=0.19` added to the `[viz]` optional-dependency group.
  Calling a renderer without it raises `OptionalDependencyError` with a
  `pip install geopulse[viz]` hint.
- `geopulse.acpf.coupling.solve_coupled(...)` — fifth and final
  subsystem of the AC-power-flow coupling programme (spec §6.1),
  closing the loop from GIC → grid impact. Consumes per-transformer
  neutral currents (from `NAMSolver`), applies
  `gic_to_reactive` to produce a per-bus ΔQ map, runs the
  caller-supplied `ACPFBackend` to solve the AC network, aggregates
  `saturation_harmonics` into a per-bus RSS-THD, and evaluates every
  caller-supplied `TripCapableLoad`. Returns a `CoupledResult`
  carrying the AC solution, per-bus ΔQ / harmonics / THD, load
  states, and unserved-MW aggregate.
  - `mode="single_pass"` (default) — one flow of information, no
    feedback.
  - `mode="iterated"` — repeat with tripped-load Q compensated via a
    negative reactive injection, until bus V converges within
    `v_tol`, `max_iter` is reached, or the tripped-load set repeats
    (limit cycle). Limit-cycle termination is reported explicitly
    via `CoupledResult.limit_cycle=True` and a metadata note
    (spec §6.1 makes the oscillating solution a first-class
    physical result, not a solver failure).
  - Documents two spec-called-out approximations in every result's
    metadata: the injection-percentage-as-terminal-voltage-THD
    simplification (spec §6.3, §10 item 2) and the P-cancellation
    limitation of iterated mode (the pandapower net holds tripped
    loads' P constant; only their Q is compensated).
  - `TransformerContribution` frozen dataclass carries every
    transformer's coupling-loop inputs (bus, neutral current, core
    type, K override for autotransformers).
  - `CoupledResult` frozen dataclass carries every output including
    the `ACPFResult`, per-bus ΔQ / harmonics / THD maps, load
    states, unserved MW, iteration count, and the limit-cycle flag.
  - 16 new regression tests covering zero-GIC base-case reproduction
    (spec §8 item 3), ΔQ / THD growth with GIC, multiple
    transformers at the same bus summing correctly, duplicate-
    transformer-id rejection, autotransformer-silently-skipped-from-
    harmonics-sum (spec §10 item 3), load evaluation under normal
    and collapse conditions, iterated-mode convergence and P-
    cancellation caveat, unknown-mode rejection, and metadata
    plumbing. Full suite grows to 302 passed / 2 skipped.

- `geopulse.acpf` — first subsystem of the AC-power-flow coupling
  programme (spec §5). New abstract base class `ACPFBackend` (with
  `build` / `inject_reactive` / `solve` / `continuation`) plus small
  frozen result dataclasses `ACPFResult`, `LoadDirection`, `PVCurve`.
  Concrete `PandapowerBackend` implementation:
  - Accepts a MATPOWER `.m` path (via `pandapower.converter.from_mpc`)
    or an existing `pandapower.net` (deep-copied so caller state is
    never mutated).
  - `inject_reactive(delta_q)` adds one zero-P / non-zero-Q load per
    bus for each `ΔQ` entry, with a well-known name so successive
    calls replace the previous injection instead of accumulating.
  - `solve()` returns a non-converged `ACPFResult` rather than raising
    when Newton-Raphson diverges — spec §7 makes voltage collapse a
    first-class physical result.
  - `continuation()` is stubbed with `NotImplementedYetError` under
    the `acpf-continuation-pf` work-package tag; the ABC still
    requires it so the coupling loop (subsystem 5) can call it once
    implemented.
  - `pandapower>=3.0` sits behind a new `[acpf]` optional-dependency
    extra. `import geopulse` continues to work without pandapower;
    `PandapowerBackend()` raises `DataError` with a
    `pip install geopulse[acpf]` install hint at instantiation time
    if the dep is missing.
  - `[all]` now includes `[acpf]`. Full ACPF path exercised by 25
    new tests: ABC abstract-instantiation refusal, dataclass frozen
    invariants, missing-dep behaviour, build from both a pandapower
    net and a MATPOWER path, deep-copy semantics, zero-ΔQ base-case
    reproduction, monotone V drop with ΔQ, idempotent replacement,
    collapse-not-crash on unphysical injection, unknown-bus
    rejection, and the continuation stub. `pytest.importorskip` on
    `pandapower` at the top of the backend test file so a lean
    install still runs the base-class tests cleanly.

- `geopulse.devices.transformer.saturation_harmonics(i_gic_eff,
  core_type, model="empirical", max_order=5)` — third subsystem of the
  AC-power-flow coupling programme (spec §6.3). GIC-driven half-cycle
  saturation → harmonic-current injection at the transformer terminal,
  returned as `%` of fundamental for orders 1..`max_order` (fundamental
  is always element 0 and equals 100.0). Empirical piecewise-linear
  lookup on core-type-specific breakpoint tables shipped in
  `src/geopulse/devices/data/harmonic_injection.yaml` — edit that
  file to recalibrate without a code change. Values are placeholders
  with the qualitative structure right (even harmonics dominate odd,
  same core-type ordering as the K-factors) but absolute magnitudes
  must be calibrated against the GIC literature before publication
  (spec §10 item 2). `CoreType.AUTOTRANSFORMER` is deliberately absent
  from the empirical table (spec §10 item 3) and raises `DataError`.
  `model="analytical"` is a stub for the future B-H flux-integration
  work package and raises `NotImplementedYetError`. 14 new regression
  tests cover fundamental-always-100, even-dominate-odd, monotonic
  growth with `|I_eff|`, core-type ordering, sign invariance, refused
  autotransformer, stub-analytical-model, argument validation,
  `max_order` shape and padding-with-zero for orders beyond the table,
  and saturating extrapolation beyond the top breakpoint.
- `geopulse.devices.transformer.CoreType` and
  `gic_to_reactive(i_gic_eff, core_type, v_pu=1.0, k_override=None)` —
  first subsystem of the AC-power-flow coupling programme
  (`geopulse-acpf-coupling-handoff.md` §6.2). Linear GIC → reactive-
  absorption model
  ``ΔQ [MVAr] = K · |I_eff| · V_pu`` with a five-member core-type
  enumeration (three-limb, five-limb, shell-form, single-phase bank,
  autotransformer) and a module-level placeholder K-factor table
  (`K_FACTOR_PLACEHOLDERS_MVAR_PER_A`) that is intentionally
  order-of-magnitude only pending literature calibration. Autotransformer
  effective-current weighting is a known-subtle calibration (spec §10
  item 3), so `CoreType.AUTOTRANSFORMER` refuses to use a placeholder
  and raises `DataError` if `k_override` is not supplied. Uncertainty
  propagates automatically via `Uncertain`. Zero cost when all inputs
  are deterministic. 13 new regression tests cover monotonicity,
  core-type ordering, sign invariance, linearity in both `|I_eff|` and
  `V_pu`, the `k_override` path, the autotransformer refusal, and
  MC propagation.
- `geopulse.network.loads.TripCapableLoad` (and `LoadState` enum) —
  fourth subsystem of the AC-power-flow coupling programme
  (`geopulse-acpf-coupling-handoff.md` §6.4). A voltage- and
  harmonic-sensitive load primitive with ZIP decomposition (constant
  power / constant current / constant impedance), an
  undervoltage-plus-time-delay trip, an independent THD-plus-delay
  trip, and an explicit `TRIPPED → RECONNECTING → CONNECTED` state
  machine so that uncontrolled mass reconnection can be modelled as a
  first-class hazard rather than an automatic side effect. Includes
  `current_magnitude_pu(v_pu)` to verify the destabilising property of
  constant-P load (I ∝ 1/V) vs constant-Z (I ∝ V). Contains
  **mechanism only** — application-specific trip thresholds
  (data-centre, hospital, aluminium smelter, etc.) belong in a
  downstream study repository. 23 new regression tests cover ZIP
  arithmetic, trip-threshold-plus-delay logic, transient dips that
  recover before the delay expires, harmonic trips, sustained-voltage
  reconnection, no-auto-reconnect configuration, immediate re-trip
  after reconnect, and every input-validation path.

### Changed (**breaking, pre-1.0**)
- **TOML is the only configuration and data format.** The pipeline spec is a
  TOML file (`geopulse run run.toml`); a `.yaml` or `.yml` spec is rejected
  with a hint. An unknown key in a spec section is now a `ConfigurationError`
  listing the allowed keys (it was a `TypeError`). `geopulse.config` is a
  package; `load_config` and the config dataclasses are re-exported from it.
- The harmonic-injection table is `devices/data/harmonic_injection.toml`
  (a one-to-one translation of the YAML it replaces).
- **Python 3.11 or newer** (3.10 reached end of life in October 2026); CI,
  ruff and mypy target 3.11. See ADR 0004.
- A singular NAM system now raises `TopologyError` (it raised
  `ConvergenceError`: a singular matrix is a degenerate network, not an
  iteration that failed).
- A missing `pandapower` now raises `OptionalDependencyError` (an
  `ImportError` naming the `acpf` extra) instead of `DataError`.
- `get_model("typo")` raises `UnknownNameError` (still a `KeyError`);
  invalid layers and distributions raise `DataError` (still a `ValueError`).
- The default log level is `WARNING` (it was `INFO`).

### Changed
- All example scripts use `apply_style()` and `save()`, take their colours
  from `PALETTE`, and write to the git-ignored `outputs/examples/` instead of
  the tracked `examples/output/`. Five example docstrings now state their
  question, input and expected result.
- The pre-push documentation hook builds with `-W`, so a new Sphinx warning
  fails the push, and clears stale generated API pages first.
- **Minimum numpy raised from `>=1.24` to `>=2.0`** (`pyproject.toml`,
  `environment.yml`, `environment-minimal.yml`). Fixes issue #21:
  `ResistiveBlocker.inject_gic` calls `numpy.trapezoid`, which was
  introduced in numpy 2.0. The previous floor advertised compatibility
  with numpy 1.24–1.26 but the device model crashed at runtime on
  those versions. Bumping the floor removes the false advertisement and
  matches the "no back-compat shims when we can just change the code"
  project preference.
- CI: a pull request runs the macOS tests on Python 3.13 only (pushes to
  `main` still run all three systems and three Python versions), and a new
  push to a pull request cancels its outdated run. `schemdraw` is in `[dev]`
  so the circuit-schematic tests run in CI.

### Removed
- **pyyaml** is no longer a dependency; the core is `numpy`, `scipy`,
  `matplotlib` and `h5py`. The YAML files that remain in the repository are
  tooling formats (conda, pre-commit, Read the Docs, GitHub).
- **loguru** is no longer a dependency and `geopulse.logger` is gone.
  `import geopulse` no longer calls `logger.remove()`, which used to delete
  every loguru handler the host application had registered.

### Fixed
- **An opened line now carries no current.** `NAMSolver.solve` took `[Y^n]`
  from the caller but built the driving current and the branch currents from
  the network's own branches, so a line removed with
  `geopulse.network.helpers.open_line` still injected its Thévenin source and
  reported a current (on a 3-segment test: 142 A and node voltages up to 226 V
  instead of at most 6.6 V). The solver now reads `[Y^n]` as the record of which
  lines are in service, through the new `geopulse.solver.nam.in_service_conductances`:
  a fully removed pair gets zero conductance, a partly removed pair (a line
  opened out of several in parallel) shares what is left in proportion, and
  conductance added by `add_tie` carries no source. Matrices that were not edited
  give bit-identical results (checked on EPRI21 and the pipeline model). The
  `helpers` module example also used a keyword that does not exist
  (`g_line=`; the parameter is `line_conductance_S`).
- `PowerGridNetwork` now places `dc_sub1` and `dc_sub7` on the map
  (issue #22). Both nodes have no branch neighbours in the shipped
  Horton EPRI21 MATPOWER file (T1 is entirely omitted; Sw.Sta 7 is
  transformerless), so the parser's existing zero-length-branch
  coordinate walk had nothing to inherit from and left them at
  `NaN`. A small `_HORTON_TABLE_I_FALLBACK` map now supplies both
  from Horton (2012) Table I. Solver-transparent — both subs are
  correctly isolated in the admittance matrix and Horton Table VII
  itself shows 0.00 A GIC for both under both field orientations;
  this change only enables visualisation code to place them on
  network maps.
- `network.helpers.evaluate_field_at_branch_midpoints` no longer
  produces `NaN` for every branch when *any* node in the network has
  `NaN` coordinates (issue #23). The local-projection origin now
  averages over only the finite-coord nodes, and branches touching a
  `NaN`-coord endpoint sample as `(0, 0)` — the right physics for a
  zero-length degenerate branch. Three regression tests cover the
  poisoned-mean, degenerate-branch, and all-NaN-network cases.

## [0.2.0a1] - 2026-07-30

Opens the v0.2 alpha train. First feature drop is a coordinated set
of four reusable library modules (PR #20 / `feature/core-additions`)
that unblock the upcoming `paper/shi-hypotheses` paper reproduction
and every future case study that touches network mutations, mitigation
devices, network maps, or venue-specific figure output.

### Added

- `geopulse.network.helpers` — post-hoc network-topology mutation
  helpers: `apply_resistive_blocker`, `open_line`, `add_tie`, plus a
  spatial-field sampler `evaluate_field_at_branch_midpoints` that
  evaluates a caller-supplied `f(x_km, y_km) → (Ex, Ey)` at each
  branch midpoint and returns the per-branch arrays that
  `PowerGridNetwork.compute_thevenin_voltages` accepts. All matrix
  helpers copy their input (scenario sweeps correct-by-construction).
- `geopulse.devices.blocker.ResistiveBlocker` — passive DeviceModel
  that instruments a resistive DC-blocker at a transformer neutral.
  Reports blocker voltage / peak-voltage / peak-power / dissipated-
  energy given a neutral GIC time series. Pairs with
  `network.helpers.apply_resistive_blocker` for the two-step
  compose-mitigate-and-instrument workflow.
- `geopulse.viz.network_map.plot_network_map` — matplotlib-only
  substation-scatter + line-segment network plot. No cartopy
  dependency (equirectangular is visually indistinguishable at ≤
  few hundred km extents). Handles `dict[node_id, value]` or
  per-node array, log-scale colour, axes injection for compose-into-
  larger-figure, savepath.
- `geopulse.viz.presets` — venue-figure preset registry (11 named
  presets: JGR / SW / Nature / IEEE 1col & 2col, AGU poster,
  presentation, preprint) with two-function API:
  `apply_preset(name)` sets matplotlib rcParams before you build
  the figure; `save_figure(fig, path, preset, ...)` resizes to the
  exact column width and writes every venue-required format.
  Level-1 readability warning always on; opt-in Level-2a mechanical
  fixes (rotate ticks on overlap, pack legend on overflow, scale-up
  tiny text, tight-layout) via new kwargs on `save_figure`.

### Tests

Full suite grows from 117 → 204 (+87 net across four new module test
files). All guardrails green (ruff D/N/C901/ANN, mypy, interrogate
≥ 85 %, pylint duplicate-code, check-no-version-drift).

### Docs

`docs/api.rst` gains a new Visualisation section and per-module rows
under Networks and Devices. `ROADMAP.md` flips four rows to Done and
refreshes the venue-preset sub-section to match the shipped registry.

## [0.1.0a3] - 2026-07-27

Renames the solver from "LPM" to "NAM" (=LPm) per collaborator feedback
(D. Boteler). The Nodal Admittance Matrix method is the long-established
label in the power industry (Boteler 2014); the "Lehtinen-Pirjola
modified" (LPm) formulation of Pirjola, Boteler, Tuck & Marsal (2022)
is mathematically identical. This release aligns GeoPulse's public
naming with both — one class, two labels, one code path.

### Changed (**breaking — no compat shim; PyPI users must update imports**)
- `geopulse.solver.lpm` → `geopulse.solver.nam`.
- `LPMSolver` → `NAMSolver(method_label="NAM" | "LPm")`. Both labels
  execute identical numerics; the choice only affects the string
  written into `SolverResult.metadata["solver_method"]` for report
  attribution.
- `solve_lpm` → `solve_nam`.
- `tests/integration/test_lpm_benchmark.py` → `test_nam_benchmark.py`.
- Entry point `[project.entry-points."geopulse.solvers"]` key renamed
  from `lpm` to `nam`.
- README architecture diagram updated: `LPM` → `NAM (=LPm)`, driving
  equation shown as `([Yⁿ] + [Yᵉ])V = Jᵉ`.

### Added
- `SolverResult.metadata: dict` field. Populated by `NAMSolver` with
  `{"solver_method": "NAM" | "LPm"}` so downstream reports can attribute
  the solve unambiguously.
- Full `Pirjola et al. (2022)` citation in the solver module docstring,
  identifying LPm and NAM as identical methods.

### Note on the equivalence
The current implementation always solved `([Yⁿ] + [Yᵉ])V = Jᵉ` — i.e.
the NAM/LPm formulation — never the original `(1 + Yⁿ·Zᵉ)⁻¹` form. The
0.1.0a0–a2 docstring called that "mathematically equivalent to" the
original LP method, which was correct but understated. This release
makes the label match what the math has always done.

## [0.1.0a2] - 2026-07-26

Metadata-only release. Publishes updated package authorship to PyPI.

### Changed
- `pyproject.toml` `authors` list now includes Xueling Shi and
  Michael Hartinger alongside Shibaji Chakraborty and David Boteler.
  The prose citation string in README.md and the docs landing page
  had already been updated to the same list in `7c84841`; this bump
  is what lands the change on PyPI package metadata (which is
  per-version immutable).

## [0.1.0a1] - 2026-07-26

Infrastructure release — no user-facing API changes. First release
published to real PyPI via OIDC Trusted Publishing.

### Added
- **Docs site** at https://geopulse.readthedocs.io/ — 107-page Sphinx
  build (landing + getting-started walkthrough + 54 auto-generated API
  pages). `.readthedocs.yaml` + full `docs/conf.py` with autosummary,
  myst-parser, intersphinx to numpy/scipy/h5py/matplotlib.
- **OIDC Trusted Publishing workflow**: `.github/workflows/release.yml`
  builds sdist+wheel on every `v*` tag push and publishes to PyPI
  without long-lived API tokens. Manual `workflow_dispatch` publishes
  to TestPyPI for rehearsal.
- **Pre-commit gate**: 8-hook pipeline (ruff lint + format, whitespace,
  EOF, YAML/TOML, large-file guard, mypy) + a `pre-commit` stage cleanup
  hook and two `pre-push` smoke checks (wheel build, Sphinx docs build).
- `[docs]` optional dependency group so RTD installs only what the build
  needs; `build` and `twine` added to `[dev]`.

### Changed
- CONTRIBUTING.md now documents GitHub flow (`main` + `feature/*`) as
  the current branch strategy, with gitflow described as the planned
  model once contributor count justifies it. PR checklist points to
  `pre-commit run --all-files` instead of enumerating ruff commands.
- WGS84 curvature-radius helpers now `float(...)`-cast their returns to
  satisfy strict mypy.
- `Layered1D.compute_impedance` return type narrowed from `Impedance`
  to `ScalarImpedance` (covariant return; unblocks `.Z_values` access
  in `CoastalCorrection2D`).

### Fixed
- 9 mypy errors flagged by CI (and newer numpy type stubs): missing
  `float()` casts in `geo.py`, wide return type in `layered_1d.py`,
  unbounded-TypeVar `# type: ignore` annotations in `uq/uncertain.py`,
  `np.ndarray` cast in `pipeline.py`, `import-untyped` on yaml.
- 12 empty `__init__.py` / `.gitkeep` files were missing terminal
  newlines (fixed by the new `end-of-file-fixer` pre-commit hook).
- `ruff-pre-commit` pin bumped from `v0.4.0` to `v0.16.0` to match the
  local dev env; the old pin didn't recognise `UP045` in `ruff.toml`.

## [0.1.0a0] - 2026-07-25

First alpha release. Base engine is pip-installable, imports cleanly in a
fresh virtualenv, ships with 100 passing tests, and reproduces two
published benchmarks (Horton 2012 Table VII and Boteler 1997 DSTL) at
sub-1 % relative error.

### Added
- **Sources**: `SyntheticSource` (Gaussian, step, sinusoid), plus
  `INTERMAGNETSource` (IAGA-2002) and `SuperMAGSource` (CSV) with
  XYZF/HDZF frame conversion and sentinel handling.
- **Earth**: `Layered1D` (Wait 1954 recursion, matches uniform half-space
  analytic at `rtol=1e-12`), model registry (`get_model("quebec_7layer")`
  etc.), `CoastalCorrection2D` (Boteler-Pirjola-style TE/TM interpolation
  → `TensorImpedance`).
- **Impedance**: full `Impedance` ABC + `ScalarImpedance` (with HDF5
  roundtrip) + `TensorImpedance` (2×2 tensor per frequency, HDF5, apply,
  reduces to ScalarImpedance in the anti-diagonal limit).
- **Network**: `PowerGridNetwork` with MATPOWER-GMD (`epri21.m`) loader
  handling the "row-position vs AC-bus" quirk; `PipelineNetwork` with
  DSTL equivalent-π discretisation.
- **Solver**: `NAMSolver` with delta-winding-safe active-subspace solve;
  `Solver.solve()` ABC signature accepts the `ConductorNetwork`.
- **Devices**: `TransformerModel` port of Mate 2021 top-oil + hot-spot
  (bilinear/Tustin discretisation, `ThermalParams`). `DeviceResponse`
  extended with `top_oil_C` / `hotspot_C` fields.
- **Geo**: WGS84 projection helpers (`meridian_radius_m`,
  `prime_vertical_radius_m`, `latlon_to_local_xy_wgs84_m`) — networks now
  use per-segment WGS84 line integrals matching Horton (2012) Appendix.
- **UQ**: `Uncertain[T]` generic + `propagate_uncertainty` MC.
- **I/O**: schema-versioned HDF5 reader/writer, MATPOWER-GMD parser,
  IAGA-2002 parser.
- **CLI**: `geopulse run|validate|info|earth list`.
- **Benchmarks**: Horton 2012 EPRI21 test case + `expected_gic.csv` from
  paper Table VII; passing test at `rtol=1e-2`.
- **Examples**: `01_first_gic.py` (Gaussian pulse smoke test),
  `04_pipeline_dstl.py` (DSTL vs analytic profile),
  `05_transformer_hotspot.py` (Mate 2021 hot-spot reproduction).
- **Packaging**: `py.typed` marker; wheel + sdist build clean via
  `python -m build`; installs in a fresh venv.
- **Docs**: Sphinx scaffold with logo + favicon.

### Deferred (stubs raise `NotImplementedYetError` with WP reference)
- `CableNetwork` (WP2), `RailwayNetwork` (WP4).
- `MNASolver` (WP3), `PySpiceSolver` (WP3).
- `RectifierModel`, `CathodicProtectionModel`, harmonics (WP3).
- `KernelImpedance` + `Unstructured3D` (WP3).
- `Structured2D` full FD MT solver (WP-future — `CoastalCorrection2D`
  is the pragmatic stand-in).
- `metrics/*` summary statistics (WP2/3/4).
- `viz/*` plotting helpers (WP1/2).

## [0.0.1] - 2026-07-24

### Added
- Initial scaffold.
- Repository layout: `src/geopulse/`, `tests/`, `examples/`, `benchmarks/`, `docs/`.
- Core constants (`MU_0`, `EPSILON_0`, `R_EARTH_M`, unit conversions).
- Type aliases (`FloatArray`, `ComplexArray`, `LatLon`).
- Exception hierarchy (`GeoPulseError`, `ConfigurationError`, `DataError`,
  `ShapeMismatchError`, `ConvergenceError`, `NotImplementedYetError`).
- Abstract base classes for `BFieldSource`, `EarthModel`, `ConductorNetwork`,
  `Solver`, `DeviceModel`.
- `Impedance` ABC with `ScalarImpedance` fully implemented; `TensorImpedance`
  and `KernelImpedance` stubs.
- `Uncertain[T]` generic wrapper and `propagate_uncertainty()` Monte Carlo helper.
- Schema-versioned HDF5 I/O.
- YAML config loader (dataclass-based, no pydantic).
- argparse-based CLI: `run`, `validate`, `info`, `earth list`.
- Tooling: `pyproject.toml`, `ruff.toml`, `mypy.ini`, `.pre-commit-config.yaml`.
- Conda environments (`environment.yml`, `environment-minimal.yml`).
- Apache-2.0 license, contributing guide, README.
