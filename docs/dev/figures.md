# Figures

Every figure in the documentation, the examples and the papers comes from one style, made of three
separate concerns that compose:

| Concern | Where | What it sets |
|---|---|---|
| **Theme** | `geopulse.viz.style.apply_style` | colours, grid, line weight, legend frame |
| **Venue** | `geopulse.viz.presets` | width, fonts, dpi and file formats of a journal, poster or slide |
| **Save** | `geopulse.viz.style.save` | writes PNG or PDF with the volatile metadata removed |

![The named colours of the house style](../figures/palette_swatch.png)

*The house palette. The first four colours start every cycle; the last four are muted,
colour-blind-safe additions for figures with more than four series.*

## Using it

```python
import matplotlib.pyplot as plt
from geopulse.viz.style import apply_style, panel_label, save

apply_style()                                  # the "scubas" theme and the "docs" preset
fig, (a, b) = plt.subplots(2, 1, sharex=True)
a.plot(t_min, bx_nT, label="Bx")
a.set_ylabel("Bx (nT)")
b.plot(t_min, ey_mVm, label="Ey")
b.set_ylabel("Ey (mV/m)")
b.set_xlabel("Time (minutes)")
panel_label(a, "(a)")
panel_label(b, "(b)")
save(fig, "outputs/first_gic.png")             # 150 dpi PNG, byte-identical when regenerated
```

For a paper, choose the colour-blind-safe theme and a journal preset:

```python
apply_style("tol", preset="jgr_2col")          # Paul Tol's palette, 183 mm, serif 8 pt
...
save(fig, "fig3", formats=("pdf", "png"))      # vector PDF for the journal, PNG as a fallback
```

`apply_style` reads its defaults from the parameters `viz.theme` and `viz.preset`, so a parameter
file or `--set viz.theme=tol` changes the look of a whole run. `style_context()` applies a style only
inside a `with` block.

## Themes

| Theme | Look | Use for |
|---|---|---|
| `scubas` (default) | white background, light-grey grid under the data, deep blue / red / golden yellow / grey, line width 2 | documentation, talks, funder material |
| `tol` | no grid, inward ticks on all four sides, Paul Tol's "vibrant" colours, line width 1.5 | journal figures |

Both cycle linestyles together with colours (solid, dashed, dash-dot, dotted), so a figure still reads
in greyscale and for colour-blind readers: colour is never the only cue.

## Venue presets

| Preset | Width | dpi | Fonts | Formats |
|---|---|---|---|---|
| `docs` | 203.2 mm | 150 | sans-serif 11 pt | PNG |
| `jgr_1col`, `jgr_2col`, `sw_1col`, `sw_2col` | 89 / 183 mm | 300 | serif 8 pt | PDF, PNG |
| `nature_1col`, `nature_2col` | 89 / 183 mm | 300 | sans-serif 7 pt | PDF, PNG, EPS |
| `ieee_1col`, `ieee_2col` | 88 / 181 mm | 300 | serif 8 pt | PDF, PNG |
| `preprint` | 170 mm | 200 | serif 10 pt | PDF |
| `agu_poster`, `presentation` | 254 mm | 150 | sans-serif 20 pt | PNG |

`apply_style(preset="none")` leaves sizes and fonts alone. `save_figure(fig, path, preset)` resizes a
finished figure to a preset's exact width and writes every format the venue requires.

## Conventions

* **Units in parentheses on every axis label**: `Time (minutes)`, `GIC (A)`, `Ey (mV/m)`.
* **Log scale** when the data span more than two decades.
* **Shared axes** (`sharex`, `sharey`) for panels that are aligned.
* **Bold `(a)`, `(b)` panel labels** with `panel_label`.
* **Golden yellow only for fills, highlights and markers with a dark edge.** On white it is a weak
  line colour; the theme puts it third in the cycle, behind deep blue and red.
* **Text at least 6 pt at final size**; `save_figure` warns about anything smaller.
* **Say what to look at** in the caption of every figure in these pages.

## Reproducible figures

`save` removes the matplotlib version from PNGs and the creation date and producer from PDFs, so
running a figure script twice produces identical bytes and git sees no change. A test checks it.

Identical bytes hold within one environment. A different matplotlib or FreeType version
rasterises text and lines slightly differently, so every PNG changes. Regenerate the committed
figures in the project's development environment (`geopulse-dev`, see [Tooling](tooling.md)), and
do not commit a figure diff that comes only from a different environment.

## The documentation figures

The documentation build never runs an experiment: it uses the committed PNGs in `docs/figures/`,
which `scripts/make_doc_figures.py` regenerates.

```bash
python scripts/make_doc_figures.py                 # all of them (or: make doc-figures)
python scripts/make_doc_figures.py --concept-only  # only the diagrams and curves drawn from code
python scripts/make_doc_figures.py --only kfactor_curves
```

| Figure | Made by | Shows |
|---|---|---|
| `pipeline_architecture` | `make_doc_figures.py` | the seven stages and what each hands on |
| `layered_earth_impedance` | `make_doc_figures.py`, from `geopulse.earth` | \|Z\| and phase of the two built-in Earth models |
| `kfactor_curves` | `make_doc_figures.py`, from `gic_to_reactive` | reactive absorption against GIC for the four core types |
| `harmonic_injection_curves` | `make_doc_figures.py`, from `saturation_harmonics` | injected harmonics against GIC |
| `acpf_coupling_loop` | `make_doc_figures.py` | the coupling loop of `solve_coupled` |
| `palette_swatch` | `make_doc_figures.py` | the colours above |
| `ex_*` | the example scripts, copied | the five worked examples |

The curves are drawn from the package itself, so they cannot drift from the code. Each committed PNG is
about 100 KB or less (the repository's hook allows 500 KB). The example scripts write to the git-ignored
`outputs/examples/`; only the curated copies are committed.
