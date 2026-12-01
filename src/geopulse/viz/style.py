"""Figure style: a colour theme, composed with a venue preset, and a deterministic save.

Three concerns, kept separate so they compose:

* **Theme** (this module): colours, grid, line weight, legend frame.
  :func:`apply_style` ``("scubas")`` is the house look for docs, talks and
  funder material; ``"tol"`` is Paul Tol's colour-blind-safe "vibrant"
  palette for papers.
* **Venue** (:mod:`geopulse.viz.presets`): size, fonts, dpi and file formats of
  a journal, poster or slide. :func:`apply_style` applies a preset after the
  theme, so ``apply_style("tol", preset="jgr_2col")`` gives a paper figure.
* **Save** (:func:`save`): writes PNG/PDF with the volatile metadata
  (software version, creation date) removed, so regenerating a figure does not
  change its bytes and git does not see a diff.

Conventions for every figure (see ``docs/dev/figures.md``): units in
parentheses on every axis label; log scale when the data span more than two
decades; shared axes for aligned panels; bold ``(a)`` panel labels
(:func:`panel_label`); golden yellow only for fills, highlights and markers
with a dark edge, because it has weak contrast as a thin line on white.
"""

from __future__ import annotations

import logging
from collections.abc import Iterator, Sequence
from contextlib import contextmanager
from pathlib import Path
from typing import TYPE_CHECKING, Any

import matplotlib as mpl
from cycler import cycler

from geopulse.config import ParameterSet, default_parameters
from geopulse.exceptions import UnknownNameError
from geopulse.viz.presets import PRESETS, apply_preset, deterministic_metadata

if TYPE_CHECKING:  # pragma: no cover
    from matplotlib.axes import Axes
    from matplotlib.figure import Figure

__all__ = [
    "CYCLES",
    "PALETTE",
    "THEMES",
    "apply_style",
    "deterministic_metadata",
    "panel_label",
    "save",
    "style_context",
]

log = logging.getLogger(__name__)

#: Named colours. The first six are the SCUBAS house palette (deep blue and
#: golden yellow on white, light grey for grids, a muted red and grey);
#: the last four are muted, colour-blind-safe additions (Paul Tol) for
#: figures with more than four series.
PALETTE: dict[str, str] = {
    "deep_blue": "#003366",
    "golden_yellow": "#FFCC00",
    "white": "#FFFFFF",
    "light_grey": "#F0F0F0",
    "accent_red": "#990000",
    "accent_grey": "#555555",
    "teal": "#44AA99",
    "purple": "#AA4499",
    "sky": "#88CCEE",
    "olive": "#999933",
}

#: Colour cycles per theme.
CYCLES: dict[str, tuple[str, ...]] = {
    "scubas": (
        PALETTE["deep_blue"],
        PALETTE["accent_red"],
        PALETTE["golden_yellow"],
        PALETTE["accent_grey"],
        PALETTE["teal"],
        PALETTE["purple"],
        PALETTE["sky"],
        PALETTE["olive"],
    ),
    "tol": ("#0077BB", "#EE7733", "#009988", "#CC3311", "#33BBEE", "#EE3377", "#BBBBBB"),
}

THEMES: tuple[str, ...] = tuple(CYCLES)

# Linestyles repeat every four series, so a figure still reads in greyscale
# and for colour-blind readers: colour is never the only cue.
_LINESTYLES = ("-", "--", "-.", ":")


def _theme_rc(theme: str) -> dict[str, Any]:
    """Return the rcParams of one theme (colours, grid, line weight)."""
    colors = CYCLES[theme]
    styles = [_LINESTYLES[i % len(_LINESTYLES)] for i in range(len(colors))]
    cycle = cycler(color=list(colors)) + cycler(linestyle=styles)
    if theme == "scubas":
        return {
            "figure.facecolor": PALETTE["white"],
            "axes.facecolor": PALETTE["white"],
            "axes.edgecolor": PALETTE["accent_grey"],
            "axes.grid": True,
            "axes.axisbelow": True,  # the grid sits under bars and lines, not over them
            "grid.color": PALETTE["light_grey"],
            "grid.linewidth": 0.8,
            "axes.prop_cycle": cycle,
            "legend.frameon": False,
            "lines.linewidth": 2.0,
            "savefig.facecolor": PALETTE["white"],
        }
    return {  # "tol": a quieter look for journal figures
        "figure.facecolor": PALETTE["white"],
        "axes.facecolor": PALETTE["white"],
        "axes.edgecolor": "black",
        "axes.grid": False,
        "axes.prop_cycle": cycle,
        "legend.frameon": False,
        "lines.linewidth": 1.5,
        "xtick.direction": "in",
        "ytick.direction": "in",
        "xtick.top": True,
        "ytick.right": True,
        "savefig.facecolor": PALETTE["white"],
    }


def apply_style(
    theme: str | None = None,
    preset: str | None = None,
    params: ParameterSet | None = None,
) -> str:
    """Set matplotlib's rcParams to a colour theme, then to a venue preset.

    Call it once near the top of a plotting script, before building the figure.

    Parameters
    ----------
    theme : {"scubas", "tol"}, optional
        Colour theme. Default: the parameter ``viz.theme`` (``"scubas"``).
    preset : str, optional
        A venue preset from :data:`geopulse.viz.presets.PRESETS` (``"docs"``,
        ``"jgr_2col"``, ...) or ``"none"`` to leave sizes and fonts alone.
        Default: the parameter ``viz.preset`` (``"docs"``).
    params : ParameterSet, optional
        Parameters supplying the defaults. Default: the shipped defaults.

    Returns
    -------
    str
        The theme that was applied.

    Raises
    ------
    UnknownNameError
        If the theme or the preset name does not exist (the message lists
        the valid ones). It is a :class:`~geopulse.exceptions.ConfigurationError`
        and a :class:`KeyError`.

    Examples
    --------
    >>> apply_style()
    'scubas'
    >>> apply_style("tol", preset="none")
    'tol'
    """
    ps = params if params is not None else default_parameters()
    chosen = str(theme if theme is not None else ps.get("viz", "theme"))
    venue = str(preset if preset is not None else ps.get("viz", "preset"))
    if chosen not in CYCLES:
        raise UnknownNameError(f"No such figure theme: {chosen!r}. Available: {list(THEMES)}")
    if venue != "none" and venue not in PRESETS:
        raise UnknownNameError(f"No such figure preset: {venue!r}. Available: {['none', *PRESETS]}")
    rc: Any = _theme_rc(chosen)  # matplotlib's stubs type the keys as a Literal of every rcParam
    mpl.rcParams.update(rc)
    if venue != "none":
        apply_preset(venue)
    log.debug("figure style: theme=%s preset=%s", chosen, venue)
    return chosen


@contextmanager
def style_context(
    theme: str | None = None,
    preset: str | None = None,
    params: ParameterSet | None = None,
) -> Iterator[str]:
    """Apply a style for the duration of a ``with`` block, then restore matplotlib's settings."""
    with mpl.rc_context():
        yield apply_style(theme, preset, params)


def panel_label(ax: Axes, text: str, x: float = 0.0, y: float = 1.0, **kwargs: Any) -> None:
    """Put a bold ``(a)``-style label just above the top-left corner of an axes."""
    ax.text(
        x,
        y,
        text,
        transform=ax.transAxes,
        fontweight="bold",
        va="bottom",
        ha="left",
        **kwargs,
    )


def save(
    fig: Figure,
    path: str | Path,
    formats: Sequence[str] = ("png",),
    dpi: float | None = None,
) -> list[Path]:
    """Write a figure next to ``path`` in each format, without volatile metadata.

    Parameters
    ----------
    fig : matplotlib.figure.Figure
        The figure to write.
    path : str or pathlib.Path
        Output path. Its extension is replaced by each entry of ``formats``;
        missing parent directories are created.
    formats : sequence of str, optional
        File extensions to write. Default: PNG only.
    dpi : float, optional
        Resolution of raster output. Default: matplotlib's ``savefig.dpi``
        (150 after :func:`apply_style` with the ``docs`` preset).

    Returns
    -------
    list of pathlib.Path
        The files written, in the order of ``formats``.
    """
    base = Path(path)
    base.parent.mkdir(parents=True, exist_ok=True)
    written: list[Path] = []
    for ext in formats:
        target = base.with_suffix(f".{ext.lstrip('.')}")
        fig.savefig(target, dpi=dpi, metadata=deterministic_metadata(ext))
        log.info("wrote figure %s", target)
        written.append(target)
    return written
