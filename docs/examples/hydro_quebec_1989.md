# Hydro-Quebec 1989: a storm-sized pulse on a proxy grid

:::{warning}
**Alpha release: check before you use it.** GeoPulse is {term}`alpha software <alpha release>`: the equations, parameter values and results in these pages are not independently verified, some parameters are placeholders, and the models and API **will change in future versions**.
:::

**Question:** what electric field, GIC and transformer heating does a 1989-like magnetic disturbance produce over the Quebec shield?

**Input:** a scaled pulse of about 2000 nT over about 15 minutes, a Quebec-region 1-D Earth model, and the Horton EPRI21 grid used as a topology proxy, because the real Hydro-Quebec grid is not distributed. The ``quebec_7layer`` model has five layers and unverified values.

**Expect:** a peak eastward field of about 0.49 mV/m, a peak substation GIC of about 138 A on the proxy grid (at dc_sub5), a top-oil peak of 47.0 C and a hot-spot peak of 56.5 C. These are numbers for a proxy grid and a stand-in Earth model: they are not a reproduction of the 220 A measured at Radisson in 1989, and no agreement with it is claimed.

**Output:** ``outputs/examples/case_01_hydro_quebec_1989.png``.

## Figure

![Hydro-Quebec 1989: a storm-sized pulse on a proxy grid](../figures/ex_hydro_quebec_1989.png)

*Top: the 2000 nT pulse. Middle: the electric field, which reaches about 0.5 mV/m with both signs. Bottom: GIC at each substation of the proxy grid at the storm peak; dc_sub5 carries the most, and dc_sub1 and dc_sub7 carry none.*

## Run it

```bash
python examples/case_studies/case_01_hydro_quebec_1989.py
```

It writes its figure under `outputs/examples/` (git-ignored); the copy shown above is the one
`scripts/make_doc_figures.py` commits to `docs/figures/`. [Source on GitHub](https://github.com/shibaji7/geopulse/blob/main/examples/case_studies/case_01_hydro_quebec_1989.py).

## Full source

```{literalinclude} ../../examples/case_studies/case_01_hydro_quebec_1989.py
:language: python
:linenos:
```
