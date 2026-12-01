# Logging

GeoPulse reports what it does through Python's standard
[`logging`](https://docs.python.org/3/library/logging.html) module. **By
default it prints nothing**: the library never configures logging and never
touches the root logger, so importing it cannot change your application's
output. You choose how much to see, from the command line, an environment
variable, or Python.

## Levels

| Level | What you see |
|---|---|
| `DEBUG` | detail: per-iteration state of the AC-coupling loop, solver sizes and $|V_{th}|_{max}$, files read and written, pandapower convergence counts |
| `INFO` | one line per stage: a NAM solve (nodes, branches), a coupling run (mode, transformers, loads, iterations, outcome), a B-field source window, an HDF5 read or write |
| `WARNING` (default) | something is wrong with the *result*: the AC power flow did not converge, the tripped-load set repeated (limit cycle), `max_iter` was reached, a harmonic table lookup was clamped |
| `ERROR` | a run failed; the command line logs it once, just before exiting |
| `CRITICAL` | not used by the library; accepted so every standard name works |

:::{note}
A non-convergent AC power flow is a **physical result** (a voltage
collapse), not an exception. It is reported by `ACPFResult.converged ==
False` *and* a `WARNING`, so a batch run keeps going and the log shows
where the grid broke down.
:::

## Choosing the level

The first match wins:

1. a flag or argument: `-v` (INFO), `-vv` (DEBUG), `-q` (ERROR only),
   `--log-level LEVEL`; in Python `configure_logging(level="INFO")`;
2. the environment variable `GEOPULSE_LOG_LEVEL`;
3. `logging.level` of your [parameters](parameters.md): a `[logging]` table in
   the file given with `--params` (or named by a pipeline spec), or
   `--set logging.level=DEBUG`;
4. the default, `WARNING`.

```bash
geopulse run run.toml                      # warnings and errors only
geopulse run run.toml -v                   # one line per stage
geopulse run run.toml -vv --log-file run.log
GEOPULSE_LOG_LEVEL=DEBUG geopulse run run.toml
```

`--log-file` appends the same lines to a file in addition to the console.
`-vv` also prints the traceback when a run fails.

### In a parameter file

```toml
# my_params.toml
[logging]
level  = "INFO"
file   = "outputs/run.log"          # the same lines are appended here; empty means console only
levels = "acpf=DEBUG,solver=INFO"   # per-package levels; the others use `level`
format = "%(asctime)s %(levelname)-7s %(name)s: %(message)s"
```

```bash
geopulse run run.toml --params my_params.toml
```

## In Python

```python
import geopulse.log
from geopulse.config import load_parameters

geopulse.log.configure_logging(level="INFO")                  # console, stderr
geopulse.log.configure_logging(load_parameters("my_params.toml"))  # level, file, levels, format from TOML
geopulse.log.configure_logging(level="INFO", file="run.log")  # + a file
geopulse.log.configure_logging(level="WARNING", levels="acpf=DEBUG,solver=INFO")
geopulse.log.set_log_level("DEBUG", package="acpf")           # quick, per package
```

`configure_logging` is safe to call again (it replaces its own handlers, so
lines are never doubled) and leaves handlers you added yourself alone.

If you already configured `logging` in your application, skip GeoPulse's
helpers and attach your handlers to the `geopulse` logger (or to
`geopulse.acpf`, `geopulse.solver.nam`, and so on) yourself.

## Logger names

Every module logs through `logging.getLogger(__name__)`, so the loggers
mirror the package tree and per-package levels work with the short or the
full name:

| Logger | Says |
|---|---|
| `geopulse.solver.nam` | NAM solve size, $|V_{th}|_{max}$ |
| `geopulse.acpf.coupling` | coupling mode, iterations, outcome; per-iteration detail at DEBUG |
| `geopulse.acpf.pandapower_backend` | network size, convergence count, non-convergence |
| `geopulse.devices.transformer` | harmonic-table clamping |
| `geopulse.io.hdf5`, `.iaga2002`, `.matpower` | files read and written |
| `geopulse.sources.*` | the B-field window being loaded |
| `geopulse.cli` | the final error line of a failed command |

## Migrating from earlier versions

Earlier pre-releases used [loguru](https://github.com/Delgan/loguru) and
exposed `geopulse.logger`. That is gone: GeoPulse no longer depends on
loguru, and importing it no longer removes the handlers your own
application registered with loguru. The default level is now `WARNING`
(it was `INFO`); pass `-v` or set `GEOPULSE_LOG_LEVEL=INFO` for the old
behaviour.
