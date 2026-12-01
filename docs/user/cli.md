# Command line

```bash
geopulse --help
geopulse <command> --help
```

| Command | What it does |
|---|---|
| `geopulse run RUN.toml` | execute the pipeline described by a [TOML spec](parameters.md#the-pipeline-spec) |
| `geopulse params` | list the parameters with value, unit, status and source, after layering your file and `--set` overrides |
| `geopulse validate DIR` | validate the current build against a benchmark directory |
| `geopulse info` | version, install location, Python, and which optional extras are installed |
| `geopulse earth list` | list the built-in 1-D Earth models |

## Flags

Every command takes the **logging flags**:

| Flag | Effect |
|---|---|
| `-v` | INFO: one line per stage |
| `-vv` | DEBUG: iteration detail; a failed command also prints its traceback |
| `-q` | errors only |
| `--log-level LEVEL` | explicit level; wins over `-v` and `-q` |
| `--log-file FILE` | also append the log lines to a file |

`run` and `params` also take the **parameter flags**:

| Flag | Effect |
|---|---|
| `--params FILE` | a parameter TOML merged over the shipped defaults |
| `--set SECTION.NAME=VALUE` | override one parameter; repeatable; the value is read as JSON, and anything else stays a string (`--set logging.level=DEBUG`) |

`geopulse params` additionally takes `--status {sourced,assumed,unknown,override,setting}`,
`--section NAME`, and `--format {table,md,json}`.

## Environment

| Variable | Effect |
|---|---|
| `GEOPULSE_LOG_LEVEL` | log level when no flag is given; beats the `[logging]` parameters (see [Logging](logging.md)) |

## Examples

```bash
geopulse params --status assumed                       # which placeholders are still in use
geopulse params --section acpf --format json           # machine-readable
geopulse run run.toml -v                               # one line per stage
geopulse run run.toml --params paper.toml --set policy.assumed=error
geopulse run run.toml -vv --log-file run.log           # DEBUG to console and file
```

## Exit codes

A failed command prints one line (the traceback only with `-vv`) and exits with a
code that depends on the error class; see [Errors and warnings](errors.md#command-line-exit-codes).

| Code | Meaning |
|---|---|
| 0 | success |
| 1 | any other GeoPulse error |
| 2 | configuration: a bad file, a typo key, a bad override, `policy.assumed = "error"` |
| 3 | data or network: bad input, a singular system |
| 4 | a numerical iteration did not converge |
| 5 | not implemented yet |
| 6 | an optional dependency is missing |
