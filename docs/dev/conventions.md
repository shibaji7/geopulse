# Conventions

The rules the code follows, and why. Most are enforced by a tool (see [Tooling](tooling.md)); the
rest are enforced by review. The decision records ([ADRs](adr/index.md)) give the reasoning behind
the big ones.

## Units and names

* **SI everywhere.** Convert nT to T and km to m once, at the loader boundary.
* **The unit is in the name.** `thickness_m`, `conductivity_Sm`, `amplitude_nT`, `k_shell_form_Mvar_per_A`.
  Never a bare `sigma` or `thickness`. Physics symbols and unit suffixes are why some of the `N`
  naming rules are switched off.
* **Frozen dataclasses** for data containers (`BFieldTimeSeries`, `Node`, `Branch`, `SolverResult`).
* `pathlib.Path`, not `os.path`; `np.random.default_rng(seed)`, not `np.random.rand()`.

## Code

* `from __future__ import annotations` at the top of every file, and `__all__` in every module.
* NumPy-style docstrings on every public name: Parameters, Returns, Raises, Notes (with the equation
  and its citation), Examples. Cite the source (Author, Year) in every physics docstring.
* No bare `except:`; catch the specific exception and chain with `raise ... from exc`.
* Complexity is capped at 10 per function. A function that is legitimately linear and long carries a
  `# noqa: C901 — reason` on its `def` line; the reason is required.
* Do not repeat yourself: a block of 15 or more identical lines in two places fails the
  duplicate-code check. Extract a helper.

## Errors, warnings and logs: four mechanisms, four jobs

| Situation | Mechanism |
|---|---|
| no meaningful result is possible (bad input, missing parameter, singular network) | raise a [`GeoPulseError`](../user/errors.md) subclass, naming the setting or module, with a `hint` |
| the failure *is* the physics (an AC voltage collapse) | return the result with a flag, and `log.warning` |
| the result is valid but rests on a placeholder, or an API is deprecated | `warnings.warn(AssumptionWarning / DeprecationWarning, stacklevel=2)` |
| a diagnostic about the run | `log.warning` / `log.info` / `log.debug` |

Choose the most specific class (`TopologyError`, not `DataError`, for a floating sub-network). The
GeoPulse classes also derive from the matching builtin, so callers can catch either.
`log.error` appears only at the command-line boundary; library code never logs and raises the same
failure (it would be reported twice). See [ADR 0001](adr/0001-error-taxonomy.md).

## Logging

```python
import logging

log = logging.getLogger(__name__)          # the tree is geopulse.solver.nam, geopulse.acpf.coupling, ...

log.info("solving %d nodes, %d branches", n_nodes, n_branches)   # lazy %s arguments, never an f-string
if log.isEnabledFor(logging.DEBUG):                              # guard anything expensive
    log.debug("condition number %.3g", np.linalg.cond(y))
```

Never configure logging in library code, never touch the root logger, never `print`. See
[ADR 0003](adr/0003-stdlib-logging.md) and the [user guide](../user/logging.md).

## Parameters

A number that a calculation reads and that someone could argue about is a **parameter**: a TOML
table `{ value, unit, status, source }` in `src/geopulse/config/defaults/`. Rules:

* Migrate only numbers that already exist; never invent one to fill a table.
* Use status `assumed` only for a *physical* placeholder, and `setting` for a tolerance or a switch.
* Functions take an optional `params: ParameterSet | None` and fall back to `default_parameters()`.
  Read a value with `params.get(section, name)` so the publication policy applies.
* A change to a default value needs a changelog line, because the fingerprint of every result changes.

See [ADR 0005](adr/0005-parameters-with-provenance.md) and the [parameters guide](../user/parameters.md).

## TOML only

Everything GeoPulse reads for configuration or data is TOML, parsed with `tomllib`. No YAML, no new
parser dependency; machine output is JSON or Markdown. See [ADR 0006](adr/0006-toml-only.md).

## Stubs

A planned feature is a module that raises `NotImplementedYetError(what, work_package)` under
`geopulse.future`, mirroring the path it will move to. It keeps its full docstring and signature, so
the roadmap is visible in the API reference. It graduates into the real package when implemented.
See [ADR 0002](adr/0002-stubs-live-in-future.md).

## Commits and pull requests

* [Conventional Commits](https://www.conventionalcommits.org/): `feat`, `fix`, `docs`, `style`,
  `refactor`, `perf`, `test`, `build`, `ci`, `chore`, `revert`. The **title is at most 80 characters**,
  contains none of `wip`, `tmp`, `temp`, `todo`, and every non-merge commit on the branch is checked.
* The repository squash-merges, so the pull-request title becomes the commit on `main`.
* Add a line under `[Unreleased]` in `CHANGELOG.md`.

## Figures

One style, composed from a theme and a venue preset; see [Figures](figures.md).
