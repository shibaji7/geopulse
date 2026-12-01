# Errors and warnings

Every error GeoPulse raises derives from `geopulse.exceptions.GeoPulseError`,
so one `except` clause catches them all. Where a standard-library type
describes the problem as well, the GeoPulse class *also* derives from it, so
existing `except ValueError` or `except KeyError` code keeps working.

```text
GeoPulseError
 +- ConfigurationError                bad file, typo key, bad override or choice
 |   +- UnknownNameError (KeyError)       a name is not in a registry
 +- MissingParameterError (KeyError)  a parameter is still TBD
 +- DataError (ValueError)            malformed or missing input data
 |   +- ShapeMismatchError                array shapes do not match
 +- TopologyError                     the network is not a valid circuit
 +- ConvergenceError                  a numerical iteration did not converge
 +- OptionalDependencyError (ImportError)   an optional extra is missing
 +- NotImplementedYetError (NotImplementedError)   planned, not coded yet
GeoPulseWarning (UserWarning)
 +- AssumptionWarning                 a result rests on an assumed placeholder
```

## What raises what

| Error | Raised when | Typical fix |
|---|---|---|
| `ConfigurationError` | a configuration file is missing or unparseable; an option has an invalid value | fix the file or option named in the message |
| `UnknownNameError` | `get_model("typo")`: a name is not in its registry (the message lists the valid names) | use one of the listed names |
| `MissingParameterError` | a parameter whose value is `TBD` is used (it refuses to guess) | supply the value |
| `DataError` | input data is malformed, out of range, or has the wrong shape or units (`ShapeMismatchError` for array shapes) | fix the input named in the message |
| `TopologyError` | the NAM system is singular: a floating sub-network or no earth path | give every connected sub-network an earthing path |
| `ConvergenceError` | a numerical iteration failed; carries `.iterations` and `.residual` | loosen the tolerance or raise the iteration cap |
| `OptionalDependencyError` | a feature needs an extra that is not installed, e.g. the AC backend needs `pandapower` | `pip install 'geopulse[acpf]'` |
| `NotImplementedYetError` | the feature is on the roadmap but not coded yet; names its work package | see `geopulse.future` and the roadmap |

Errors carry an optional **hint**, shown on its own line:

```text
geopulse.exceptions.TopologyError: NAM linear system is singular: Singular matrix
  hint: check that every connected sub-network has at least one earthing path
```

:::{important}
**AC power-flow non-convergence is not an exception.** When the AC network
cannot be solved (a voltage collapse), `solve_coupled` returns a result with
`acpf.converged == False` and logs a `WARNING`. That outcome is the
physics a study is looking for, so a batch of storms keeps running.
`ConvergenceError` is reserved for numerical failures.
:::

## Catching them

```python
from geopulse.exceptions import GeoPulseError, MissingParameterError, OptionalDependencyError

try:
    result = run_study(...)
except OptionalDependencyError as exc:
    print(exc.extra)            # "acpf"
except GeoPulseError as exc:    # everything else GeoPulse raises
    print(exc, exc.hint)
```

All exceptions pickle correctly, so they survive `multiprocessing` and
Monte-Carlo workers.

## Warnings

`AssumptionWarning` marks a result that is valid but rests on an assumed
placeholder (for example an order-of-magnitude K-factor) rather than a
sourced value. It is a normal `UserWarning`, so the usual tools apply:

```python
import warnings
from geopulse.exceptions import AssumptionWarning

warnings.simplefilter("error", AssumptionWarning)    # make placeholders fatal
warnings.simplefilter("ignore", AssumptionWarning)   # or silence them
```

## Command-line exit codes

`geopulse` prints one line for a failed command (the traceback only with
`-vv`) and exits with a code that depends on the error class:

| Exit code | Meaning |
|---|---|
| 0 | success |
| 1 | any other `GeoPulseError` |
| 2 | `ConfigurationError`, `MissingParameterError`: fix your configuration |
| 3 | `DataError`, `TopologyError`: fix your data or network |
| 4 | `ConvergenceError` |
| 5 | `NotImplementedYetError` |
| 6 | `OptionalDependencyError`: install the named extra |

Anything that is not a `GeoPulseError` is a bug and is not caught: you get
the normal Python traceback.
