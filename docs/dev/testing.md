# Testing

## The layers

| Layer | Where | What it guards |
|---|---|---|
| **Unit** | `tests/unit/test_<package>/`, mirroring `src/geopulse/` | one module's behaviour, including every error path |
| **Analytic** | inside the unit tests | an answer you can compute by hand: the two-node NAM circuit, the uniform half-space impedance, the closed-form DSTL |
| **Benchmark / integration** | `tests/integration/` (`tests/benchmarks/` for future timing tests) | the published numbers: Horton (2012) Table VII on the EPRI21 grid, the smoke chain from field to GIC |
| **Regression pins** | next to the code they protect | numbers that must not move silently: the K-factors, the harmonic table, the ACPF defaults |
| **Contract** | `test_future.py`, `test_smoke_imports.py`, `test_packaging.py` | structural promises: every stub raises `NotImplementedYetError`, every submodule imports, every data file ships in the wheel |
| **Docs** | `tests/unit/test_config/test_docs.py` | the generated parameter table matches the shipped defaults |

A new feature needs an analytic or published check, not only a "runs without error" test.

## Running them

```bash
pytest tests/ -m "not slow and not benchmark"          # what CI runs
pytest tests/unit/test_acpf -q                         # one package
pytest tests/ --cov=geopulse --cov-report=term-missing # coverage; the floor is 80 %
python -m pytest --doctest-modules src/geopulse/solver/nam.py   # the Examples in one module
```

Markers (`--strict-markers` is on): `slow`, `benchmark`, `integration`. Optional extras are skipped,
not failed, when absent: ACPF tests use `pytest.importorskip("pandapower")`.

## Conventions

* **Placeholders warn.** The shipped K-factors and harmonic table raise an `AssumptionWarning` by
  design; the test configuration ignores that one category (a comment says why), and the tests that
  are *about* the policy use `pytest.warns`, which overrides the filter.
* **Logging is asserted with `caplog`**, not by capturing stderr, except for the command line, where
  `capsys` is the point.
* **Global state is restored.** A fixture removes the handlers a test added to the `geopulse` logger;
  matplotlib tests run inside `rc_context`.
* **Regression pins are literals.** The harmonic-table test holds the old numbers in the test file, so
  editing the data file cannot make the test agree with itself.
* **A bug fix starts with a test that fails.** The `open_line` fix, for example, ships six tests that
  fail on the old solver.

## Coverage

The floor is 80 % across `src/geopulse`; most modules are above 90 %. `raise NotImplementedYetError`
lines are excluded, and `geopulse/future/*` is omitted, because a stub has nothing to cover. A module
leaves that list by graduating into its real package. Codecov also reports the coverage of each pull
request's changed lines.
