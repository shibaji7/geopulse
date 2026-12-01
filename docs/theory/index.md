# The model, chapter by chapter

:::{warning}
**Alpha release: check before you use it.** GeoPulse is {term}`alpha software <alpha release>`: the equations, parameter values and results in these pages are not independently verified, some parameters are placeholders, and the models and API **will change in future versions**.
:::

A guided tour of the physics and of the code that implements it, for a graduate student in physics or
electrical engineering. The chapters follow the pipeline from the magnetic field at the surface of the
Earth to the effect of a storm on an AC grid.

![The seven stages of the engine](../figures/pipeline_architecture.png)

*Each chapter covers one stage. The red stage, the AC power-flow coupling, is where GIC becomes grid impact.*

## Contents

| Chapter | What it covers | Status |
|---|---|---|
| [01 Magnetic-field sources](01_sources.md) | where B(t) comes from: magnetometers, synthetic pulses, IAGA-2002 | implemented; MHD output planned |
| [02 Earth models and surface impedance](02_earth_models.md) | layered conductivity, the Wait recursion, Z(ω) | 1-D and coast-effect 2-D implemented; finite-difference 2-D and 3-D planned |
| [03 The geoelectric field](03_efield.md) | the plane-wave relation between B and E | plane wave implemented; coast correction, convolution, non-uniform source planned |
| [04 Conductor networks](04_networks.md) | grids, pipelines and the Thevenin voltage V_th | grid, pipeline and railway implemented; cable planned |
| [05 The NAM solver](05_solver.md) | the nodal equation, validated against Horton (2012) | NAM and MNA (ideal voltage sources) implemented |
| [06 Devices](06_devices.md) | transformer heating, reactive absorption, harmonics, blockers | partly implemented |
| [07 AC power-flow coupling](07_acpf.md) | GIC to reactive power to voltage to load trips | implemented |
| [08 Uncertainty quantification](08_uq.md) | `Uncertain[T]` and Monte-Carlo propagation | core implemented; sampling engine planned |
| [09 Metrics and risk assessment](09_metrics.md) | summarising results for decisions | GIC statistics and THD implemented; return period, hot-spot proxy planned |

## Three ways to read this

| If you have | Read | You will get |
|---|---|---|
| 10 minutes | [07 AC power-flow coupling](07_acpf.md), then the limits box of [05](05_solver.md) | the end-to-end idea, and what you must not conclude |
| An afternoon | 01 to 07 in order | the physics, every equation, and where each one lives in the code |
| A specific question | the table above, the [glossary](../glossary.md), or the [API reference](../api.rst) | the chapter, the definition, or the function |

## Status words

Every chapter starts with a status line. **implemented**: code, tests and, where one exists, a published
check. **partly implemented**: some modules are real, others are not. **in review**: an open pull
request implements it, and the module is still a stub on `main`. **planned**: a documented stub in
`geopulse.future` that raises `NotImplementedYetError` and names its roadmap work package.

```{toctree}
:hidden:
:maxdepth: 1

01_sources
02_earth_models
03_efield
04_networks
05_solver
06_devices
07_acpf
08_uq
09_metrics
```
