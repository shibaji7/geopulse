# ADR 0001: one error hierarchy; raise, return, warn and log have separate jobs

**Status:** accepted (2026-12).

**Context.** Before this decision GeoPulse raised `DataError` for nearly everything (80 sites), a
bare `ValueError` or `KeyError` in a few places, reported a missing optional dependency as a
`DataError`, and had no way to say "this result rests on a placeholder". A user could not tell
"fix your input" from "install an extra" from "your network is degenerate", and the command line
had one exit code.

**Decision.**
- Every error derives from `GeoPulseError`. Where a standard type describes the problem, the
  GeoPulse class also derives from it (`DataError` is a `ValueError`, `OptionalDependencyError`
  an `ImportError`, `NotImplementedYetError` a `NotImplementedError`), so existing handlers keep working.
- Each class carries an `exit_code`; the command line maps an uncaught `GeoPulseError` to it.
- Errors carry an optional one-line `hint` on how to fix them, and name the setting, module or file.
- All errors pickle (Monte-Carlo and multiprocessing workers pickle exceptions); the base class
  rebuilds them without re-running `__init__`.
- The four mechanisms have separate jobs:

| Situation | Mechanism |
|---|---|
| no meaningful result is possible (bad input, missing parameter, singular network) | raise a `GeoPulseError` subclass |
| the failure *is* the physics (AC voltage collapse) | return the result with a flag, and `log.warning` |
| the result is valid but rests on a placeholder, or an API is deprecated | `warnings.warn(AssumptionWarning / DeprecationWarning)` |
| a diagnostic about the run | `log.warning` / `log.info` / `log.debug` |

- `log.error` is called only at the command-line boundary, once, just before exit. Library code
  never logs-and-raises (the same failure would be reported twice).

**Consequences.** `ConvergenceError` is reserved for numerical iterations; a singular NAM system is a
`TopologyError`. `ACPFResult.converged=False` stays a result (handoff spec section 7).

**Rejected.** A different exception class per call site (an unmanageable taxonomy); exit codes
derived from a lookup table in the CLI (they drift from the classes); logging every raise.
