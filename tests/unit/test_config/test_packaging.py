"""The TOML data files ship in the wheel, and YAML / loguru are gone from the dependencies."""

from __future__ import annotations

import fnmatch
import tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
SRC = ROOT / "src" / "geopulse"


def _pyproject() -> dict:
    with (ROOT / "pyproject.toml").open("rb") as f:
        return tomllib.load(f)


def test_every_toml_data_file_is_covered_by_package_data():
    globs = _pyproject()["tool"]["setuptools"]["package-data"]["geopulse"]
    shipped = sorted(p.relative_to(SRC).as_posix() for p in SRC.rglob("*.toml"))
    assert shipped, "no TOML data files found under src/geopulse"
    missing = [f for f in shipped if not any(fnmatch.fnmatch(f, g) for g in globs)]
    assert not missing, f"not in [tool.setuptools.package-data]: {missing}"


def test_the_expected_data_files_exist():
    names = {p.relative_to(SRC).as_posix() for p in SRC.rglob("*.toml")}
    assert {
        "config/defaults/acpf.toml",
        "config/defaults/devices.toml",
        "config/defaults/logging.toml",
        "config/defaults/policy.toml",
        "devices/data/harmonic_injection.toml",
    } <= names


def test_no_yaml_data_or_import_remains_in_the_package():
    assert not list(SRC.rglob("*.yaml")) and not list(SRC.rglob("*.yml"))
    offenders = [
        p.relative_to(SRC).as_posix()
        for p in SRC.rglob("*.py")
        if "import yaml" in p.read_text(encoding="utf-8")
    ]
    assert not offenders, f"still importing yaml: {offenders}"


def test_core_dependencies_are_the_four_scientific_libraries():
    deps = [d.split(">")[0].split("=")[0].strip() for d in _pyproject()["project"]["dependencies"]]
    assert sorted(deps) == ["h5py", "matplotlib", "numpy", "scipy"]
