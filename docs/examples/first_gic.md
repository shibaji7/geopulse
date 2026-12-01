# First GIC: the whole chain in under 30 lines

:::{warning}
**Alpha release: check before you use it.** GeoPulse is {term}`alpha software <alpha release>`: the equations, parameter values and results in these pages are not independently verified, some parameters are placeholders, and the models and API **will change in future versions**.
:::

**Question:** given a synthetic magnetic disturbance and a 1-D Earth model, what geoelectric field does the plane-wave chain produce?

**Input:** a 500 nT Gaussian pulse (sigma 300 s, one hour at 1 Hz) and the built-in ``quebec_7layer`` Earth model. That model has five layers, not seven, and its values are flagged as unverified in ``geopulse.earth.library``.

**Expect:** a bipolar pulse of the eastward electric field, with lobes of about 0.3 mV/m (the smoke test accepts anything between 1e-4 and 1e2 mV/m, so no agreement with a published value is claimed).

**Output:** a two-panel plot, ``outputs/examples/first_gic.png``.

## Figure

![First GIC: the whole chain in under 30 lines](../figures/ex_first_gic.png)

*Top: the 500 nT pulse. Bottom: the eastward electric field it induces. The field is bipolar and changes sign near the peak of the pulse, because the Earth responds to how fast B changes.*

## Run it

```bash
python examples/01_first_gic.py
```

It writes its figure under `outputs/examples/` (git-ignored); the copy shown above is the one
`scripts/make_doc_figures.py` commits to `docs/figures/`. [Source on GitHub](https://github.com/shibaji7/geopulse/blob/main/examples/01_first_gic.py).

## Full source

```{literalinclude} ../../examples/01_first_gic.py
:language: python
:linenos:
```
