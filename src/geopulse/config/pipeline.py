"""TOML pipeline spec: *what to run* (source, Earth, network, solver, output).

Uses Python :mod:`dataclasses` for the schema, deliberately without pydantic
/ hydra / dynaconf, to keep the core dependency list small. The numbers a
run uses (tolerances, K-factors, ...) are *parameters* and live in the
layered parameter files (:func:`geopulse.config.load_parameters`); the
pipeline spec only says which components to combine, and may point at a
parameter file.

Example ``run.toml``::

    parameters = "my_params.toml"     # optional; relative to this file

    [source]
    type = "synthetic"
    waveform = "gaussian_pulse"
    amplitude_nT = 500.0
    duration_s = 3600.0
    dt_s = 1.0

    [earth]
    type = "layered_1d"
    model = "quebec_7layer"

    [network]
    type = "powergrid"
    file = "benchmarks/horton2012/network.json"

    [solver]
    type = "lpm"

    [output]
    file = "results.hdf5"
    format = "hdf5"

TOML has no null: leave an optional key out instead of setting it to
nothing. The tables may also be nested under one ``[geopulse]`` table.
"""

from __future__ import annotations

import dataclasses
import tomllib
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Optional

from geopulse.exceptions import ConfigurationError

__all__ = [
    "EarthConfig",
    "GeoPulseConfig",
    "NetworkConfig",
    "OutputConfig",
    "SolverConfig",
    "SourceConfig",
    "load_config",
]


@dataclass(frozen=True)
class SourceConfig:
    """B-field source section."""

    type: str
    waveform: Optional[str] = None
    amplitude_nT: float = 0.0
    duration_s: float = 0.0
    dt_s: float = 1.0
    file: Optional[str] = None
    station_id: str = "SYN"


@dataclass(frozen=True)
class EarthConfig:
    """Earth-model section."""

    type: str
    model: Optional[str] = None
    file: Optional[str] = None


@dataclass(frozen=True)
class NetworkConfig:
    """Network section."""

    type: str
    file: Optional[str] = None


@dataclass(frozen=True)
class SolverConfig:
    """Solver section."""

    type: str = "lpm"
    options: dict = field(default_factory=dict)


@dataclass(frozen=True)
class OutputConfig:
    """Output section."""

    file: str = "results.hdf5"
    format: str = "hdf5"


def _build(cls: type, section: str, raw: Any) -> Any:
    """Build one section dataclass from its TOML table, with a clear error for bad keys."""
    if not isinstance(raw, dict):
        raise ConfigurationError(f"[{section}] must be a table, got {type(raw).__name__}")
    allowed = {f.name for f in dataclasses.fields(cls)}
    unknown = sorted(set(raw) - allowed)
    if unknown:
        raise ConfigurationError(
            f"[{section}] has unknown key(s) {unknown}",
            hint=f"allowed keys: {sorted(allowed)}",
        )
    try:
        return cls(**raw)
    except TypeError as e:  # a required key such as `type` is missing
        raise ConfigurationError(f"[{section}]: {e}") from e


@dataclass(frozen=True)
class GeoPulseConfig:
    """Top-level pipeline spec.

    Holds the ``source``, ``earth``, ``network``, ``solver`` and ``output``
    sections, plus ``parameters``: an optional parameter file to merge over
    the shipped defaults, resolved relative to the directory of the spec file.
    """

    source: SourceConfig
    earth: EarthConfig
    network: NetworkConfig
    solver: SolverConfig
    output: OutputConfig
    parameters: Optional[Path] = None

    @classmethod
    def from_dict(cls, data: dict[str, Any], base_dir: Path | None = None) -> GeoPulseConfig:
        """Build a :class:`GeoPulseConfig` from a plain nested dict.

        Parameters
        ----------
        data : dict
            The parsed TOML content (either the root or its ``geopulse``
            table, both accepted).
        base_dir : pathlib.Path, optional
            Directory against which a relative ``parameters`` path is
            resolved. Default: the current directory.

        Raises
        ------
        ConfigurationError
            If required sections are missing, a section has an unknown key,
            or a value has the wrong type.
        """
        root = data.get("geopulse", data)
        if not isinstance(root, dict):
            raise ConfigurationError("[geopulse] must be a table")
        required = ("source", "earth", "network")
        missing = [k for k in required if k not in root]
        if missing:
            raise ConfigurationError(
                f"config is missing required section(s): {missing}",
                hint="each of [source], [earth] and [network] needs at least a `type` key",
            )
        raw_parameters = root.get("parameters", data.get("parameters"))
        parameters = None
        if raw_parameters is not None:
            if not isinstance(raw_parameters, str):
                raise ConfigurationError("`parameters` must be a file path string")
            parameters = (base_dir or Path.cwd()) / raw_parameters
        return cls(
            source=_build(SourceConfig, "source", root["source"]),
            earth=_build(EarthConfig, "earth", root["earth"]),
            network=_build(NetworkConfig, "network", root["network"]),
            solver=_build(SolverConfig, "solver", root.get("solver", {"type": "lpm"})),
            output=_build(OutputConfig, "output", root.get("output", {})),
            parameters=parameters,
        )


def load_config(path: str | Path) -> GeoPulseConfig:
    """Load a TOML pipeline spec from disk.

    Parameters
    ----------
    path : str or pathlib.Path
        Path to a ``.toml`` file.

    Returns
    -------
    GeoPulseConfig
        Parsed and validated spec.

    Raises
    ------
    ConfigurationError
        If the file does not exist, is a YAML file (no longer supported),
        cannot be parsed, or fails validation.
    """
    p = Path(path)
    if p.suffix.lower() in (".yaml", ".yml"):
        raise ConfigurationError(
            f"YAML pipeline configs are no longer supported: {p}",
            hint="convert it to TOML (same tables, `key = value`); see docs/user/parameters.md",
        )
    if not p.is_file():
        raise ConfigurationError(f"Config file not found: {p}")
    try:
        with p.open("rb") as fh:
            data = tomllib.load(fh)
    except tomllib.TOMLDecodeError as e:
        raise ConfigurationError(f"TOML parse error in {p}: {e}") from e
    return GeoPulseConfig.from_dict(data, base_dir=p.resolve().parent)
