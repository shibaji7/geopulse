```{image} logo.png
:alt: GeoPulse
:width: 320px
:align: center
```

# GeoPulse

**A single, modular engine for geomagnetically induced currents (GIC), induced voltages and their
effect on the AC grid, across grounded infrastructure: power grids, pipelines, submarine cables and
railways.**

:::{warning}
**Alpha release: check before you use it.** GeoPulse is {term}`alpha software <alpha release>`: the equations, parameter values and results in these pages are not independently verified, some parameters are placeholders, and the models and API **will change in future versions**. Pin your version.
:::

[![CI](https://github.com/shibaji7/geopulse/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/shibaji7/geopulse/actions/workflows/ci.yml)
[![PyPI](https://img.shields.io/pypi/v/geopulse.svg)](https://pypi.org/project/geopulse/)
[![Python](https://img.shields.io/pypi/pyversions/geopulse.svg)](https://pypi.org/project/geopulse/)
[![Coverage](https://codecov.io/gh/shibaji7/geopulse/branch/main/graph/badge.svg)](https://codecov.io/gh/shibaji7/geopulse)
[![License](https://img.shields.io/badge/license-Apache--2.0-blue.svg)](https://github.com/shibaji7/geopulse/blob/main/LICENSE)

[GitHub](https://github.com/shibaji7/geopulse) · [PyPI](https://pypi.org/project/geopulse/) ·
[Issues](https://github.com/shibaji7/geopulse/issues) ·
[Releases](https://github.com/shibaji7/geopulse/releases)

![The seven stages of the engine, the quantity each hands on, and the shared services](figures/pipeline_architecture.png)

*A storm's magnetic field becomes an Earth-surface electric field, then a voltage along every conductor,
then a current through every grounding point, then heat and reactive power in the transformers, and
finally voltages and load trips on the AC grid. Each stage is a package, and each package is a chapter.*

## What it gives you

* **A validated solver.** The nodal-admittance solver reproduces Horton et al. (2012) Table VII to
  better than 1 % on every substation of the EPRI21 test grid, and a pipeline against the closed-form
  result of Boteler (1997) ([worked examples](examples/index.md)).
* **From storm to grid impact.** GIC becomes reactive-power absorption and harmonics in each
  transformer, which feed an AC power flow and the trip logic of voltage- and harmonic-sensitive loads
  ([chapter 07](theory/07_acpf.md)).
* **Every number has a source.** Parameters are TOML tables with a unit, a status and a source; the
  placeholders are labelled, and a publication policy can refuse to run on them
  ([parameters](user/parameters.md)).
* **Uncertainty throughout.** Any value can be an `Uncertain`, and a deterministic one costs nothing.
* **Honest about its limits.** Every chapter ends with its assumptions, and every unfinished feature is
  a documented stub that raises a clear error instead of returning a wrong number.
* **Small and typed.** Four core dependencies (`numpy`, `scipy`, `matplotlib`, `h5py`); everything else
  is an optional extra. Fully typed, configuration is TOML only.

## Three ways to read this

| If you have | Read | You will get |
|---|---|---|
| 10 minutes | [Getting started](getting_started.md), then the [first worked example](examples/first_gic.md) | an install, one run, and a figure |
| An afternoon | the [theory chapters](theory/index.md) in order | the physics, every equation, and where each one lives in the code |
| A specific question | the table below | the page that answers it |

| Question | Page |
|---|---|
| How do I install it and run something? | [Getting started](getting_started.md) |
| What does each stage do, and with what equation? | [Theory](theory/index.md) |
| How do I change a number, or know which are placeholders? | [Parameters](user/parameters.md) |
| What do the errors, warnings and exit codes mean? | [Errors and warnings](user/errors.md) |
| How do I see what it is doing? | [Logging](user/logging.md) |
| Which command do I run? | [Command line](user/cli.md) |
| What is this term or symbol? | [Glossary](glossary.md) |
| Which function does what? | [API reference](api.rst) |
| Where did this equation or value come from? | [References](references.md) |
| How is it built, tested and checked? | [Developer guide](dev/index.md) |

## Module map

| Package | Role | Chapter | Status |
|---|---|---|---|
| `geopulse.sources` | magnetic-field input | [01](theory/01_sources.md) | implemented |
| `geopulse.earth` | conductivity models, surface impedance | [02](theory/02_earth_models.md) | 1-D and coast-effect 2-D |
| `geopulse.efield` | geoelectric field | [03](theory/03_efield.md) | plane wave |
| `geopulse.network` | grounded-conductor graphs | [04](theory/04_networks.md) | grid, pipeline, railway |
| `geopulse.solver` | circuit solution | [05](theory/05_solver.md) | NAM; MNA (ideal voltage sources) |
| `geopulse.devices` | transformers, harmonics, blockers | [06](theory/06_devices.md) | partly |
| `geopulse.acpf` | AC power-flow coupling | [07](theory/07_acpf.md) | implemented |
| `geopulse.uq` | uncertainty | [08](theory/08_uq.md) | core |
| `geopulse.metrics` | risk metrics | [09](theory/09_metrics.md) | GIC statistics, THD |
| `geopulse.config`, `log`, `exceptions`, `units` | parameters, logging, errors | [user guide](user/parameters.md) | implemented |
| `geopulse.future` | documented stubs for planned features | [API](api.rst) | planned |

## Citation

If you use GeoPulse in your research, please cite:

> Chakraborty, S., Shi, X., Hartinger, M., Boteler, D., et al. (in preparation). *GeoPulse: A unified
> engine for geomagnetically induced currents across grounded infrastructure*.

GeoPulse is Apache-2.0 licensed. The explicit patent grant is deliberate: it is meant for industry
partners as well as academics.

```{toctree}
:hidden:
:maxdepth: 2
:caption: Start here

getting_started
```

```{toctree}
:hidden:
:maxdepth: 2
:caption: The model

theory/index
examples/index
glossary
references
```

```{toctree}
:hidden:
:maxdepth: 1
:caption: User guide

user/parameters
user/cli
user/logging
user/errors
```

```{toctree}
:hidden:
:maxdepth: 2
:caption: Developer guide

dev/index
```

```{toctree}
:hidden:
:maxdepth: 2
:caption: Reference

api
```

```{toctree}
:hidden:
:maxdepth: 1
:caption: Project

contributing
changelog
```

* {ref}`genindex`
* {ref}`modindex`
* {ref}`search`
