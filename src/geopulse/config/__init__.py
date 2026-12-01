"""Configuration: layered TOML parameters with provenance, and the TOML pipeline spec.

Two kinds of file, one format (TOML, read with the standard library):

* **Parameters** (:func:`load_parameters`): numbers with a unit, a status
  and a source, merged in layers: shipped defaults, then your file, then
  overrides. See :class:`ParameterSet` for the publication policy.
* **Pipeline spec** (:func:`load_config`): which source, Earth model,
  network and solver to combine for a run.
"""

from __future__ import annotations

from geopulse.config.loader import default_parameters, load_parameters
from geopulse.config.overrides import parse_overrides
from geopulse.config.pipeline import (
    EarthConfig,
    GeoPulseConfig,
    NetworkConfig,
    OutputConfig,
    SolverConfig,
    SourceConfig,
    load_config,
)
from geopulse.config.provenance import TBD, Param, Status
from geopulse.config.schema import ParameterSet

__all__ = [
    "TBD",
    "EarthConfig",
    "GeoPulseConfig",
    "NetworkConfig",
    "OutputConfig",
    "Param",
    "ParameterSet",
    "SolverConfig",
    "SourceConfig",
    "Status",
    "default_parameters",
    "load_config",
    "load_parameters",
    "parse_overrides",
]
