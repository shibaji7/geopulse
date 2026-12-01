# ADR 0003: standard `logging`, configured explicitly, never at import

**Status:** accepted (2026-12). Supersedes the earlier use of loguru.

**Context.** `import geopulse` used to call loguru's `logger.remove()` and install its own sink. That
removes *every* loguru handler, including the ones the host application registered, and a library
that prints on import is a bad citizen. Only two modules logged, so most of a run was silent.

**Decision.**
- Every module logs through `logging.getLogger(__name__)`; the loggers form the tree `geopulse.*`.
  The package attaches a `NullHandler` to `geopulse` and never configures handlers or the root logger.
- Levels: DEBUG detail, INFO one line per stage, WARNING a suspect result, ERROR a failure (logged by
  the command line just before exit), CRITICAL unused.
- Configuration is explicit: `geopulse.log.configure_logging(params, level, file, levels, stream)`,
  which the command line calls. Precedence, first match wins: argument or flag, `GEOPULSE_LOG_LEVEL`,
  the parameter set's `logging.level`, then `WARNING`.
- Calls use lazy `%s` arguments, never f-strings, and expensive diagnostics sit behind `isEnabledFor`.
- The command line has `-v`, `-vv`, `-q`, `--log-level` and `--log-file`.

**Consequences.** loguru leaves the core dependencies; `geopulse.logger` is removed; the default level
becomes `WARNING` (it was `INFO`).

**Rejected.** Keeping loguru with `logger.disable("geopulse")` (a dependency the standard library
already covers, and a different mechanism from the sibling projects); `print` or a `verbose` flag
threaded through functions (no levels, no destinations); configuring logging at import.
