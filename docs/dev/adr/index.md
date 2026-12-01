# Architecture decision records

Short records of decisions that shape the code, written when they were made, so a
contributor can see *why* before changing them. Each has a status, the context, the
decision, and what was rejected.

| ADR | Decision |
|---|---|
| [0001](0001-error-taxonomy.md) | one error hierarchy; raise, return, warn and log have separate jobs |
| [0002](0002-stubs-live-in-future.md) | a planned capability is a stub in `geopulse.future` that says so |
| [0003](0003-stdlib-logging.md) | standard `logging`, configured explicitly, never at import |
| [0004](0004-python-311.md) | Python 3.11 or newer |
| [0005](0005-parameters-with-provenance.md) | every parameter carries a unit, a status and a source; layered TOML; a publication policy |
| [0006](0006-toml-only.md) | TOML is the only configuration and data format |

```{toctree}
:hidden:
:maxdepth: 1

0001-error-taxonomy
0002-stubs-live-in-future
0003-stdlib-logging
0004-python-311
0005-parameters-with-provenance
0006-toml-only
```
