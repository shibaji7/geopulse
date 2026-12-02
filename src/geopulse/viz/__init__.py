"""Visualisation utilities: network maps, figure presets, and the figure style."""

from __future__ import annotations

from geopulse.viz.network_map import plot_network_map
from geopulse.viz.presets import PRESETS, FigurePreset, apply_preset, save_figure
from geopulse.viz.style import PALETTE, apply_style, panel_label, style_context
from geopulse.viz.timeseries import TimeSeriesPanel, plot_timeseries

__all__ = [
    "PALETTE",
    "PRESETS",
    "FigurePreset",
    "TimeSeriesPanel",
    "apply_preset",
    "apply_style",
    "panel_label",
    "plot_network_map",
    "plot_timeseries",
    "save_figure",
    "style_context",
]
