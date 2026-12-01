"""The parameter set: sections of :class:`~geopulse.config.provenance.Param`.

Lookup, overrides, a Markdown table for the docs, status counts and a
fingerprint for run manifests. Immutable by convention: changes go through
:meth:`ParameterSet.with_overrides`, which returns a copy.
"""

from __future__ import annotations

import copy
import hashlib
import json
import warnings
from typing import Any

from geopulse.config.provenance import Param, Status
from geopulse.exceptions import AssumptionWarning, ConfigurationError

__all__ = ["ParameterSet"]

_POLICIES = ("warn", "error", "ignore")


class ParameterSet:
    """All parameters, grouped in sections.

    Parameters
    ----------
    data : dict
        ``{section: {name: Param}}``. Build one with
        :func:`geopulse.config.load_parameters`.

    Notes
    -----
    Reading a value with :meth:`get` applies the **publication policy**
    ``policy.assumed`` to parameters whose status is ``assumed``:
    ``"warn"`` (default) emits an :class:`~geopulse.exceptions.AssumptionWarning`,
    ``"error"`` raises :class:`~geopulse.exceptions.ConfigurationError`
    (for runs that feed a publication), ``"ignore"`` is silent. A value you
    supply yourself has status ``override`` and is never flagged.
    """

    def __init__(self, data: dict[str, dict[str, Param]]) -> None:
        self._data = data

    # ---- lookup ----------------------------------------------------------------------------
    def param(self, section: str, name: str) -> Param:
        """Return the full :class:`Param` (value, unit, status, source); no policy applied."""
        try:
            return self._data[section][name]
        except KeyError as e:
            raise ConfigurationError(
                f"no parameter {section}.{name}",
                hint="list the available ones with `geopulse params`",
            ) from e

    def get(self, section: str, name: str) -> Any:
        """Return the value, applying the publication policy to assumed placeholders.

        Raises
        ------
        MissingParameterError
            While the value is ``TBD``.
        ConfigurationError
            If the parameter does not exist, or it is ``assumed`` and
            ``policy.assumed = "error"``.
        """
        p = self.param(section, name)
        value = p.require()
        if p.status is Status.ASSUMED:
            self._apply_policy(p)
        return value

    def has(self, section: str, name: str) -> bool:
        """Return True if the parameter exists and has a value (is not ``TBD``)."""
        try:
            return not self._data[section][name].is_unknown
        except KeyError:
            return False

    def params(self) -> list[Param]:
        """Return every parameter, flat, in file order."""
        return [p for sec in self._data.values() for p in sec.values()]

    def sections(self) -> list[str]:
        """Return the section names, in file order."""
        return list(self._data)

    def _policy(self) -> str:
        """Return ``policy.assumed`` (``"warn"`` if the section is absent)."""
        p = self._data.get("policy", {}).get("assumed")
        return str(p.value) if p is not None else "warn"

    def _apply_policy(self, p: Param) -> None:
        """Warn, raise or stay silent about an assumed parameter being used."""
        policy = self._policy()
        if policy == "ignore":
            return
        unit = f" {p.unit}" if p.unit else ""
        if policy == "error":
            raise ConfigurationError(
                f"{p.key} = {p.value!r}{unit} is an assumed placeholder and policy.assumed = 'error'",
                hint=(
                    f"give {p.key} a sourced value in your parameter file, "
                    "or set policy.assumed = 'warn' to accept the placeholder"
                ),
            )
        # stacklevel 3: _apply_policy -> get -> the caller that asked for the number
        warnings.warn(
            AssumptionWarning(f"{p.key} = {p.value!r}{unit} is an assumed placeholder: {p.source}"),
            stacklevel=3,
        )

    # ---- changing --------------------------------------------------------------------------
    def with_overrides(self, overrides: dict[str, Any]) -> ParameterSet:
        """Return a copy with ``{"section.name": value}`` replaced; the status becomes ``override``."""
        data = copy.deepcopy(self._data)  # never mutate the original: other runs may hold it
        for key, value in overrides.items():
            if "." not in key:
                raise ConfigurationError(f"override key {key!r} must look like 'section.name'")
            sec, name = key.split(".", 1)
            if sec not in data or name not in data[sec]:
                raise ConfigurationError(
                    f"no parameter {key} to override",
                    hint="list the available ones with `geopulse params`",
                )
            old = data[sec][name]
            data[sec][name] = Param(
                sec, name, value, old.unit, Status.OVERRIDE, f"override of: {old.source}"
            )
        return ParameterSet(data)

    # ---- reporting -------------------------------------------------------------------------
    def table_md(self, params: list[Param] | None = None) -> str:
        """Return parameters as a Markdown table (used by the docs).

        Parameters
        ----------
        params : list of Param, optional
            The rows to show. Default: every parameter.
        """
        rows = ["| key | value | unit | status | source |", "|---|---|---|---|---|"]
        rows.extend(
            f"| `{p.key}` | {p.value} | {p.unit} | {p.status.value} | {p.source} |"
            for p in (self.params() if params is None else params)
        )
        return "\n".join(rows)

    def to_records(self) -> list[dict[str, Any]]:
        """Return every parameter as a plain dict (for JSON output)."""
        return [
            {
                "key": p.key,
                "value": p.value,
                "unit": p.unit,
                "status": p.status.value,
                "source": p.source,
            }
            for p in self.params()
        ]

    def counts(self) -> dict[str, int]:
        """Return how many parameters have each status."""
        out = {s.value: 0 for s in Status}
        for p in self.params():
            out[p.status.value] += 1
        return out

    def fingerprint(self) -> str:
        """Return a short hash of every key, value and status.

        Stored in run manifests so a result can be traced to its inputs.
        """
        blob = json.dumps(
            [(p.key, p.value, p.status.value) for p in self.params()], sort_keys=True, default=str
        )
        return hashlib.sha256(blob.encode()).hexdigest()[:12]
