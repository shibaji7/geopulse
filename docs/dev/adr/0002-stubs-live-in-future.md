# ADR 0002: a planned capability is a stub in `geopulse.future` that says so

**Status:** accepted (2026-12). Adopts the pattern of the sibling projects BOLTS and SQUITTER.

**Context.** GeoPulse keeps planned work as modules that raise `NotImplementedYetError`, so the tree and
the documentation show the roadmap and a user gets a clear message instead of a silent wrong answer.
Mixed in with working code, those stubs made the real packages look more complete than they are.

**Decision.** A stub lives under `geopulse.future`, mirroring the package it will move to
(`geopulse.future.network.cable` becomes `geopulse.network.cable`). The real packages hold only
working code, and `geopulse.future` is the honest list of what is not there yet. Each stub keeps its
full docstring, signatures and `NotImplementedYetError(what, work_package)`. When a module is
implemented it graduates into its package; the old stub paths were never functional, so no aliases are kept.
A stub with an open implementing pull request stays where it is until that merges.

**Rejected.** Leaving planned work out of the tree (the roadmap and the code drift apart); half-implemented
defaults (they look like results); keeping stubs in place with a naming convention (not discoverable).
