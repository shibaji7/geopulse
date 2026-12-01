# Horton benchmark: the EPRI21 test grid against published GIC

:::{warning}
**Alpha release: check before you use it.** GeoPulse is {term}`alpha software <alpha release>`: the equations, parameter values and results in these pages are not independently verified, some parameters are placeholders, and the models and API **will change in future versions**.
:::

**Question:** does GeoPulse reproduce the GIC that Horton et al. (2012) published for the EPRI21 test system, in a uniform 1 V/km field?

**Input:** the 21-bus, 8-substation EPRI21 network (MATPOWER-GMD file), a uniform 1 V/km field first northward and then eastward, and the NAM solver. The reference is Table VII, stored in ``benchmarks/horton2012/expected_gic.csv``.

**Expect:** agreement with Table VII within 1 % on every substation. Of the 12 non-zero entries, 11 agree to better than 0.5 %; the largest difference is 0.77 %, at Sub 4 northward (19.83 A against 19.98 A). The script prints the full comparison table.

**Output:** grouped bars of the two sets of values, ``outputs/examples/case_23_horton_benchmark.png``.

## Figure

![Horton benchmark: the EPRI21 test grid against published GIC](../figures/ex_horton_benchmark.png)

*For every substation the two bars, the published value and GeoPulse's, are almost the same height. The largest difference, 0.77 % at dc_sub4 northward, is too small to see at this scale.*

## Run it

```bash
python examples/case_studies/case_23_horton_benchmark.py
```

It writes its figure under `outputs/examples/` (git-ignored); the copy shown above is the one
`scripts/make_doc_figures.py` commits to `docs/figures/`. [Source on GitHub](https://github.com/shibaji7/geopulse/blob/main/examples/case_studies/case_23_horton_benchmark.py).

## Full source

```{literalinclude} ../../examples/case_studies/case_23_horton_benchmark.py
:language: python
:linenos:
```
