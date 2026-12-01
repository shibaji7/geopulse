"""Consistency checks for the documentation site (``docs/``) that a Sphinx build does not catch.

Sphinx reports a missing image or an unknown glossary term only as a warning, and does not check
plain relative Markdown links at all. These tests fail fast, without a full build.
"""

from __future__ import annotations

import importlib.util
import re
import sys
from pathlib import Path
from types import ModuleType

import pytest

ROOT = Path(__file__).resolve().parents[2]
DOCS = ROOT / "docs"
SCRIPTS = ROOT / "scripts"
SKIP_DIRS = {"_build", "_autosummary"}
MAX_FIGURE_BYTES = 500 * 1024

LINK = re.compile(r"\]\(([^)\s]+)(?:\s+\"[^\"]*\")?\)")  # [text](target) and ![alt](target)
IMAGE_DIRECTIVE = re.compile(r"^```\{(?:image|figure)\}\s+(\S+)", re.MULTILINE)
TERM_ROLE = re.compile(r"(?<!`)\{term\}`([^`]+)`")  # not the literal `{term}` in prose
GLOSSARY_BLOCK = re.compile(r"^```\{glossary\}\n(.*?)^```", re.MULTILINE | re.DOTALL)


def _markdown_pages() -> list[Path]:
    """Return every hand-written or generated Markdown page under ``docs/``."""
    return sorted(p for p in DOCS.rglob("*.md") if not SKIP_DIRS & set(p.relative_to(DOCS).parts))


def _relative_targets(page: Path) -> list[str]:
    """Return the local link and image targets of a page, without anchors."""
    text = page.read_text(encoding="utf-8")
    targets = LINK.findall(text) + IMAGE_DIRECTIVE.findall(text)
    local = []
    for target in targets:
        target = target.strip("<>")
        if re.match(r"^[a-z][a-z0-9+.-]*:", target) or target.startswith(("#", "/")):
            continue  # URL, mailto:, in-page anchor or site-absolute path
        local.append(target.split("#", 1)[0])
    return [t for t in local if t]


def _glossary_terms() -> set[str]:
    """Return the lower-cased terms defined in ``docs/glossary.md``."""
    block = GLOSSARY_BLOCK.search((DOCS / "glossary.md").read_text(encoding="utf-8"))
    assert block, "docs/glossary.md has no {glossary} block"
    return {
        line.strip().lower()
        for line in block.group(1).splitlines()
        if line and not line[0].isspace()
    }


def _load_script(name: str) -> ModuleType:
    """Import ``scripts/<name>.py`` as a module."""
    spec = importlib.util.spec_from_file_location(f"_docs_{name}", SCRIPTS / f"{name}.py")
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


PAGES = _markdown_pages()


@pytest.mark.parametrize("page", PAGES, ids=lambda p: str(p.relative_to(DOCS)))
def test_relative_links_resolve(page: Path) -> None:
    """Every relative link and image on a page points at a file or directory that exists."""
    missing = [t for t in _relative_targets(page) if not (page.parent / t).exists()]
    assert not missing, f"{page.relative_to(ROOT)} links to missing files: {missing}"


def test_referenced_figures_exist_and_are_small() -> None:
    """Every ``figures/NAME.png`` used in the docs exists and stays under the size limit."""
    referenced = {
        (page.parent / t).resolve()
        for page in PAGES
        for t in _relative_targets(page)
        if "figures/" in t and t.endswith(".png")
    }
    assert referenced, "no page references docs/figures; the pattern is broken"
    for fig in sorted(referenced):
        assert fig.is_file(), f"missing figure {fig.relative_to(ROOT)}"
        assert fig.stat().st_size < MAX_FIGURE_BYTES, f"{fig.name} is over 500 KB"


def test_term_roles_point_at_glossary_entries() -> None:
    """Every ``{term}`` role names an entry of the glossary (Sphinx matches terms case-insensitively)."""
    terms = _glossary_terms()
    unknown = set()
    for page in PAGES:
        for ref in TERM_ROLE.findall(page.read_text(encoding="utf-8")):
            target = re.search(r"<([^>]+)>$", ref)
            name = (target.group(1) if target else ref).strip().lower()
            if name not in terms:
                unknown.add(f"{page.relative_to(DOCS)}: {name}")
    assert not unknown, f"{{term}} roles without a glossary entry: {sorted(unknown)}"


def test_example_pages_are_up_to_date() -> None:
    """The generated pages in ``docs/examples`` match the example scripts."""
    assert _load_script("gen_example_docs").main(["--check"]) == 0


@pytest.mark.parametrize(
    "name",
    [
        "pipeline_architecture",
        "layered_earth_impedance",
        "kfactor_curves",
        "harmonic_injection_curves",
        "acpf_coupling_loop",
        "palette_swatch",
    ],
)
def test_concept_figure_renders(name: str, tmp_path: Path) -> None:
    """Each concept figure draws headless and writes a non-empty PNG under the size limit."""
    import matplotlib.pyplot as plt

    figures = _load_script("make_doc_figures")
    assert set(figures.CONCEPT) >= {name}
    figures.apply_style()
    fig = figures.CONCEPT[name]()
    try:
        (png,) = figures.save(fig, tmp_path / name)
    finally:
        plt.close(fig)
    size = png.stat().st_size
    assert 0 < size < MAX_FIGURE_BYTES


def test_every_concept_figure_is_tested() -> None:
    """The parametrised list above covers every concept figure the script knows."""
    names = set(_load_script("make_doc_figures").CONCEPT)
    tested = set(test_concept_figure_renders.pytestmark[0].args[1])
    assert names == tested
