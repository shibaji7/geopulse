# Pipeline DSTL: pipe-to-soil voltage along a buried pipeline

:::{warning}
**Alpha release: check before you use it.** GeoPulse is {term}`alpha software <alpha release>`: the equations, parameter values and results in these pages are not independently verified, some parameters are placeholders, and the models and API **will change in future versions**.
:::

**Question:** how large is the pipe-to-soil voltage along a 100 km buried steel pipeline in a uniform 1 V/km eastward electric field, and does the network solver agree with the closed-form distributed-source transmission-line (DSTL) solution?

**Input:** a pipeline of 40 equivalent-pi segments, solved with the NAM solver, and the analytic DSTL solution of Boteler (1997) overlaid on the same axes.

**Expect:** a profile that is antisymmetric about the midpoint, with its largest magnitude at the two ends, equal to (E/gamma) tanh(gamma L / 2). The script prints about 40.38 V analytic and 40.55 V from the network, a difference of 0.42 %. The script converts degrees to metres with a rounded 111 km per degree, which makes the pipe 100.46 km long; that accounts for almost all of the difference.

**Output:** ``outputs/examples/pipeline_dstl.png``.

## Figure

![Pipeline DSTL: pipe-to-soil voltage along a buried pipeline](../figures/ex_pipeline_dstl.png)

*The dots (the network solver) sit on the line (the closed-form solution) along the whole pipe. The voltage is largest at the two ends, about 40 V, and zero at the midpoint.*

## Run it

```bash
python examples/04_pipeline_dstl.py
```

It writes its figure under `outputs/examples/` (git-ignored); the copy shown above is the one
`scripts/make_doc_figures.py` commits to `docs/figures/`. [Source on GitHub](https://github.com/shibaji7/geopulse/blob/main/examples/04_pipeline_dstl.py).

## Full source

```{literalinclude} ../../examples/04_pipeline_dstl.py
:language: python
:linenos:
```
