"""The documentation's parameter table is generated from the shipped defaults and must not drift."""

from __future__ import annotations

import runpy
from pathlib import Path

from geopulse.config import default_parameters

ROOT = Path(__file__).resolve().parents[3]
DOC = ROOT / "docs" / "user" / "parameters.md"
START, END = "<!-- PARAMS:START -->", "<!-- PARAMS:END -->"


def test_parameter_table_matches_the_shipped_defaults():
    text = DOC.read_text(encoding="utf-8")
    block = text.split(START, 1)[1].split(END, 1)[0].strip()
    assert block == default_parameters().table_md(), (
        "docs/user/parameters.md is out of date; run `python scripts/gen_param_table.py`"
    )


def test_generator_script_check_mode_agrees():
    module = runpy.run_path(str(ROOT / "scripts" / "gen_param_table.py"))
    assert module["main"](["--check"]) == 0


def test_render_replaces_only_the_marked_block():
    module = runpy.run_path(str(ROOT / "scripts" / "gen_param_table.py"))
    out = module["render"](f"before\n{START}\nSTALE\n{END}\nafter\n")
    assert out.startswith("before\n") and out.endswith("\nafter\n")
    assert "STALE" not in out and "`acpf.v_tol`" in out
