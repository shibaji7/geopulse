# Worked examples

:::{warning}
**Alpha release: check before you use it.** GeoPulse is {term}`alpha software <alpha release>`: the equations, parameter values and results in these pages are not independently verified, some parameters are placeholders, and the models and API **will change in future versions**.
:::

Runnable scripts, each with the question it answers, what goes in, what to expect, the figure it
makes, and the full source. Run them from the repository root; they need only the core
dependencies (the transformer and Horton examples read the benchmark data in `benchmarks/`).

```bash
python examples/01_first_gic.py
make example-docs        # rewrite these pages from the scripts' docstrings
make doc-figures         # regenerate the committed figures
```

| Example | What it shows |
|---|---|
| [First GIC: the whole chain in under 30 lines](first_gic.md) | It runs in under 30 lines. |
| [Pipeline DSTL: pipe-to-soil voltage along a buried pipeline](pipeline_dstl.md) | The numerical solver reproduces a closed-form result from Boteler (1997). |
| [Transformer hot-spot temperature under a triangular geomagnetic event](transformer_hotspot.md) | From an electric-field history to a winding temperature. |
| [Horton benchmark: the EPRI21 test grid against published GIC](horton_benchmark.md) | Agreement with a published benchmark to better than 1 % on every substation. |
| [Hydro-Quebec 1989: a storm-sized pulse on a proxy grid](hydro_quebec_1989.md) | The whole chain on the most famous GIC event, with the limits of the proxy stated. |

The repository holds 18 further case studies in `examples/case_studies/` (storms, pipelines, benchmarks
from Hydro-Quebec 1989 to Pulkkinen 2017). The
[case-study README](https://github.com/shibaji7/geopulse/blob/main/examples/case_studies/README.md) lists each with its status: four are
complete, fourteen are partial, and six more are blocked on features that are still planned.

```{toctree}
:hidden:
:maxdepth: 1

first_gic
pipeline_dstl
transformer_hotspot
horton_benchmark
hydro_quebec_1989
```
