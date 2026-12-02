"""PSS/E ``.raw`` + ``.gic`` reader that builds the DC (GIC) network.

Synthetic grids published by Texas A&M and UIUC (UIUC150, ACTIVSg200,
ACTIVSg500, ACTIVSg2000) ship as a PSS/E v33 ``.raw`` power-flow case plus a
GIC data file (``.gic``, version 3). The ``.gic`` file holds the substations
(coordinates and grounding resistance), the bus-to-substation map and the
GIC-specific transformer, shunt and branch data.

:func:`read` turns the pair into a :class:`~geopulse.io.matpower.MatpowerGMDCase`,
so :class:`~geopulse.network.powergrid.PowerGridNetwork` and
:class:`~geopulse.solver.nam.NAMSolver` use it exactly like a MATPOWER-GMD case.
The rules follow PowerModelsGMD.jl (``src/core/dc_network.jl``,
``generate_dc_data``), which reproduces PowerWorld Simulator's GIC model.

DC network
----------
Every DC element is a **three-phase equivalent**: the three phase conductors
in parallel, so the resistance is the per-phase value divided by 3 and the
current is three times the per-phase current. PowerWorld reports per-phase
currents; divide GeoPulse branch currents by 3 to compare
(:func:`effective_gic` already returns per-phase values).

* **Nodes.** One grounded node per substation (``dc_sub<N>``) and one
  ungrounded node per AC bus (``dc_bus<N>``).
* **Substation grounding.** ``RG`` from the ``.gic`` file. A missing or zero
  ``RG`` is *assumed* by ``rg_rule`` (default: the regression of the
  PowerWorld estimate) and flagged ``rg_status = "assumed"``;
  ``rg_ohm`` overrides any substation (``rg_status = "override"``).
* **Lines.** ``R_dc = R_pu · Z_base / 3`` with ``Z_base = kV² / S_base`` at
  the from-bus. A zero AC resistance becomes 0.0005 Ω. A ``.gic`` ``RBRN``
  (ohms per phase) overrides it. Lines shorter than ``min_line_length_km``
  get no induced voltage. ``RLNSHI``/``RLNSHJ`` line-end shunts ground the
  bus node.
* **Transformers.** The winding configuration comes from ``VECGRP``; a blank
  one is assumed with the PowerWorld rules (:func:`default_vector_group`).
  Grounded-wye windings connect their bus to the substation neutral, delta and
  ungrounded windings carry no DC. An autotransformer is a series winding
  (high bus to low bus) plus a common winding (low bus to neutral). Winding
  resistance is ``WRI``/``WRJ``/``WRK`` (ohms per phase) when given, else it is
  derived from the AC resistance (:func:`winding_resistances`). ``GRDRx``
  adds a neutral grounding resistance and ``GICBDx`` opens the neutral
  (a blocking device). Three-winding units use the star equivalent of the
  pairwise resistances; a blank vector group gets a delta tertiary.
* **Implicit GSU.** A generator on a bus of 30 kV or more has no explicit
  step-up transformer, so PowerWorld adds a grounded winding with
  ``R = kV / (120 · MBASE)`` ohms.
* **Ties.** Every bus node is tied to its substation node through 25 kΩ, as in
  PowerModelsGMD, so floating buses (delta-side buses) stay solvable; the ties
  carry negligible current and a floating bus reads its substation's neutral
  voltage, as PowerWorld reports it.

Not supported (raises :class:`~geopulse.exceptions.DataError`): PSS/E revisions
other than 33, zigzag windings, non-zero user induced voltages
(``INDVP``/``INDVQ``) and earth-model data.

References
----------
.. [1] PowerModelsGMD.jl, ``src/io/gic.jl`` and ``src/core/dc_network.jl``,
   https://github.com/lanl-ansi/PowerModelsGMD.jl (BSD-3-Clause), commit
   ``e63305a``.
.. [2] Birchfield, A. B. et al. (2017). Grid structural characteristics as
   validation criteria for synthetic networks. IEEE Trans. Power Syst., 32(4),
   3258-3265.
.. [3] PowerWorld Corporation. GIC analysis, Simulator 23 documentation.
"""

from __future__ import annotations

import logging
import math
import re
import warnings
from collections.abc import Mapping
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import numpy as np

from geopulse.exceptions import AssumptionWarning, DataError
from geopulse.io.matpower import MatpowerGMDCase

__all__ = [
    "GICData",
    "RawCase",
    "default_vector_group",
    "effective_gic",
    "parse_vector_group",
    "read",
    "read_gic",
    "read_psse_gic",
    "read_raw",
    "winding_resistances",
]

log = logging.getLogger(__name__)

#: kV at or above which a winding counts as high voltage (PowerWorld rule).
KV_MIN = 50.0
#: Bus-to-substation tie resistance in ohms (PowerModelsGMD ``R_g_default``).
R_TIE_OHM = 25_000.0
#: DC resistance given to a line with zero AC resistance, ohms.
R_LINE_ZERO_OHM = 0.0005
#: Winding resistance, ohms (before the /3), when the AC resistance is zero.
R_WINDING_ZERO_OHM = 0.25
#: Generators at or above this kV get an implicit GSU.
GSU_MIN_KV = 30.0
#: Substation grounding resistance the PowerModelsGMD rule assumes, ohms.
RG_PMGMD_OHM = 0.1
#: Supported PSS/E revision.
SUPPORTED_RAW_REV = 33

_WGS84_A_KM = 6378.137
_WGS84_E2 = 0.00669437999014

Record = list[str]
XfKey = tuple[frozenset[int], str]


# --------------------------------------------------------------------- tokens


def _split_record(line: str) -> Record:
    """Split one comma-separated record, honouring quotes and ``/`` comments."""
    out: list[str] = []
    buf: list[str] = []
    in_quote = False
    for ch in line:
        if ch == "'":
            in_quote = not in_quote
            buf.append(ch)
        elif ch == "/" and not in_quote:
            break
        elif ch == "," and not in_quote:
            out.append("".join(buf).strip())
            buf = []
        else:
            buf.append(ch)
    if in_quote:
        raise DataError(f"Unbalanced quote in record: {line!r}")
    out.append("".join(buf).strip())
    # A trailing comma or a comment after the last field leaves an empty token.
    while out and out[-1] == "":
        out.pop()
    return out


def _split_sections(lines: list[str]) -> list[list[Record]]:
    """Split records into sections at ``0 / ...`` terminators; stop at ``Q``."""
    sections: list[list[Record]] = [[]]
    for line in lines:
        fields = _split_record(line) if line.strip() else []
        if not fields:
            continue
        if fields[0] == "Q":
            break
        if fields == ["0"]:
            sections.append([])
            continue
        sections[-1].append(fields)
    return sections


def _str(tok: str) -> str:
    """Strip quotes and padding from a string field."""
    return tok.strip().strip("'").strip()


def _flt(fields: Record, i: int, default: float = 0.0) -> float:
    """Field ``i`` as a float, ``default`` when absent or blank."""
    if i >= len(fields) or fields[i] == "":
        return default
    try:
        return float(fields[i])
    except ValueError as exc:
        raise DataError(f"Cannot parse number {fields[i]!r} in record {fields}") from exc


def _int(fields: Record, i: int, default: int = 0) -> int:
    """Field ``i`` as an int, ``default`` when absent or blank."""
    return int(_flt(fields, i, float(default)))


def _bus_key(buses: tuple[int, ...], ckt: str) -> XfKey:
    """Order-free key for a branch or transformer: its non-zero buses and circuit."""
    return frozenset(b for b in buses if b), ckt.strip()


# ------------------------------------------------------------------- PSS/E raw


@dataclass(frozen=True)
class RawCase:
    """The parts of a PSS/E ``.raw`` case the DC network needs.

    Attributes
    ----------
    source_path : pathlib.Path
        File the case came from.
    base_mva : float
        System base, MVA.
    buses : dict of int -> dict
        ``bus -> {"name", "kv"}``.
    loads : set of int
        Buses with an in-service load.
    gens : list of dict
        ``{"bus", "id", "mbase", "status"}`` per generator.
    lines : list of dict
        ``{"i", "j", "ckt", "r_pu", "status"}`` per non-transformer branch.
    transformers : list of dict
        ``{"i", "j", "k", "ckt", "status", "r_pu"}``; ``r_pu`` holds the
        pairwise resistances ``"ij"`` (and ``"jk"``, ``"ki"`` for three
        windings) in per unit on the system base and bus base voltage.
    """

    source_path: Path
    base_mva: float
    buses: dict[int, dict[str, Any]]
    loads: set[int]
    gens: list[dict[str, Any]]
    lines: list[dict[str, Any]]
    transformers: list[dict[str, Any]]


def _z_to_system_pu(r: float, cz: int, sbase_w: float, base_mva: float) -> float:
    """Convert a transformer resistance to per unit on the system MVA base."""
    if cz == 1:
        return r
    if cz == 2:
        return r * base_mva / sbase_w
    if cz == 3:
        # Load loss in watts; per unit on the winding base is P[MW] / S_w.
        return (r / 1e6) / sbase_w * (base_mva / sbase_w)
    raise DataError(f"Unsupported transformer CZ code {cz}")


def _transformer_record(
    rows: list[Record], buses: dict[int, dict[str, Any]], base_mva: float
) -> dict[str, Any]:
    """Parse one 4-line (two-winding) or 5-line (three-winding) transformer record."""
    r1, r2, *windings = rows
    i, j, kb = abs(_int(r1, 0)), abs(_int(r1, 1)), abs(_int(r1, 2))
    cz = _int(r1, 5, 1)
    nomv = {
        bus_id: _flt(w, 1) or buses.get(bus_id, {}).get("kv", 0.0)
        for bus_id, w in zip((i, j, kb), windings, strict=False)
    }

    def to_sys(r: float, sbase_w: float, bus_id: int) -> float:
        pu = _z_to_system_pu(r, cz, sbase_w or base_mva, base_mva)
        bus_kv = buses.get(bus_id, {}).get("kv", 0.0)
        if cz != 1 and bus_kv > 0 and nomv.get(bus_id, 0.0) > 0:
            pu *= (nomv[bus_id] / bus_kv) ** 2  # winding base is NOMV, not bus kV
        return pu

    r_pu = {"ij": to_sys(_flt(r2, 0), _flt(r2, 2, base_mva), i)}
    if kb:
        r_pu["jk"] = to_sys(_flt(r2, 3), _flt(r2, 5, base_mva), j)
        r_pu["ki"] = to_sys(_flt(r2, 6), _flt(r2, 8, base_mva), kb)
    for b in (i, j, kb):
        if b and b not in buses:
            raise DataError(f"Transformer {i}-{j}-{kb} names unknown bus {b}")
    return {"i": i, "j": j, "k": kb, "ckt": _str(r1[3]), "status": _int(r1, 11, 1), "r_pu": r_pu}


def _transformers(
    rows: list[Record], buses: dict[int, dict[str, Any]], base_mva: float
) -> list[dict[str, Any]]:
    """Parse the transformer section (records of 4 or 5 lines)."""
    out: list[dict[str, Any]] = []
    k = 0
    while k < len(rows):
        n_rec = 5 if abs(_int(rows[k], 2)) else 4
        if k + n_rec > len(rows):
            raise DataError(f"Truncated transformer record starting {rows[k]}")
        out.append(_transformer_record(rows[k : k + n_rec], buses, base_mva))
        k += n_rec
    return out


def read_raw(path: str | Path) -> RawCase:
    """Read the buses, loads, generators, branches and transformers of a v33 ``.raw``.

    Parameters
    ----------
    path : str or pathlib.Path
        PSS/E revision-33 raw file.

    Returns
    -------
    RawCase

    Raises
    ------
    DataError
        If the file is missing, is not revision 33, or has malformed records.
    """
    p = Path(path)
    if not p.is_file():
        raise DataError(f"PSS/E raw file not found: {p}")
    text = p.read_text(encoding="utf-8", errors="replace").splitlines()
    if len(text) < 4:
        raise DataError(f"PSS/E raw file too short: {p}")
    header = _split_record(text[0])
    base_mva = _flt(header, 1, 100.0)
    rev = _int(header, 2, SUPPORTED_RAW_REV)
    if rev != SUPPORTED_RAW_REV:
        raise DataError(
            f"{p} is PSS/E revision {rev}; only revision {SUPPORTED_RAW_REV} is supported",
            hint="Re-export the case as PSS/E v33 (PowerWorld: Save As, PTI Raw v33).",
        )
    sec = _split_sections(text[3:])
    if len(sec) < 6:
        raise DataError(f"{p}: expected bus, load, shunt, generator, branch, transformer data")
    bus_rows, load_rows, _shunt_rows, gen_rows, branch_rows, xf_rows = sec[:6]

    buses = {_int(r, 0): {"name": _str(r[1]), "kv": _flt(r, 2)} for r in bus_rows}
    loads = {_int(r, 0) for r in load_rows if _int(r, 2, 1) == 1}
    gens = [
        {
            "bus": _int(r, 0),
            "id": _str(r[1]),
            "mbase": _flt(r, 8, base_mva),
            "status": _int(r, 14, 1),
        }
        for r in gen_rows
    ]
    lines = [
        {
            "i": abs(_int(r, 0)),
            "j": abs(_int(r, 1)),
            "ckt": _str(r[2]),
            "r_pu": _flt(r, 3),
            "status": _int(r, 13, 1),
        }
        for r in branch_rows
    ]
    try:
        transformers = _transformers(xf_rows, buses, base_mva)
    except DataError as exc:
        raise DataError(f"{p}: {exc}") from exc
    return RawCase(p, base_mva, buses, loads, gens, lines, transformers)


# ------------------------------------------------------------------------ .gic


@dataclass(frozen=True)
class GICData:
    """Contents of a GIC data file (version 3).

    Attributes
    ----------
    source_path : pathlib.Path
        File the data came from.
    substations : dict of int -> dict
        ``sub -> {"name", "lat", "lon", "rg"}`` (``rg`` in ohms, 0 when unknown).
    bus_substation : dict of int -> int
        ``bus -> substation``.
    transformers : dict
        Keyed by ``(frozenset of buses, ckt)``; fields ``busi``, ``busj``,
        ``busk``, ``wr`` (ohms per phase by bus), ``gicbd`` and ``grdr`` (by
        bus), ``vecgrp``, ``core``, ``kfactor``, ``tmodel``.
    shunts : list of dict
        ``{"bus", "id", "r", "rg"}``.
    branches : dict
        Keyed by ``(frozenset of the two buses, ckt)``; fields ``rbrn``,
        ``indvp``, ``indvq``, ``rlnsh`` (by bus).
    """

    source_path: Path
    substations: dict[int, dict[str, Any]]
    bus_substation: dict[int, int]
    transformers: dict[XfKey, dict[str, Any]] = field(default_factory=dict)
    shunts: list[dict[str, Any]] = field(default_factory=list)
    branches: dict[XfKey, dict[str, Any]] = field(default_factory=dict)


def _gic_transformer(r: Record) -> dict[str, Any]:
    """One TRANSFORMER record of a version-3 ``.gic`` file."""
    bi, bj, bk = _int(r, 0), _int(r, 1), _int(r, 2)
    return {
        "busi": bi,
        "busj": bj,
        "busk": bk,
        "wr": {bi: _flt(r, 4), bj: _flt(r, 5), bk: _flt(r, 6)},
        "gicbd": {bi: _int(r, 7), bj: _int(r, 8), bk: _int(r, 9)},
        "vecgrp": _str(r[10]) if len(r) > 10 else "",
        "core": _int(r, 11),
        "kfactor": _flt(r, 12),
        "grdr": {bi: _flt(r, 13), bj: _flt(r, 14), bk: _flt(r, 15)},
        "tmodel": _int(r, 16),
    }


def _gic_branch(r: Record) -> dict[str, Any]:
    """One BRANCH record of a version-3 ``.gic`` file."""
    bi, bj = _int(r, 0), _int(r, 1)
    return {
        "rbrn": _flt(r, 3),
        "indvp": _flt(r, 4),
        "indvq": _flt(r, 5),
        "rlnsh": {bi: _flt(r, 6), bj: _flt(r, 7)},
    }


def read_gic(path: str | Path) -> GICData:
    """Read a version-3 GIC data file.

    Parameters
    ----------
    path : str or pathlib.Path
        The ``.gic`` file.

    Returns
    -------
    GICData

    Raises
    ------
    DataError
        If the file is missing, not version 3, or carries earth-model data.
    """
    p = Path(path)
    if not p.is_file():
        raise DataError(f"GIC file not found: {p}")
    text = p.read_text(encoding="utf-8", errors="replace").splitlines()
    if not text or text[0].replace(" ", "").upper() != "GICFILEVRSN=3":
        raise DataError(f"{p} is not a version-3 GIC file (first line must be GICFILEVRSN=3)")
    sections = _split_sections(text[1:]) + [[]] * 6
    sub_rows, bus_rows, xf_rows, shunt_rows, br_rows, earth_rows = sections[:6]
    if earth_rows:
        raise DataError(f"{p}: user earth-model data is not supported")
    substations = {
        _int(r, 0): {"name": _str(r[1]), "lat": _flt(r, 3), "lon": _flt(r, 4), "rg": _flt(r, 5)}
        for r in sub_rows
    }
    return GICData(
        source_path=p,
        substations=substations,
        bus_substation={_int(r, 0): _int(r, 1) for r in bus_rows},
        transformers={
            _bus_key((_int(r, 0), _int(r, 1), _int(r, 2)), _str(r[3])): _gic_transformer(r)
            for r in xf_rows
        },
        shunts=[
            {"bus": _int(r, 0), "id": _str(r[1]), "r": _flt(r, 2), "rg": _flt(r, 3)}
            for r in shunt_rows
        ],
        branches={_bus_key((_int(r, 0), _int(r, 1)), _str(r[2])): _gic_branch(r) for r in br_rows},
    )


# ---------------------------------------------------------------- transformers

_VG_RE = re.compile(r"(YN|Y|D|Z|N|A|yn|y|d|zn|z|a)")


def parse_vector_group(vecgrp: str) -> list[str]:
    """Split a PSS/E vector group into one code per winding (I, J, K order).

    Codes are ``"YN"`` (grounded wye), ``"Y"`` (ungrounded wye), ``"D"``
    (delta) and ``"A"`` (autotransformer winding). Clock numbers are dropped.

    Examples
    --------
    >>> parse_vector_group("YNd1")
    ['YN', 'D']
    >>> parse_vector_group("YNa0d1")
    ['YN', 'A', 'D']
    >>> parse_vector_group("Dyn11")
    ['D', 'YN']
    """
    codes = [t.upper() for t in _VG_RE.findall(vecgrp.replace(" ", ""))]
    if any(c.startswith("Z") for c in codes):
        raise DataError(f"Zigzag winding in vector group {vecgrp!r} is not supported")
    if "N" in codes:
        raise DataError(f"Cannot parse vector group {vecgrp!r}")
    return codes


def default_vector_group(
    hi_kv: float,
    lo_kv: float,
    *,
    lo_is_gen: bool,
    lo_is_load: bool,
    three_winding: bool,
) -> tuple[str, str, str | None]:
    """Assume a winding configuration the way PowerWorld does.

    Returns ``(high, low, tertiary)`` codes. Port of PowerModelsGMD
    ``_set_default_config!``; later rules override earlier ones.

    Examples
    --------
    >>> default_vector_group(500.0, 13.8, lo_is_gen=True, lo_is_load=False, three_winding=False)
    ('YN', 'D', None)
    >>> default_vector_group(500.0, 230.0, lo_is_gen=False, lo_is_load=True, three_winding=False)
    ('YN', 'A', None)
    """
    hi, lo = "YN", "YN"
    if hi_kv >= KV_MIN and (lo_kv < KV_MIN or lo_is_load):
        hi, lo = "D", "YN"
    if (hi_kv >= KV_MIN and lo_is_gen) or (hi_kv >= 300.0 and lo_kv < KV_MIN):
        hi, lo = "YN", "D"
    if (hi_kv >= KV_MIN and lo_kv >= KV_MIN) or (hi_kv < KV_MIN and lo_kv < KV_MIN):
        hi, lo = "YN", "YN"
    ratio = hi_kv / lo_kv if lo_kv > 0 else math.inf
    if (hi, lo) == ("YN", "YN") and ratio <= 4.0 and ratio != 1.0 and hi_kv >= KV_MIN:
        lo = "A"
    return hi, lo, ("D" if three_winding else None)


def winding_resistances(
    r_hi_pu: float, r_lo_pu: float, hi_kv: float, lo_kv: float, base_mva: float, *, auto: bool
) -> tuple[float, float]:
    """Per-phase winding resistances in ohms from per-unit (system base) values.

    For a two-winding unit pass half the pair resistance as each of
    ``r_hi_pu`` and ``r_lo_pu`` (the PowerWorld split). A normal transformer
    refers each half to its own side (``R_lo = R_hi / n²``); an
    autotransformer has a series winding ``R_s = Z_hi · r_hi`` and a common
    winding ``R_c = Z_hi · r_lo / (n − 1)²`` with ``n = hi_kv / lo_kv`` (a 1:1
    auto uses ``R_c = R_s``). A zero resistance becomes 0.25 Ω.

    Returns
    -------
    tuple of float
        ``(R_hi_or_series, R_lo_or_common)`` per phase, ohms.
    """
    z_hi = hi_kv**2 / base_mva
    n = hi_kv / lo_kv
    r_hi = z_hi * r_hi_pu
    if auto:
        r_lo = r_hi if n == 1.0 else z_hi * r_lo_pu / (n - 1.0) ** 2
    else:
        r_lo = z_hi * r_lo_pu / n**2
    return (r_hi or R_WINDING_ZERO_OHM, r_lo or R_WINDING_ZERO_OHM)


def _star_pu(r_pu: dict[str, float]) -> tuple[float, float, float]:
    """Star-equivalent winding resistances (I, J, K) from pairwise values."""
    rij, rjk, rki = r_pu["ij"], r_pu["jk"], r_pu["ki"]
    return (
        max(0.5 * (rij + rki - rjk), 0.0),
        max(0.5 * (rij + rjk - rki), 0.0),
        max(0.5 * (rjk + rki - rij), 0.0),
    )


# ----------------------------------------------------------------- geometry


def _offsets_km(lat_a: float, lon_a: float, lat_b: float, lon_b: float) -> tuple[float, float]:
    """North and east displacement a→b in km (NERC application guide, WGS84)."""
    phi = math.radians(0.5 * (lat_a + lat_b))
    s2 = math.sin(phi) ** 2
    r_merid = _WGS84_A_KM * (1 - _WGS84_E2) / (1 - _WGS84_E2 * s2) ** 1.5
    r_prime = _WGS84_A_KM / (1 - _WGS84_E2 * s2) ** 0.5
    north = math.radians(lat_b - lat_a) * r_merid
    east = math.radians(lon_b - lon_a) * r_prime * math.cos(phi)
    return north, east


# --------------------------------------------------------------------- build


def _assumed_rg(rule: str | float, n_buses: int, max_kv: float) -> float:
    """Grounding resistance in ohms for a substation without ``RG``."""
    if isinstance(rule, int | float) and not isinstance(rule, bool):
        if rule <= 0:
            raise DataError(f"rg_rule must be a positive resistance, got {rule}")
        return float(rule)
    if rule == "pmgmd":
        return RG_PMGMD_OHM
    if rule == "regression":
        g = 0.4778 * n_buses + 1.6841 if max_kv <= 230.0 else 0.73 * n_buses + 4.2131
        return 1.0 / g
    raise DataError(f"Unknown rg_rule {rule!r}; use 'regression', 'pmgmd' or a resistance in ohms")


class _Builder:
    """Accumulates DC nodes, branches and assumptions while a case is read."""

    def __init__(self, raw: RawCase, gic: GICData) -> None:
        self.raw = raw
        self.gic = gic
        self.nodes: list[dict[str, Any]] = []
        self.branches: list[dict[str, Any]] = []
        self.row: dict[str, int] = {}
        self.assumptions: list[dict[str, Any]] = []
        self.transformers: list[dict[str, Any]] = []
        self.sub_of: dict[int, int] = gic.bus_substation

    def node(self, name: str, **fields: Any) -> None:
        """Add a DC node; its 1-based row is its position."""
        row = len(self.nodes) + 1
        self.nodes.append({"row": row, "name": name, "status": 1, **fields})
        self.row[name] = row

    def branch(self, name: str, f: str, t: str, r_ohm: float, **fields: Any) -> str:
        """Add a DC branch from node ``f`` to node ``t``; return its name."""
        if r_ohm <= 0.0:
            raise DataError(f"DC branch {name} has non-positive resistance {r_ohm}")
        self.branches.append(
            {
                "from_row": self.row[f],
                "to_row": self.row[t],
                "parent_ac_branch": 0,
                "status": 1,
                "resistance_Ohm": r_ohm,
                "length_km": 0.0,
                "name": name,
                **fields,
            }
        )
        return name

    # -- substations and buses ------------------------------------------

    def check_bus_map(self) -> None:
        """Check that every AC bus maps to a known substation."""
        missing = sorted(set(self.raw.buses) - set(self.sub_of))
        if missing:
            raise DataError(
                f"{self.gic.source_path}: buses {missing[:10]} have no substation "
                "in the BUS section"
            )
        unknown = sorted(set(self.sub_of.values()) - set(self.gic.substations))
        if unknown:
            raise DataError(f"{self.gic.source_path}: buses map to unknown substations {unknown}")

    def substations(self, rg_rule: str | float, rg_ohm: Mapping[int, float]) -> None:
        """Add one grounded node per substation, applying the grounding rule."""
        kvs: dict[int, list[float]] = {s: [] for s in self.gic.substations}
        for bus_id, bus in self.raw.buses.items():
            kvs[self.sub_of[bus_id]].append(bus["kv"])
        for s in sorted(self.gic.substations):
            sub = self.gic.substations[s]
            if s in rg_ohm:
                rg, status = float(rg_ohm[s]), "override"
                if rg <= 0:
                    raise DataError(f"rg_ohm[{s}] must be positive, got {rg}")
            elif sub["rg"] > 0:
                rg, status = sub["rg"], "given"
            else:
                rg = _assumed_rg(rg_rule, len(kvs[s]), max(kvs[s], default=0.0))
                status = "assumed"
                self.assumptions.append({"what": "substation_rg", "substation": s, "rg_ohm": rg})
            self.node(
                f"dc_sub{s}",
                parent_ac_bus=s,
                g_gnd_S=1.0 / rg,
                kind="substation",
                substation=s,
                sub_name=sub["name"],
                rg_ohm=rg,
                rg_status=status,
            )

    def buses(self) -> None:
        """Add one node per AC bus, grounded only through shunts and line-end elements."""
        g_bus: dict[int, float] = dict.fromkeys(self.raw.buses, 0.0)
        for sh in self.gic.shunts:
            r_eq = sh["r"] / 3.0 + sh["rg"]
            if r_eq > 0 and sh["bus"] in g_bus:
                g_bus[sh["bus"]] += 1.0 / r_eq
        for gb in self.gic.branches.values():
            for bus_id, r in gb["rlnsh"].items():
                if r > 0 and bus_id in g_bus:
                    g_bus[bus_id] += 3.0 / r
        for bus_id in sorted(self.raw.buses):
            self.node(
                f"dc_bus{bus_id}",
                parent_ac_bus=bus_id,
                g_gnd_S=g_bus[bus_id],
                kind="bus",
                substation=self.sub_of[bus_id],
            )

    def latlon(self, bus_id: int) -> tuple[float, float]:
        """Coordinates of a bus: those of its substation."""
        sub = self.gic.substations[self.sub_of[bus_id]]
        return sub["lat"], sub["lon"]

    # -- lines, generators, ties ------------------------------------------

    def lines(self, min_line_length_km: float) -> None:
        """Add one DC branch per AC line."""
        raw = self.raw
        for k, ln in enumerate(raw.lines, start=1):
            i, j, ckt = ln["i"], ln["j"], ln["ckt"]
            gb = self.gic.branches.get(_bus_key((i, j), ckt), {})
            if gb.get("indvp", 0.0) or gb.get("indvq", 0.0):
                raise DataError(f"Line {i}-{j} ({ckt}): user induced voltages are not supported")
            if gb.get("rbrn", 0.0) > 0:
                r_dc = gb["rbrn"] / 3.0
            elif ln["r_pu"] != 0:
                r_dc = ln["r_pu"] * raw.buses[i]["kv"] ** 2 / (3.0 * raw.base_mva)
            else:
                r_dc = R_LINE_ZERO_OHM
            length = math.hypot(*_offsets_km(*self.latlon(i), *self.latlon(j)))
            self.branch(
                f"dc_line_{i}_{j}_{ckt}",
                f"dc_bus{i}",
                f"dc_bus{j}",
                r_dc,
                parent_ac_branch=k,
                status=1 if ln["status"] == 1 else 0,
                length_km=length,
                coupled=length >= min_line_length_km,
                kind="line",
            )

    def implicit_gsus(self) -> None:
        """Add a grounded step-up winding for each generator at 30 kV or more."""
        for g in self.raw.gens:
            kv = self.raw.buses[g["bus"]]["kv"]
            if g["status"] != 1 or kv < GSU_MIN_KV:
                continue
            r = kv / (120.0 * g["mbase"])
            self.branch(
                f"dc_gsu_{g['bus']}_{g['id']}",
                f"dc_bus{g['bus']}",
                f"dc_sub{self.sub_of[g['bus']]}",
                r,
                kind="implicit_gsu",
            )
            self.assumptions.append(
                {"what": "implicit_gsu", "bus": g["bus"], "gen": g["id"], "r_ohm": r}
            )

    def ties(self) -> None:
        """Tie every bus to its substation through 25 kΩ."""
        for bus_id in sorted(self.raw.buses):
            self.branch(
                f"dc_tie_{bus_id}",
                f"dc_bus{bus_id}",
                f"dc_sub{self.sub_of[bus_id]}",
                R_TIE_OHM,
                kind="tie",
            )

    # -- transformers -----------------------------------------------------

    def transformer(self, t: dict[str, Any]) -> None:
        """Add the DC branches of one transformer and its effective-GIC record."""
        x = _Transformer(self, t)
        if x.assumed:
            self.assumptions.append(
                {"what": "vector_group", "transformer": x.label, "codes": dict(x.codes)}
            )
        self.transformers.append(x.build())


class _Transformer:
    """Resolve one transformer's configuration and resistances, then add its windings."""

    _NO_GIC: dict[str, Any] = {"wr": {}, "gicbd": {}, "grdr": {}, "vecgrp": "", "kfactor": 0.0}

    def __init__(self, b: _Builder, t: dict[str, Any]) -> None:
        self.b = b
        self.t = t
        raw = b.raw
        self.buses = [x for x in (t["i"], t["j"], t["k"]) if x]
        self.label = f"{t['i']}_{t['j']}_{t['k']}_{t['ckt']}"
        self.gx = b.gic.transformers.get(_bus_key(tuple(self.buses), t["ckt"]), self._NO_GIC)
        self.kv = {x: raw.buses[x]["kv"] for x in self.buses}
        i, j = t["i"], t["j"]
        self.hi, self.lo = (i, j) if self.kv[i] >= self.kv[j] else (j, i)
        self.ratio = self.kv[self.hi] / self.kv[self.lo]
        self.neutral = f"dc_sub{b.sub_of[self.lo]}"
        self.codes, self.assumed = self._codes()
        self.auto = "A" in self.codes.values()
        self.r_ohm = self._derived_resistances()
        self.status = 1 if t["status"] != 0 else 0

    def _codes(self) -> tuple[dict[int, str], bool]:
        """Winding code by bus, from VECGRP or the PowerWorld defaults."""
        vecgrp = self.gx["vecgrp"].strip()
        if vecgrp:
            codes = parse_vector_group(vecgrp)
            if len(codes) < len(self.buses):
                raise DataError(f"Transformer {self.label}: vector group {vecgrp!r} is short")
            by_bus = dict(zip(self.buses, codes, strict=False))
            if by_bus.get(self.hi) == "A":  # "a" on the high winding: still one auto
                by_bus[self.hi], by_bus[self.lo] = by_bus[self.lo], "A"
            return by_bus, False
        c_hi, c_lo, c_ter = default_vector_group(
            self.kv[self.hi],
            self.kv[self.lo],
            lo_is_gen=self.lo in {g["bus"] for g in self.b.raw.gens if g["status"] == 1},
            lo_is_load=self.lo in self.b.raw.loads,
            three_winding=bool(self.t["k"]),
        )
        by_bus = {self.hi: c_hi, self.lo: c_lo}
        if self.t["k"]:
            by_bus[self.t["k"]] = c_ter or "D"
        return by_bus, True

    def _derived_resistances(self) -> dict[int, float]:
        """Per-phase winding resistances (ohms) derived from the AC data."""
        base = self.b.raw.base_mva
        r_pu = self.t["r_pu"]
        if self.t["k"]:
            star = dict(zip((self.t["i"], self.t["j"], self.t["k"]), _star_pu(r_pu), strict=True))
            r_hi_pu, r_lo_pu = star[self.hi], star[self.lo]
        else:
            r_hi_pu = r_lo_pu = 0.5 * r_pu["ij"]
        r_hi, r_lo = winding_resistances(
            r_hi_pu, r_lo_pu, self.kv[self.hi], self.kv[self.lo], base, auto=self.auto
        )
        out = {self.hi: r_hi, self.lo: r_lo}
        if self.t["k"]:
            k = self.t["k"]
            out[k] = self.kv[k] ** 2 / base * star[k] or R_WINDING_ZERO_OHM
        return out

    def _r(self, bus_id: int) -> float:
        """Three-phase-equivalent resistance of the winding at ``bus_id``."""
        wr = float(self.gx["wr"].get(bus_id, 0.0))
        return (wr if wr > 0 else self.r_ohm[bus_id]) / 3.0

    def _grounded(self, bus_id: int, extra_r: float, blocked: bool, role: str) -> str:
        """Add a winding from ``bus_id`` to the substation neutral."""
        return self.b.branch(
            f"dc_xf_{self.label}_{role}",
            f"dc_bus{bus_id}",
            self.neutral,
            self._r(bus_id) + extra_r,
            kind="xf_common" if role == "common" else "xf_winding",
            status=0 if blocked else self.status,
        )

    def build(self) -> dict[str, Any]:
        """Add the windings; return the record :func:`effective_gic` uses."""
        windings: dict[Any, str] = {}
        grdr, gicbd = self.gx["grdr"], self.gx["gicbd"]
        others = list(self.buses)
        if self.auto:
            windings["series"] = self.b.branch(
                f"dc_xf_{self.label}_series",
                f"dc_bus{self.hi}",
                f"dc_bus{self.lo}",
                self._r(self.hi),
                kind="xf_series",
                status=self.status,
            )
            if self.codes.get(self.hi) == "YN":  # grounded auto neutral
                windings["common"] = self._grounded(
                    self.lo,
                    sum(grdr.get(x, 0.0) for x in (self.hi, self.lo)),
                    any(gicbd.get(x, 0) for x in self.buses),
                    "common",
                )
            others = [x for x in self.buses if x not in (self.hi, self.lo)]
        for bus_id in others:
            if self.codes.get(bus_id) == "YN":
                windings[bus_id] = self._grounded(
                    bus_id, grdr.get(bus_id, 0.0), bool(gicbd.get(bus_id, 0)), f"w{bus_id}"
                )
        return {
            "label": self.label,
            "buses": (self.t["i"], self.t["j"], self.t["k"]),
            "ckt": self.t["ckt"],
            "hi": self.hi,
            "lo": self.lo,
            "ratio": self.ratio,
            "codes": dict(self.codes),
            "assumed": self.assumed,
            "kind": "auto" if self.auto else "normal",
            "kfactor": self.gx.get("kfactor", 0.0),
            "windings": windings,
        }


def read(
    raw_path: str | Path,
    gic_path: str | Path,
    *,
    rg_rule: str | float = "regression",
    rg_ohm: Mapping[int, float] | None = None,
    min_line_length_km: float = 1.0,
) -> MatpowerGMDCase:
    """Build the DC network of a PSS/E ``.raw`` + ``.gic`` pair.

    Parameters
    ----------
    raw_path : str or pathlib.Path
        PSS/E revision-33 power-flow case.
    gic_path : str or pathlib.Path
        Version-3 GIC data file for the same case.
    rg_rule : {"regression", "pmgmd"} or float, default "regression"
        Grounding resistance for a substation whose ``RG`` is missing or zero.
        ``"regression"`` is the piecewise-linear conductance PowerModelsGMD
        fits to PowerWorld's estimate (``G = 0.4778·n + 1.6841`` S up to
        230 kV, ``0.73·n + 4.2131`` S above, ``n`` buses in the substation);
        on UIUC150 it is within 2.5 % of the values PowerWorld used.
        ``"pmgmd"`` is the flat 0.1 Ω PowerModelsGMD applies in practice; a
        number is used as is. Each such substation is flagged
        ``rg_status = "assumed"`` and an
        :class:`~geopulse.exceptions.AssumptionWarning` is issued.
    rg_ohm : mapping of int to float, optional
        Grounding resistance in ohms by substation number; overrides both the
        file and ``rg_rule`` (``rg_status = "override"``).
    min_line_length_km : float, default 1.0
        Lines shorter than this get no induced voltage.

    Returns
    -------
    MatpowerGMDCase
        DC nodes and branches ready for
        :class:`~geopulse.network.powergrid.PowerGridNetwork`. ``meta`` holds
        the source format, the rules used, every assumption made and the
        transformer list :func:`effective_gic` needs.

    Raises
    ------
    DataError
        On malformed or unsupported input.

    Examples
    --------
    >>> from geopulse.network.powergrid import PowerGridNetwork  # doctest: +SKIP
    >>> case = read("uiuc150bus.raw", "uiuc150bus.gic")  # doctest: +SKIP
    >>> net = PowerGridNetwork(case)  # doctest: +SKIP
    """
    raw = read_raw(raw_path)
    gic = read_gic(gic_path)
    log.info("building DC network from %s + %s", raw.source_path, gic.source_path)
    b = _Builder(raw, gic)
    b.check_bus_map()
    b.substations(rg_rule, rg_ohm or {})
    b.buses()
    b.lines(min_line_length_km)
    for t in raw.transformers:
        b.transformer(t)
    b.implicit_gsus()
    b.ties()
    _warn_assumptions(raw.source_path.name, rg_rule, b.assumptions)

    return MatpowerGMDCase(
        source_path=raw.source_path,
        n_dc_nodes=len(b.nodes),
        dc_nodes=b.nodes,
        dc_branches=b.branches,
        bus_latlon={bus_id: b.latlon(bus_id) for bus_id in raw.buses},
        ac_bus_kv={k: v["kv"] for k, v in raw.buses.items()},
        ac_branches=[
            {"f": ln["i"], "t": ln["j"], "rateA": 0.0, "ratio": 0.0, "status": ln["status"]}
            for ln in raw.lines
        ],
        meta={
            "source_format": "psse_raw33+gic3",
            "gic_path": str(gic.source_path),
            "rg_rule": rg_rule,
            "min_line_length_km": min_line_length_km,
            "assumptions": b.assumptions,
            "transformers": b.transformers,
            "three_phase_equivalent": True,
        },
    )


def _warn_assumptions(name: str, rg_rule: str | float, assumptions: list[dict[str, Any]]) -> None:
    """Log and warn once about assumed grounding and winding configurations."""
    n_rg = sum(1 for a in assumptions if a["what"] == "substation_rg")
    n_cfg = sum(1 for a in assumptions if a["what"] == "vector_group")
    if n_rg or n_cfg:
        msg = (
            f"{name}: assumed grounding resistance for {n_rg} substation(s) "
            f"(rule {rg_rule!r}) and the winding configuration of {n_cfg} transformer(s)"
        )
        log.warning(msg)
        warnings.warn(msg, AssumptionWarning, stacklevel=3)


def effective_gic(case: MatpowerGMDCase, result: Any) -> dict[str, float]:
    """Effective GIC per transformer, in amperes **per phase**.

    Uses PowerWorld's definition (``GICXFIEffective1``): for a normal unit
    ``|Σ I_w · kV_w / kV_H|`` over its grounded windings, for an
    autotransformer ``|((n − 1) · I_s + I_c) / n|`` with ``I_s`` the series
    current (high to low bus) and ``I_c`` the common current (low bus to
    neutral).

    Parameters
    ----------
    case : MatpowerGMDCase
        Case built by :func:`read`.
    result : SolverResult
        Solution of a :class:`~geopulse.network.powergrid.PowerGridNetwork`
        built from ``case``.

    Returns
    -------
    dict of str to float
        ``label -> I_eff`` (A per phase); labels are ``"I_J_K_CKT"``.
    """
    currents = dict(zip(result.branch_ids, np.asarray(result.branch_currents_A), strict=True))

    def per_phase(name: str | None) -> float:
        # Three-phase-equivalent current -> per phase; open branches carry 0.
        return float(currents.get(name, 0.0)) / 3.0 if name else 0.0

    out: dict[str, float] = {}
    for rec in case.meta.get("transformers", []):
        w = rec["windings"]
        if rec["kind"] == "auto":
            n = rec["ratio"]
            i_s, i_c = per_phase(w.get("series")), per_phase(w.get("common"))
            out[rec["label"]] = abs(((n - 1.0) * i_s + i_c) / n)
        else:
            kv, hi = case.ac_bus_kv, rec["hi"]
            out[rec["label"]] = abs(sum(per_phase(nm) * kv[bus] / kv[hi] for bus, nm in w.items()))
    return out


#: Alias matching the ``read_matpower_gmd`` naming.
read_psse_gic = read
