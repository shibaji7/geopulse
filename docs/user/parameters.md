# Parameters and configuration

GeoPulse reads **TOML and nothing else**: no YAML, no JSON configuration. There
are three kinds of file, one format:

| Kind | Example | What it holds |
|---|---|---|
| **Parameters** | `config/defaults/*.toml` (shipped), your `my_params.toml` | numbers, each with a unit, a status and a source |
| **Pipeline spec** | `run.toml`, used by `geopulse run run.toml` | *what to run*: which source, Earth model, network and solver |
| **Data tables** | `devices/data/harmonic_injection.toml` | lookup curves |

## A parameter is a number with provenance

Every shipped parameter is a table `{ value, unit, status, source }`, so you can
always ask where a number came from, and the code **refuses to guess** a number
nobody knows.

| Status | Meaning | Behaviour |
|---|---|---|
| `sourced` | taken from a document; the source names it | used as is |
| `assumed` | an illustrative **physical** placeholder, to be replaced or swept | used, and flagged by the [publication policy](#publication-policy) |
| `unknown` | `"TBD"`: nobody has the value | asking for it raises `MissingParameterError` with the reason |
| `override` | changed by you: a bare value in your file, `--set`, or `overrides=` | used; never flagged; the old source is kept in the new one |
| `setting` | a numerical or behavioural knob with no physical claim: a tolerance, an iteration cap, a log level | used; never flagged |

```python
from geopulse.config import load_parameters

params = load_parameters("my_params.toml", overrides={"acpf.v_tol": 1e-4})
params.get("acpf", "v_tol")        # 0.0001
params.param("acpf", "v_tol")      # value, unit, status ('override'), source
params.counts()                    # {'sourced': 0, 'assumed': 5, ..., 'override': 1, 'setting': 7}
params.fingerprint()               # short hash of every key, value and status
```

## Layers

Three layers, last one wins:

```text
  shipped defaults  ->  your TOML file  ->  overrides  ->  validation
  config/defaults/      --params FILE       --set a.b=1
  (complete tables)     load_parameters()   overrides={}
```

| # | Layer | Where | Rules |
|---|---|---|---|
| 0 | shipped defaults | `geopulse/config/defaults/*.toml`, one file per topic | every entry is a complete `{value, unit, status, source}` table: nothing enters the package without provenance |
| 1 | your file | `--params my.toml`, `load_parameters("my.toml")`, or `parameters = "my.toml"` in a pipeline spec | a bare value becomes `override`; a key that does not exist is an error (a typo, not a new setting), with a "did you mean ...?" hint |
| 2 | overrides | `--set section.name=value`, `overrides={...}` | applied last; status `override` |
| - | validation | after the merge | ranges, allowed choices, log level |

The log level has its own, longer chain: flag, then `GEOPULSE_LOG_LEVEL`, then
`[logging].level`, then `WARNING` (see [Logging](logging.md)).

### Your parameter file

```toml
# my_params.toml: only what you change; everything else keeps its default

[acpf]
v_tol = 1e-4                        # a bare value: status "override"

[devices]
# a full table keeps your status and source, and may use another unit of the same kind
k_shell_form_Mvar_per_A = { value = 900.0, unit = "kvar/A", status = "sourced", source = "Kappenman 2010, table 3" }

[logging]
level = "INFO"
file  = "outputs/run.log"
```

The value above is stored as 0.9 Mvar/A: a unit of the same kind is converted, a
unit of another kind (`V` for a reactive-power coefficient) is an error naming
the parameter.

## Publication policy

The shipped K-factors and the harmonic table are **order-of-magnitude
placeholders**. They are ranked correctly but must be calibrated before a
published result. The parameter `policy.assumed` decides what happens when a
calculation reads an `assumed` value:

| `policy.assumed` | Effect |
|---|---|
| `"warn"` (default) | emits an `AssumptionWarning` naming the parameter and its source |
| `"error"` | raises `ConfigurationError` (exit code 2): for runs that feed a paper |
| `"ignore"` | silent |

```bash
geopulse params --status assumed                     # what is still a placeholder
geopulse run run.toml --set policy.assumed=error     # refuse to run on placeholders
```

Supplying your own value (in your file, with `--set`, or with `k_override`)
changes its status to `override`, and it is never flagged. A run under
`policy.assumed = "error"` therefore passes exactly when every placeholder has
been replaced, which makes it a checklist for a publication.

## Which numbers matter for GIC studies

| Parameter | Status | Why it matters |
|---|---|---|
| `devices.k_<core>_Mvar_per_A` | assumed | reactive absorption of a transformer under GIC, `dQ = K * |I_eff| * V_pu` |
| `devices.harmonic_table_path` | assumed | the harmonic currents injected by half-cycle saturation |
| `acpf.mode`, `acpf.max_iter`, `acpf.v_tol` | setting | how the AC coupling loop iterates and when it stops |
| `policy.assumed` | setting | the publication policy above |
| `logging.*` | setting | verbosity, log file, per-package levels |

### Calibrating the harmonic table

Do not edit the copy inside the installed package. Copy
`geopulse/devices/data/harmonic_injection.toml`, put your numbers in, and
point the parameter at it:

```toml
# my_harmonics.toml: one section per core type
[shell_form]
breakpoints_A = [0.0, 10.0, 40.0]     # starts at 0 A, strictly increasing
order_2_pct   = [0.0, 10.0, 40.0]     # one value per breakpoint, zero at 0 A, non-negative
order_3_pct   = [0.0,  1.0,  4.0]
```

```toml
# my_params.toml
[devices]
harmonic_table_path = "my_harmonics.toml"    # relative paths are read from the current directory
```

The table is validated when it is read (`geopulse.devices.transformer.validate_harmonic_table`);
a malformed one raises `DataError` naming the section and key.

## The pipeline spec

A pipeline spec says *what to run*. The numbers it uses are parameters; the spec
may point at a parameter file.

```toml
# run.toml
parameters = "my_params.toml"     # optional; relative to this file, not to the current directory

[source]
type = "synthetic"
waveform = "gaussian_pulse"
amplitude_nT = 500.0
duration_s = 3600.0
dt_s = 1.0

[earth]
type = "layered_1d"
model = "quebec_7layer"

[network]
type = "powergrid"
file = "benchmarks/horton2012/network.json"

[solver]
type = "lpm"

[output]
file = "results.hdf5"
format = "hdf5"
```

```bash
geopulse run run.toml -v
geopulse run run.toml --params other.toml --set acpf.v_tol=1e-4
```

TOML has no null: leave an optional key out instead of setting it to nothing.
The tables may also be nested under one `[geopulse]` table. An unknown key is an
error that lists the allowed ones.

:::{note}
**Migrating from YAML.** Earlier pre-releases read a YAML pipeline spec. YAML is
no longer supported and a `.yaml` or `.yml` path is rejected with a hint. The
conversion is mechanical: `type: synthetic` becomes `type = "synthetic"`, a
mapping becomes a `[table]`, and a `geopulse:` wrapper becomes `[geopulse]` or
disappears. `pyyaml` is no longer a dependency, so the core is four packages
(`numpy`, `scipy`, `matplotlib`, `h5py`).
:::

## Every parameter

Generated from `geopulse/config/defaults/*.toml` by `scripts/gen_param_table.py`
(a test fails if this table drifts from the code).

<!-- PARAMS:START -->
| key | value | unit | status | source |
|---|---|---|---|---|
| `acpf.mode` | single_pass |  | setting | single_pass: one flow of information GIC -> dQ -> AC solve -> load check, no feedback; iterated: cancel tripped-load Q and re-solve until the bus voltages settle, max_iter is reached, or the tripped-load set repeats (limit cycle) |
| `acpf.max_iter` | 20 |  | setting | cap on iterations in iterated mode; reaching it is reported in the result metadata and logged as a WARNING |
| `acpf.v_tol` | 0.001 | pu | setting | bus-voltage convergence tolerance of the iterated mode, as the largest change in any bus voltage between two iterations |
| `devices.k_three_limb_core_Mvar_per_A` | 0.3 | Mvar/A | assumed | placeholder reactive-absorption coefficient K of a three-limb core in dQ = K |I_eff| V_pu; order of magnitude only, ranked three-limb < five-limb < shell-form < single-phase bank. Calibrate against the GIC literature (Kappenman; Overbye and Shetye; NERC TPL-007 data) before publishing |
| `devices.k_five_limb_core_Mvar_per_A` | 0.6 | Mvar/A | assumed | placeholder reactive-absorption coefficient K of a five-limb core; order of magnitude only (see k_three_limb_core_Mvar_per_A) |
| `devices.k_shell_form_Mvar_per_A` | 0.8 | Mvar/A | assumed | placeholder reactive-absorption coefficient K of a shell-form core; order of magnitude only (see k_three_limb_core_Mvar_per_A) |
| `devices.k_single_phase_bank_Mvar_per_A` | 1.0 | Mvar/A | assumed | placeholder reactive-absorption coefficient K of a single-phase bank; order of magnitude only (see k_three_limb_core_Mvar_per_A) |
| `devices.harmonic_table_path` | builtin |  | assumed | harmonic-injection table of half-cycle saturation. builtin is the shipped devices/data/harmonic_injection.toml, an order-of-magnitude placeholder (even harmonics dominate odd, susceptibility rises with core type) that must be recalibrated before publishing; give the path of your own calibrated table in the same format to replace it (relative paths are read from the current directory) |
| `logging.level` | WARNING |  | setting | DEBUG, INFO, WARNING, ERROR or CRITICAL. WARNING shows only problems (an AC power flow that did not converge, a limit cycle, a table clamp); INFO adds one line per stage; DEBUG adds iteration detail. A command-line flag (-v, -vv, -q, --log-level) or configure_logging(level=...) wins over the GEOPULSE_LOG_LEVEL environment variable, which wins over this value |
| `logging.file` |  |  | setting | path of a log file that receives the same lines (appended); empty means console only |
| `logging.levels` |  |  | setting | per-package levels, comma separated, for example acpf=DEBUG,solver=INFO (a package under geopulse, or its full name geopulse.acpf); empty means every package uses the level above |
| `logging.format` | %(asctime)s %(levelname)-7s %(name)s: %(message)s |  | setting | the Python logging format string of the console and file lines |
| `policy.assumed` | warn |  | setting | warn (default): reading an assumed parameter emits an AssumptionWarning; error: it raises ConfigurationError, for runs that feed a publication; ignore: silent. A value you supply yourself has status override and is never flagged |
| `viz.theme` | scubas |  | setting | colour theme of geopulse.viz.style.apply_style: scubas (the house look: deep blue and golden yellow on white, light-grey grid) or tol (Paul Tol's colour-blind-safe palette, for papers) |
| `viz.preset` | docs |  | setting | venue preset applied after the theme (size, fonts, dpi, formats): docs, or a journal preset such as jgr_2col, nature_2col, ieee_2col, or none to leave sizes and fonts alone |
<!-- PARAMS:END -->
