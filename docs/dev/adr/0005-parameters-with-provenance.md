# ADR 0005: every parameter carries its provenance

**Status:** accepted (2026-12). Adopts the pattern of the sibling projects BOLTS and SQUITTER, with two additions.

**Context.** The reactive-absorption K-factors and the harmonic table are order-of-magnitude
placeholders that "must be recalibrated before any published result", but that sentence lived in a code
comment. Tolerances such as `max_iter=20` and `v_tol=1e-3` were defaults buried in signatures. A silent
guess looks like a result.

**Decision.**
- A parameter is a table `{value, unit, status, source}`. Shipped defaults must be complete tables, so
  nothing enters the package without provenance; a test checks every file.
- Statuses: `sourced`, `assumed`, `unknown` (`"TBD"`; using it raises `MissingParameterError` with the
  reason), `override`, and, **new here**, `setting`: a numerical or behavioural knob with no physical claim.
  `assumed` is reserved for physical placeholders, so a strict run is not drowned in tolerance warnings.
- Three layers, last wins: shipped defaults, your TOML file (a bare value becomes `override`; a key that
  does not exist is an error with a "did you mean" hint; a value may give its own unit of the same
  kind), then overrides (`--set`, `overrides=`). The merged set is validated.
- **Publication policy (new here).** `policy.assumed = warn | error | ignore`. Reading an `assumed`
  parameter emits an `AssumptionWarning` by default, or raises under `error` for runs that feed a paper.
  Supplying your own value makes it `override` and silences it, so a clean run under `error` proves every
  placeholder was replaced.
- Library functions take an optional `params`, falling back to a cached `default_parameters()`. There is no
  global mutable state; `with_overrides` returns a copy.
- A parameter set has a short `fingerprint` of every key, value and status, so a result can be traced to
  its inputs.
- Only numbers that already existed in the code were migrated: nothing was invented.

**Consequences.** The physics is unchanged (regression tests pin the K-factors, the ACPF defaults and the
harmonic table). `K_FACTOR_PLACEHOLDERS_MVAR_PER_A` remains as a read-only view of the TOML.

**Rejected.** Plain defaults in code (no trace of where a number came from); one flat dictionary (no unit
or status); flagging tolerances as placeholders (it would make the strict policy unusable).
