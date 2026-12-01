#!/usr/bin/env python
"""Regenerate the figures the documentation uses into ``docs/figures/`` (``make doc-figures``).

Two kinds of figure, both reproducible:

* **Example figures** (``ex_*.png``): the chosen example scripts are run headless
  and their output is copied under a stable name.
* **Concept figures**: drawn here from the package itself (real impedances, real
  K-factor and harmonic curves), in the house style of ``geopulse.viz.style``.

The docs build never runs an experiment; it only uses the committed PNGs. Running
this script twice in a row leaves ``git status`` clean, because ``save`` strips
the volatile PNG metadata.
"""

from __future__ import annotations

import argparse
import os
import runpy
import shutil
from collections.abc import Callable
from pathlib import Path

os.environ.setdefault("MPLBACKEND", "Agg")  # headless; set before matplotlib is imported

import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
from matplotlib.axes import Axes  # noqa: E402
from matplotlib.figure import Figure  # noqa: E402
from matplotlib.patches import FancyArrowPatch, FancyBboxPatch  # noqa: E402

from geopulse.config import load_parameters  # noqa: E402
from geopulse.devices.transformer import (  # noqa: E402
    CoreType,
    gic_to_reactive,
    saturation_harmonics,
)
from geopulse.earth.library import get_model  # noqa: E402
from geopulse.viz.style import PALETTE, apply_style, save  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
FIG = ROOT / "docs" / "figures"
OUTPUTS = ROOT / "outputs" / "examples"

#: (example script, file it writes under outputs/examples/, name used in the docs)
EXAMPLES = [
    ("examples/01_first_gic.py", "first_gic.png", "ex_first_gic.png"),
    ("examples/04_pipeline_dstl.py", "pipeline_dstl.png", "ex_pipeline_dstl.png"),
    ("examples/05_transformer_hotspot.py", "transformer_hotspot.png", "ex_transformer_hotspot.png"),
    (
        "examples/case_studies/case_23_horton_benchmark.py",
        "case_23_horton_benchmark.png",
        "ex_horton_benchmark.png",
    ),
    (
        "examples/case_studies/case_01_hydro_quebec_1989.py",
        "case_01_hydro_quebec_1989.png",
        "ex_hydro_quebec_1989.png",
    ),
]

_CORES = [
    (CoreType.THREE_LIMB_CORE, "three-limb"),
    (CoreType.FIVE_LIMB_CORE, "five-limb"),
    (CoreType.SHELL_FORM, "shell-form"),
    (CoreType.SINGLE_PHASE_BANK, "single-phase bank"),
]
# The curves shown are the shipped placeholders; the policy would warn about every call.
_QUIET = load_parameters(overrides={"policy.assumed": "ignore"})


def _box(
    ax: Axes,
    xy: tuple[float, float],
    w: float,
    h: float,
    text: str,
    face: str,
    edge: str | None = None,
    fontsize: float = 9,
    weight: str = "normal",
    color: str = "white",
) -> None:
    """Draw a rounded box with centred text."""
    ax.add_patch(
        FancyBboxPatch(
            xy,
            w,
            h,
            boxstyle="round,pad=0.02,rounding_size=0.06",
            facecolor=face,
            edgecolor=edge or face,
            linewidth=1.2,
        )
    )
    ax.text(
        xy[0] + w / 2,
        xy[1] + h / 2,
        text,
        ha="center",
        va="center",
        fontsize=fontsize,
        color=color,
        fontweight=weight,
        linespacing=1.35,
    )


def _arrow(
    ax: Axes,
    a: tuple[float, float],
    b: tuple[float, float],
    color: str | None = None,
    style: str = "-|>",
    rad: float = 0.0,
    lw: float = 1.6,
    ls: str = "-",
) -> None:
    """Draw an arrow from point ``a`` to point ``b``."""
    ax.add_patch(
        FancyArrowPatch(
            a,
            b,
            arrowstyle=style,
            mutation_scale=13,
            color=color or PALETTE["accent_grey"],
            linewidth=lw,
            linestyle=ls,
            connectionstyle=f"arc3,rad={rad}",
        )
    )


def _canvas(width: float, height: float, w_in: float = 9.0) -> tuple[Figure, Axes]:
    """Return a figure and an axes with a plain 0..width, 0..height coordinate system."""
    fig, ax = plt.subplots(figsize=(w_in, w_in * height / width))
    ax.set_xlim(0, width)
    ax.set_ylim(0, height)
    ax.set_aspect("equal")
    ax.axis("off")
    ax.grid(False)
    return fig, ax


def pipeline_architecture() -> Figure:
    """Draw the seven stages of the engine, the quantity each one hands on, and the shared services."""
    fig, ax = _canvas(18.0, 4.8, 11.0)
    stages = [
        ("sources", "B(t)", "magnetometers,\nsynthetic"),
        ("earth", "Z(ω)", "layered 1-D,\n2-D tensor"),
        ("efield", "E(r, t)", "plane wave"),
        ("network", "V_th = ∫E·dℓ", "grid, pipeline,\ncable, rail"),
        ("solver", "I_gic", "NAM (= LPm)"),
        ("devices", "ΔQ, THD, T", "transformer,\nharmonics"),
        ("acpf", "V_bus, trips", "AC power flow\ncoupling"),
    ]
    face = [PALETTE["deep_blue"]] * 6 + [PALETTE["accent_red"]]
    w, gap, left = 2.15, 0.42, 0.3
    for i, (pkg, qty, sub) in enumerate(stages):
        x = left + i * (w + gap)
        _box(ax, (x, 2.0), w, 1.9, "", face[i])
        ax.text(
            x + w / 2,
            3.45,
            pkg,
            ha="center",
            va="center",
            fontsize=11,
            color="white",
            fontweight="bold",
        )
        ax.text(
            x + w / 2,
            2.7,
            sub,
            ha="center",
            va="center",
            fontsize=9,
            color="white",
            linespacing=1.35,
        )
        ax.text(x + w / 2, 4.3, qty, ha="center", va="center", fontsize=10.5, fontweight="bold")
        if i < len(stages) - 1:
            _arrow(ax, (x + w + 0.04, 2.95), (x + w + gap - 0.04, 2.95))
    right = left + len(stages) * (w + gap) - gap
    ax.text(left, 4.62, "geopulse.", fontsize=9, color=PALETTE["accent_grey"], va="center")
    _box(
        ax,
        (left, 0.95),
        right - left,
        0.7,
        "geopulse.uq: every stage carries uncertainty through Uncertain[T]",
        PALETTE["light_grey"],
        edge=PALETTE["accent_grey"],
        color="black",
        fontsize=9.5,
    )
    _box(
        ax,
        (left, 0.05),
        right - left,
        0.7,
        "config (layered TOML parameters)  ·  log  ·  exceptions  ·  io (HDF5, IAGA-2002, MATPOWER)",
        PALETTE["light_grey"],
        edge=PALETTE["accent_grey"],
        color="black",
        fontsize=9.5,
    )
    return fig


def layered_earth_impedance() -> Figure:
    """|Z| and phase of the two built-in Earth models against frequency."""
    f = np.logspace(-4, 0, 200)
    fig, (a1, a2) = plt.subplots(2, 1, sharex=True, figsize=(8, 5.6))
    for name, label in (
        ("quebec_7layer", "quebec_7layer (5 layers; values not yet verified)"),
        ("uniform_100", "uniform_100 (100 Ω·m half-space)"),
    ):
        z = get_model(name).compute_impedance(f).Z_values
        a1.loglog(f, np.abs(z), label=label)
        a2.semilogx(f, np.degrees(np.angle(z)), label=label)
    a1.set_ylabel("|Z| (Ω)")
    a2.set_ylabel("phase of Z (degrees)")
    a2.set_xlabel("Frequency (Hz)")
    a1.legend(loc="upper left")
    fig.tight_layout()
    return fig


def kfactor_curves() -> Figure:
    """Reactive absorption ΔQ against effective per-phase GIC for the four core types."""
    i = np.linspace(0.0, 60.0, 61)
    fig, ax = plt.subplots(figsize=(8, 4.8))
    for core, label in _CORES:
        dq = [float(gic_to_reactive(x, core, params=_QUIET).nominal) for x in i]
        ax.plot(i, dq, label=label)
    ax.axvspan(30.0, 60.0, color=PALETTE["golden_yellow"], alpha=0.18, lw=0)
    ax.text(45.0, 3.0, "linear model degrades\n(deep saturation)", ha="center", fontsize=9)
    ax.set_xlabel("Effective per-phase GIC |I_eff| (A)")
    ax.set_ylabel("Reactive absorption ΔQ (MVAr)")
    ax.set_xlim(0, 60)
    ax.set_ylim(bottom=0)
    ax.set_title("ΔQ = K · |I_eff| · V_pu, with the placeholder K-factors", fontsize=11)
    ax.legend(loc="upper left", title="core type")
    fig.tight_layout()
    return fig


def harmonic_injection_curves() -> Figure:
    """Injected harmonic current (% of fundamental) against GIC, one panel per core type."""
    i = np.linspace(0.0, 60.0, 121)
    fig, axes = plt.subplots(2, 2, sharex=True, sharey=True, figsize=(9, 6))
    for ax, (core, label) in zip(axes.flat, _CORES, strict=True):
        rows = np.array([saturation_harmonics(x, core, max_order=5, params=_QUIET) for x in i])
        for order in range(2, 6):
            ax.plot(i, rows[:, order - 1], label=f"order {order}")
        ax.axvline(50.0, color=PALETTE["accent_grey"], lw=1.0, ls=":")
        ax.set_title(label, fontsize=11)
    axes[0, 0].legend(loc="upper left")
    for ax in axes[1]:
        ax.set_xlabel("Effective per-phase GIC (A)")
    fig.supylabel("Harmonic current (% of fundamental)")
    axes[0, 1].text(51.0, 19.0, "end of table", rotation=90, va="top", fontsize=8)
    fig.tight_layout()
    return fig


def acpf_coupling_loop() -> Figure:
    """Draw the GIC to AC-grid coupling loop of ``solve_coupled``, with the iterated feedback."""
    fig, ax = _canvas(15.2, 6.4, 10.0)
    blue, red, grey = PALETTE["deep_blue"], PALETTE["accent_red"], PALETTE["accent_grey"]
    _box(ax, (0.2, 2.6), 2.5, 1.8, "neutral GIC\n(NAM solve)\nI_neutral (A)", blue)
    _box(ax, (3.5, 4.1), 3.0, 1.5, "gic_to_reactive\nΔQ_bus = K |I_eff| V_pu\n(MVAr)", blue)
    _box(ax, (3.5, 0.8), 3.0, 1.5, "saturation_harmonics\nharmonic % → RSS THD\nper bus", blue)
    _box(ax, (7.4, 4.1), 3.0, 1.5, "ACPFBackend.solve\n(pandapower)\nV_bus, angles", red)
    _box(ax, (10.9, 2.6), 2.9, 1.8, "TripCapableLoad\n.evaluate\nV and THD trips", blue)
    for a, b in [
        ((2.75, 3.9), (3.45, 4.7)),
        ((2.75, 3.1), (3.45, 1.6)),
        ((6.55, 4.85), (7.35, 4.85)),
        ((10.45, 4.5), (11.5, 4.45)),
        ((6.55, 1.55), (11.1, 2.65)),
    ]:
        _arrow(ax, a, b)
    # the iterated mode feeds the Q of tripped loads back into the AC solve
    _arrow(ax, (12.3, 4.5), (9.4, 5.65), color=red, rad=0.45, ls="--")
    ax.text(
        12.35,
        5.75,
        "iterated mode:\ncancel tripped-load Q,\nre-solve until the\nbus voltages settle",
        fontsize=8.6,
        color=red,
        va="center",
    )
    ax.text(
        0.2,
        0.25,
        "A non-convergent AC solve is a physical result (voltage collapse): "
        "it is returned with converged = False and logged, not raised.",
        fontsize=8.6,
        color=grey,
    )
    ax.text(
        7.0,
        6.2,
        "solve_coupled(transformers, loads, backend)",
        ha="center",
        fontsize=10.5,
        fontweight="bold",
    )
    return fig


def palette_swatch() -> Figure:
    """Draw the named colours of the house style with their hex codes."""
    fig, ax = _canvas(10.0, 3.9, 8.5)
    names = list(PALETTE)
    for k, name in enumerate(names):
        col, row = k % 5, k // 5
        x, y = 0.2 + col * 1.95, 2.1 - row * 1.8
        _box(ax, (x, y), 1.7, 1.15, "", PALETTE[name], edge=PALETTE["accent_grey"])
        ax.text(x + 0.85, y - 0.22, f"{name}\n{PALETTE[name]}", ha="center", va="top", fontsize=8.2)
    return fig


CONCEPT: dict[str, Callable[[], Figure]] = {
    "pipeline_architecture": pipeline_architecture,
    "layered_earth_impedance": layered_earth_impedance,
    "kfactor_curves": kfactor_curves,
    "harmonic_injection_curves": harmonic_injection_curves,
    "acpf_coupling_loop": acpf_coupling_loop,
    "palette_swatch": palette_swatch,
}


def make_concept_figures(only: set[str] | None = None) -> list[Path]:
    """Draw the concept figures (all of them, or the names in ``only``)."""
    apply_style()
    written: list[Path] = []
    for name, draw in CONCEPT.items():
        if only and name not in only:
            continue
        fig = draw()
        written += save(fig, FIG / name)
        plt.close(fig)
    return written


def make_example_figures() -> list[Path]:
    """Run the chosen examples headless and copy their figures into ``docs/figures/``."""
    FIG.mkdir(parents=True, exist_ok=True)
    written: list[Path] = []
    for script, produced, name in EXAMPLES:
        runpy.run_path(str(ROOT / script), run_name="__main__")
        plt.close("all")
        shutil.copyfile(OUTPUTS / produced, FIG / name)
        written.append(FIG / name)
        print("copied", name)
    return written


def main(argv: list[str] | None = None) -> int:
    """Regenerate the figures; return the process exit status."""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--concept-only", action="store_true", help="skip running the examples")
    parser.add_argument("--only", nargs="*", help="concept figure names to draw")
    args = parser.parse_args(argv)
    FIG.mkdir(parents=True, exist_ok=True)
    written = make_concept_figures(set(args.only) if args.only else None)
    if not args.concept_only and not args.only:
        written += make_example_figures()
    for path in written:
        print(f"{path.relative_to(ROOT)}  {path.stat().st_size / 1024:.0f} KB")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
