#!/usr/bin/env python
"""Write one documentation page per worked example into ``docs/examples/`` (``make example-docs``).

Each page has the example's question, input and expectation (taken from its docstring),
its figure, the command to run it, and the full source included with ``literalinclude`` so it
cannot drift from the script. The figures themselves are produced by
``scripts/make_doc_figures.py``; this script only writes Markdown.
"""

from __future__ import annotations

import argparse
import ast
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DOCS = ROOT / "docs" / "examples"
REPO = "https://github.com/shibaji7/geopulse/blob/main"
LABELS = ("Question", "Input", "Expect", "Output", "Caveat", "Reference")

#: (script, page name, figure name, what to look at in the figure, what it shows for funders)
EXAMPLES = [
    (
        "examples/01_first_gic.py",
        "first_gic",
        "ex_first_gic",
        "Top: the 500 nT pulse. Bottom: the eastward electric field it induces. The field is bipolar and "
        "changes sign near the peak of the pulse, because the Earth responds to how fast B changes.",
        "It runs in under 30 lines.",
    ),
    (
        "examples/04_pipeline_dstl.py",
        "pipeline_dstl",
        "ex_pipeline_dstl",
        "The dots (the network solver) sit on the line (the closed-form solution) along the whole pipe. "
        "The voltage is largest at the two ends, about 40 V, and zero at the midpoint.",
        "The numerical solver reproduces a closed-form result from Boteler (1997).",
    ),
    (
        "examples/05_transformer_hotspot.py",
        "transformer_hotspot",
        "ex_transformer_hotspot",
        "The hot spot (dashed red) follows the current almost at once, while the top oil (solid blue) "
        "changes over hours. The peak hot-spot temperature, about 189 C, stays below the 280 C "
        "one-hour limit drawn for reference.",
        "From an electric-field history to a winding temperature.",
    ),
    (
        "examples/case_studies/case_23_horton_benchmark.py",
        "horton_benchmark",
        "ex_horton_benchmark",
        "For every substation the two bars, the published value and GeoPulse's, are almost the same height. "
        "The largest difference, 0.77 % at dc_sub4 northward, is too small to see at this scale.",
        "Agreement with a published benchmark to better than 1 % on every substation.",
    ),
    (
        "examples/case_studies/case_01_hydro_quebec_1989.py",
        "hydro_quebec_1989",
        "ex_hydro_quebec_1989",
        "Top: the 2000 nT pulse. Middle: the electric field, which reaches about 0.5 mV/m with both signs. "
        "Bottom: GIC at each substation of the proxy grid at the storm peak; dc_sub5 carries the most, "
        "and dc_sub1 and dc_sub7 carry none.",
        "The whole chain on the most famous GIC event, with the limits of the proxy stated.",
    ),
]

BANNER = (
    ":::{warning}\n"
    "**Alpha release: check before you use it.** GeoPulse is {term}`alpha software <alpha release>`: "
    "the equations, parameter values and results in these pages are not independently verified, some "
    "parameters are placeholders, and the models and API **will change in future versions**.\n"
    ":::\n"
)


def split_doc(doc: str) -> tuple[str, str]:
    """Return the title (first line, no final period) and the labelled paragraphs, labels in bold."""
    title, _, rest = doc.strip().partition("\n")
    paragraphs = [
        re.sub(r"\s*\n\s*", " ", p.strip()) for p in rest.strip().split("\n\n") if p.strip()
    ]
    out = []
    for p in paragraphs:
        m = re.match(rf"({'|'.join(LABELS)}):\s*(.*)", p, flags=re.S)
        if m:  # only the labelled paragraphs: any older free-form header stays in the script
            out.append(f"**{m.group(1)}:** {m.group(2)}")
    return title.strip().rstrip("."), "\n\n".join(out)


def page(script: str, name: str, figure: str, caption: str) -> str:
    """Return the Markdown of one example page."""
    doc = ast.get_docstring(ast.parse((ROOT / script).read_text(encoding="utf-8"))) or ""
    title, body = split_doc(doc)
    depth = "../" * 2
    return f"""# {title}

{BANNER}
{body}

## Figure

![{title}](../figures/{figure}.png)

*{caption}*

## Run it

```bash
python {script}
```

It writes its figure under `outputs/examples/` (git-ignored); the copy shown above is the one
`scripts/make_doc_figures.py` commits to `docs/figures/`. [Source on GitHub]({REPO}/{script}).

## Full source

```{{literalinclude}} {depth}{script}
:language: python
:linenos:
```
"""


def index() -> str:
    """Return the Markdown of the examples index page."""
    rows = "\n".join(
        f"| [{split_doc(ast.get_docstring(ast.parse((ROOT / s).read_text(encoding='utf-8'))) or '')[0]}]({n}.md) | {why} |"
        for s, n, _f, _c, why in EXAMPLES
    )
    return f"""# Worked examples

{BANNER}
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
{rows}

The repository holds 18 further case studies in `examples/case_studies/` (storms, pipelines, benchmarks
from Hydro-Quebec 1989 to Pulkkinen 2017). The
[case-study README]({REPO}/examples/case_studies/README.md) lists each with its status: four are
complete, fourteen are partial, and six more are blocked on features that are still planned.

```{{toctree}}
:hidden:
:maxdepth: 1

{chr(10).join(n for _s, n, *_ in EXAMPLES)}
```
"""


def main(argv: list[str] | None = None) -> int:
    """Write the pages; with ``--check`` only report whether they are up to date."""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--check", action="store_true", help="do not write; exit 1 if out of date")
    args = parser.parse_args(argv)
    outputs = {DOCS / "index.md": index()}
    for script, name, figure, caption, _why in EXAMPLES:
        outputs[DOCS / f"{name}.md"] = page(script, name, figure, caption)
    stale = [
        p for p, text in outputs.items() if not p.exists() or p.read_text(encoding="utf-8") != text
    ]
    if args.check:
        for p in stale:
            print(f"out of date: {p.relative_to(ROOT)}")
        return 1 if stale else 0
    DOCS.mkdir(parents=True, exist_ok=True)
    for p, text in outputs.items():
        p.write_text(text, encoding="utf-8")
        print("wrote", p.relative_to(ROOT))
    return 0


if __name__ == "__main__":
    sys.exit(main())
