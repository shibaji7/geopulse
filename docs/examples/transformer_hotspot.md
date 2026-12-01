# Transformer hot-spot temperature under a triangular geomagnetic event

:::{warning}
**Alpha release: check before you use it.** GeoPulse is {term}`alpha software <alpha release>`: the equations, parameter values and results in these pages are not independently verified, some parameters are placeholders, and the models and API **will change in future versions**.
:::

**Question:** how hot does a transformer winding get when a slowly varying geoelectric field drives GIC through it for several hours?

**Input:** the Horton EPRI21 grid driven by a triangular eastward field (0 to 3.2 V/km and back to 0 over 7 hours, the field of Fig 4 of Mate et al. 2021, arXiv:2101.05042). At each time step the NAM problem is solved and the current through one transformer branch is fed to ``TransformerModel``, which returns top-oil and hot-spot temperature.

**Expect:** the shape of Fig 5 of Mate et al. (2021): the hot spot rises and falls with the current, and the top oil lags it. The script prints a peak current of about 214 A, a peak top-oil temperature of 54.7 C and a peak hot-spot temperature of 188.9 C. It makes no claim to match the absolute temperatures of the paper.

**Output:** three panels (field, current, temperatures), ``outputs/examples/transformer_hotspot.png``.

## Figure

![Transformer hot-spot temperature under a triangular geomagnetic event](../figures/ex_transformer_hotspot.png)

*The hot spot (dashed red) follows the current almost at once, while the top oil (solid blue) changes over hours. The peak hot-spot temperature, about 189 C, stays below the 280 C one-hour limit drawn for reference.*

## Run it

```bash
python examples/05_transformer_hotspot.py
```

It writes its figure under `outputs/examples/` (git-ignored); the copy shown above is the one
`scripts/make_doc_figures.py` commits to `docs/figures/`. [Source on GitHub](https://github.com/shibaji7/geopulse/blob/main/examples/05_transformer_hotspot.py).

## Full source

```{literalinclude} ../../examples/05_transformer_hotspot.py
:language: python
:linenos:
```
