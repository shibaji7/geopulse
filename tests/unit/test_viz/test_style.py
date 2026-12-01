"""Tests for :mod:`geopulse.viz.style`: themes, presets, reproducible saving."""

from __future__ import annotations

import hashlib
import logging

import matplotlib as mpl
import matplotlib.pyplot as plt
import pytest

from geopulse.config import load_parameters
from geopulse.exceptions import ConfigurationError, UnknownNameError
from geopulse.viz import presets, style


@pytest.fixture(autouse=True)
def _restore_rcparams():
    with mpl.rc_context():
        yield


def _figure():
    fig, ax = plt.subplots(figsize=(4, 3))
    ax.plot([0, 1, 2], [0, 1, 4], label="a")
    ax.plot([0, 1, 2], [0, 2, 3], label="b")
    ax.set_xlabel("x (m)")
    ax.legend()
    return fig


class TestApplyStyle:
    def test_default_is_the_scubas_theme_with_the_docs_preset(self):
        assert style.apply_style() == "scubas"
        rc = mpl.rcParams
        assert rc["axes.grid"] is True
        assert rc["axes.axisbelow"] is True
        assert rc["grid.color"] == style.PALETTE["light_grey"]
        assert rc["axes.edgecolor"] == style.PALETTE["accent_grey"]
        assert rc["lines.linewidth"] == 2.0
        assert rc["savefig.dpi"] == 150
        assert rc["font.size"] == 11.0
        assert rc["legend.frameon"] is False

    def test_cycle_starts_with_the_house_colours_then_adds_colour_blind_safe_ones(self):
        style.apply_style()
        colors = [c["color"] for c in mpl.rcParams["axes.prop_cycle"]]
        assert colors[:4] == ["#003366", "#990000", "#FFCC00", "#555555"]
        assert len(colors) == len(set(colors)) == 8

    def test_linestyles_vary_so_colour_is_not_the_only_cue(self):
        style.apply_style()
        styles = [c["linestyle"] for c in mpl.rcParams["axes.prop_cycle"]]
        assert styles[:4] == ["-", "--", "-.", ":"]

    def test_tol_theme_is_quiet_and_has_inward_ticks(self):
        assert style.apply_style("tol", preset="none") == "tol"
        rc = mpl.rcParams
        assert rc["axes.grid"] is False
        assert rc["xtick.direction"] == "in"
        assert [c["color"] for c in rc["axes.prop_cycle"]][0] == "#0077BB"

    def test_journal_preset_composes_on_top_of_a_theme(self):
        style.apply_style("tol", preset="jgr_2col")
        assert mpl.rcParams["font.family"] == ["serif"]
        assert mpl.rcParams["font.size"] == 8.0
        assert mpl.rcParams["axes.grid"] is False  # the theme survives the preset

    def test_preset_none_leaves_sizes_and_fonts_alone(self):
        before = (mpl.rcParams["font.size"], mpl.rcParams["savefig.dpi"])
        style.apply_style("scubas", preset="none")
        assert (mpl.rcParams["font.size"], mpl.rcParams["savefig.dpi"]) == before

    def test_idempotent(self):
        style.apply_style()
        once = dict(mpl.rcParams)
        style.apply_style()
        assert dict(mpl.rcParams) == once

    def test_unknown_theme_lists_the_valid_ones(self):
        with pytest.raises(UnknownNameError, match=r"No such figure theme: 'neon'.*scubas"):
            style.apply_style("neon")

    def test_unknown_preset_lists_the_valid_ones(self):
        with pytest.raises(ConfigurationError, match="No such figure preset"):
            style.apply_style(preset="billboard")

    def test_the_defaults_come_from_the_layered_parameters(self):
        ps = load_parameters(overrides={"viz.theme": "tol", "viz.preset": "none"})
        assert style.apply_style(params=ps) == "tol"

    def test_an_argument_beats_the_parameter(self):
        ps = load_parameters(overrides={"viz.theme": "tol"})
        assert style.apply_style("scubas", params=ps) == "scubas"

    def test_context_manager_restores_the_settings(self):
        mpl.rcParams["lines.linewidth"] = 1.0
        with style.style_context():
            assert mpl.rcParams["lines.linewidth"] == 2.0
        assert mpl.rcParams["lines.linewidth"] == 1.0

    def test_reachable_from_the_viz_package(self):
        from geopulse import viz

        assert viz.apply_style is style.apply_style
        assert viz.PALETTE["deep_blue"] == "#003366"


class TestDocsPreset:
    def test_registered(self):
        p = presets.PRESETS["docs"]
        assert (p.width_mm, p.dpi, p.base_font_pt, p.save_formats) == (203.2, 150, 11.0, ("png",))


class TestSave:
    def test_writes_each_format_and_creates_directories(self, tmp_path):
        fig = _figure()
        out = style.save(fig, tmp_path / "deep" / "dir" / "fig.png", formats=("png", "pdf"))
        assert [p.suffix for p in out] == [".png", ".pdf"]
        assert all(p.is_file() and p.stat().st_size > 0 for p in out)
        plt.close(fig)

    def test_regenerating_is_byte_identical(self, tmp_path):
        import time

        digests = []
        for name in ("one", "two"):
            fig = _figure()
            paths = style.save(fig, tmp_path / name, formats=("png", "pdf"))
            digests.append([hashlib.sha256(p.read_bytes()).hexdigest() for p in paths])
            plt.close(fig)
            time.sleep(1.1)  # a PDF creation date would differ here
        assert digests[0] == digests[1]

    def test_no_volatile_metadata_is_written(self, tmp_path):
        fig = _figure()
        png, pdf = style.save(fig, tmp_path / "f", formats=("png", "pdf"))
        assert b"Software" not in png.read_bytes()
        assert b"CreationDate" not in pdf.read_bytes()
        plt.close(fig)

    def test_extension_in_the_path_is_replaced(self, tmp_path):
        fig = _figure()
        (out,) = style.save(fig, tmp_path / "x.png", formats=("pdf",))
        assert out.name == "x.pdf"
        plt.close(fig)

    def test_logs_one_info_line_per_file(self, tmp_path, caplog):
        fig = _figure()
        with caplog.at_level(logging.INFO, logger="geopulse.viz"):
            style.save(fig, tmp_path / "f")
        assert [r.getMessage().startswith("wrote figure") for r in caplog.records] == [True]
        plt.close(fig)

    def test_save_figure_preset_path_is_deterministic_too(self, tmp_path):
        fig = _figure()
        (a,) = presets.save_figure(fig, tmp_path / "a", "docs")
        assert b"Software" not in a.read_bytes()
        plt.close(fig)


class TestMetadata:
    @pytest.mark.parametrize(
        ("fmt", "keys"),
        [
            ("png", {"Software"}),
            (".PDF", {"Creator", "Producer", "CreationDate"}),
            ("svg", {"Date"}),
        ],
    )
    def test_volatile_fields_are_dropped(self, fmt, keys):
        meta = presets.deterministic_metadata(fmt)
        assert set(meta) == keys and all(v is None for v in meta.values())

    def test_other_formats_pass_through(self):
        assert presets.deterministic_metadata("eps") == {}


class TestPanelLabel:
    def test_bold_label_above_the_top_left(self):
        fig, ax = plt.subplots()
        style.panel_label(ax, "(a)")
        (label,) = [t for t in ax.texts]
        assert label.get_text() == "(a)" and label.get_fontweight() == "bold"
        plt.close(fig)
