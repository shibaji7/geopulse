"""Parameter provenance: every number carries its unit, its status and where it came from.

Statuses:

* ``sourced``: taken from a document (the source string names it).
* ``assumed``: an illustrative physical placeholder, to be replaced or swept;
  using it follows the publication policy (warn, error or ignore).
* ``unknown``: ``TBD``; asking for it raises
  :class:`~geopulse.exceptions.MissingParameterError` instead of guessing.
* ``override``: changed in a user file, in code or on the command line.
* ``setting``: a numerical or behavioural knob with no physical claim (a
  tolerance, an iteration cap, a log level); never flagged.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum
from typing import Any

from geopulse.exceptions import MissingParameterError

__all__ = ["TBD", "Param", "Status"]

TBD = "TBD"


class Status(StrEnum):
    """Where a number stands; see the module docstring for what each value commits the code to."""

    SOURCED = "sourced"
    ASSUMED = "assumed"
    UNKNOWN = "unknown"
    OVERRIDE = "override"
    SETTING = "setting"


@dataclass(frozen=True)
class Param:
    """One parameter with its unit, status and source.

    Frozen: a changed value is a new :class:`Param` with status ``override``.
    """

    section: str
    name: str
    value: Any
    unit: str
    status: Status
    source: str

    @property
    def key(self) -> str:
        """Return ``section.name``, as used in overrides and messages."""
        return f"{self.section}.{self.name}"

    @property
    def is_unknown(self) -> bool:
        """Return True while the value is the ``TBD`` marker."""
        return isinstance(self.value, str) and self.value == TBD

    def require(self) -> Any:
        """Return the value, or raise :class:`MissingParameterError` if it is ``TBD``."""
        if self.is_unknown:
            raise MissingParameterError(
                f"{self.key} is unknown (TBD): {self.source}",
                hint=f"supply it in your parameter file: [{self.section}] {self.name} = ...",
            )
        return self.value
