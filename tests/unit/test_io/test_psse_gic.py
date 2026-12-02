"""Tests for :mod:`geopulse.io.psse_gic` on a small synthetic case.

The case has three substations:

* S1 (RG = 0.2 Ω given): 500 kV bus 1, 230 kV bus 2, 13.8 kV generator bus 3;
  a 500/230 kV auto (``YNa0`` given) and a 500/13.8 kV GSU (blank, assumed).
* S2 (RG = 0, assumed): a 500/230/13.8 kV three-winding unit, buses 4, 5, 6
  (blank vector group, assumed auto with a delta tertiary).
* S3 (RG = 0, overridden in some tests): 230 kV generator bus 7, which gets an
  implicit GSU; it is 0.5 km from S2.
"""

from __future__ import annotations

import warnings
from pathlib import Path

import numpy as np
import pytest

from geopulse.exceptions import AssumptionWarning, DataError
from geopulse.io.psse_gic import (
    R_TIE_OHM,
    default_vector_group,
    effective_gic,
    parse_vector_group,
    read,
    read_gic,
    read_raw,
    winding_resistances,
)
from geopulse.network.powergrid import PowerGridNetwork
from geopulse.solver.nam import NAMSolver

RAW = """0,   100.00, 33, 0, 0, 60.00     / synthetic test case
TEST CASE
LINE 3
    1,'BUS1', 500.0000,1,   1,   1,   1,1.0,0.0, 1.1, 0.9, 1.1, 0.9
    2,'BUS2', 230.0000,1,   1,   1,   1,1.0,0.0, 1.1, 0.9, 1.1, 0.9
    3,'GEN3',  13.8000,2,   1,   1,   1,1.0,0.0, 1.1, 0.9, 1.1, 0.9
    4,'BUS4', 500.0000,1,   1,   1,   1,1.0,0.0, 1.1, 0.9, 1.1, 0.9
    5,'BUS5', 230.0000,1,   1,   1,   1,1.0,0.0, 1.1, 0.9, 1.1, 0.9
    6,'TER6',  13.8000,1,   1,   1,   1,1.0,0.0, 1.1, 0.9, 1.1, 0.9
    7,'GEN7', 230.0000,2,   1,   1,   1,1.0,0.0, 1.1, 0.9, 1.1, 0.9
0 / END OF BUS DATA, BEGIN LOAD DATA
    5,'1 ',1,   1,   1,   100.0,  10.0, 0.0, 0.0, 0.0, 0.0,   1,1, 0
0 / END OF LOAD DATA, BEGIN FIXED SHUNT DATA
0 / END OF FIXED SHUNT DATA, BEGIN GENERATOR DATA
    3,'1 ', 500.0, 0.0, 100.0, -100.0,1.0, 0, 600.0, 0.0, 0.2, 0.0, 0.0,1.0,1, 100.0, 600.0, 0.0, 1,1.0
    7,'1 ', 100.0, 0.0, 100.0, -100.0,1.0, 0, 200.0, 0.0, 0.2, 0.0, 0.0,1.0,1, 100.0, 200.0, 0.0, 1,1.0
0 / END OF GENERATOR DATA, BEGIN BRANCH DATA
    1,     4,'1 ',1.00000E-3,1.0E-2,0.0, 1000.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 1,1, 0.0, 1,1.0
    2,     5,'1 ',2.00000E-3,2.0E-2,0.0, 1000.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 1,1, 0.0, 1,1.0
    5,     7,'1 ',1.00000E-3,1.0E-2,0.0, 1000.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 1,1, 0.0, 1,1.0
0 / END OF BRANCH DATA, BEGIN TRANSFORMER DATA
    1,     2,    0,'1 ',1,1,1,0.0,0.0,2,'            ', 1,   1,1.0
4.00000E-4,1.0E-2, 100.00
1.0,500.000,0.0,1000.0,0.0,0.0, 0, 0,1.1,0.9,1.1,0.9,33, 0, 0.0, 0.0, 0.0
1.0,230.000
    1,     3,    0,'1 ',1,1,1,0.0,0.0,2,'            ', 1,   1,1.0
6.00000E-4,1.0E-2, 100.00
1.0,500.000,0.0,600.0,0.0,0.0, 0, 0,1.1,0.9,1.1,0.9,33, 0, 0.0, 0.0, 0.0
1.0, 13.800
    4,     5,    6,'1 ',1,1,1,0.0,0.0,2,'            ', 1,   1,1.0
2.00000E-3,1.0E-2, 100.00,4.00000E-3,1.0E-2, 100.00,3.00000E-3,1.0E-2, 100.00,1.0,0.0
1.0,500.000,0.0,1000.0,0.0,0.0, 0, 0,1.1,0.9,1.1,0.9,33, 0, 0.0, 0.0, 0.0
1.0,230.000
1.0, 13.800
0 / END OF TRANSFORMER DATA, BEGIN AREA DATA
0 / END OF AREA DATA
Q
"""

GIC_TEMPLATE = """GICFILEVRSN=3
 1,'S1',0, 35.0000,-85.0000,   0.200,''
 2,'S2',0, 35.0000,-84.0000,   0.000,''
 3,'S3',0, 35.0045,-84.0000,   0.000,''
0 / End of Substation data, Begin Bus Substation Data
 1,1
 2,1
 3,1
 4,2
 5,2
 6,2
 7,3
0 / End of Bus Substation Data, Begin Transformer Data
 1, 2, 0,'1', {wri}, 0.0, 0.0,{bdi},0,0,'YNa0', 0, 1.0,{grdri},0,0,0
{extra_xf}0 / End of Transformer Data, Begin Bus Fixed Shunt Data
0 / End of Bus Fixed Shunt Data, Begin Branch Data
 2, 5,'1',{rbrn}, {indvp}, , {rlnshi}, 0
0 / End of Branch Data, Begin User Earth Model Data
0 / End of User Earth Model Data
"""


def _write(tmp_path: Path, raw: str = RAW, **gic_fields: object) -> tuple[Path, Path]:
    fields = {
        "wri": 0.0,
        "bdi": 0,
        "grdri": 0.0,
        "extra_xf": "",
        "rbrn": 0.0,
        "indvp": 0.0,
        "rlnshi": 0.0,
    }
    fields.update(gic_fields)
    raw_p = tmp_path / "case.raw"
    gic_p = tmp_path / "case.gic"
    raw_p.write_text(raw)
    gic_p.write_text(GIC_TEMPLATE.format(**fields))
    return raw_p, gic_p


def _read(tmp_path: Path, raw: str = RAW, *, read_kw: dict | None = None, **gic_fields: object):
    raw_p, gic_p = _write(tmp_path, raw, **gic_fields)
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", AssumptionWarning)
        return read(raw_p, gic_p, **(read_kw or {}))


def _branches(case) -> dict[str, dict]:
    return {b["name"]: b for b in case.dc_branches}


def _nodes(case) -> dict[str, dict]:
    return {n["name"]: n for n in case.dc_nodes}


# ------------------------------------------------------------------ parsing


def test_read_raw_sections(tmp_path):
    raw_p, _ = _write(tmp_path)
    raw = read_raw(raw_p)
    assert raw.base_mva == 100.0
    assert sorted(raw.buses) == [1, 2, 3, 4, 5, 6, 7]
    assert raw.buses[3]["kv"] == 13.8
    assert raw.loads == {5}
    assert [g["bus"] for g in raw.gens] == [3, 7]
    assert raw.gens[0]["mbase"] == 600.0
    assert len(raw.lines) == 3
    assert [(t["i"], t["j"], t["k"]) for t in raw.transformers] == [(1, 2, 0), (1, 3, 0), (4, 5, 6)]
    assert raw.transformers[2]["r_pu"] == pytest.approx({"ij": 2e-3, "jk": 4e-3, "ki": 3e-3})


def test_read_gic_sections(tmp_path):
    _, gic_p = _write(tmp_path, rbrn=3.0)
    gic = read_gic(gic_p)
    assert gic.substations[1] == {"name": "S1", "lat": 35.0, "lon": -85.0, "rg": 0.2}
    assert gic.bus_substation[7] == 3
    xf = gic.transformers[(frozenset({1, 2}), "1")]
    assert xf["vecgrp"] == "YNa0"
    assert gic.branches[(frozenset({2, 5}), "1")]["rbrn"] == 3.0


def test_rejects_other_raw_revisions(tmp_path):
    with pytest.raises(DataError, match="revision 34"):
        _read(tmp_path, RAW.replace("100.00, 33,", "100.00, 34,", 1))


def test_rejects_wrong_gic_version(tmp_path):
    raw_p, gic_p = _write(tmp_path)
    gic_p.write_text(gic_p.read_text().replace("GICFILEVRSN=3", "GICFILEVRSN=2"))
    with pytest.raises(DataError, match="version-3"):
        read(raw_p, gic_p)


def test_rejects_bus_without_substation(tmp_path):
    raw_p, gic_p = _write(tmp_path)
    gic_p.write_text(gic_p.read_text().replace(" 7,3\n", ""))
    with pytest.raises(DataError, match="no substation"):
        read(raw_p, gic_p)


def test_rejects_user_induced_voltage(tmp_path):
    with pytest.raises(DataError, match="induced voltages"):
        _read(tmp_path, indvp=12.0)


def test_missing_files(tmp_path):
    with pytest.raises(DataError):
        read_raw(tmp_path / "nope.raw")
    with pytest.raises(DataError):
        read_gic(tmp_path / "nope.gic")


# ------------------------------------------------------------------ rules


def test_parse_vector_group():
    assert parse_vector_group("YNyn0") == ["YN", "YN"]
    assert parse_vector_group("YNa0d1") == ["YN", "A", "D"]
    assert parse_vector_group("Dyn1") == ["D", "YN"]
    with pytest.raises(DataError, match="Zigzag"):
        parse_vector_group("YNzn1")


@pytest.mark.parametrize(
    ("hi", "lo", "gen", "load", "three", "expected"),
    [
        (500.0, 13.8, True, False, False, ("YN", "D", None)),  # GSU
        (230.0, 13.8, False, True, False, ("D", "YN", None)),  # distribution step-down
        (345.0, 13.8, False, False, False, ("YN", "D", None)),  # >= 300 kV to LV
        (500.0, 230.0, False, True, False, ("YN", "A", None)),  # auto, load bus ignored
        (500.0, 100.0, False, False, False, ("YN", "YN", None)),  # ratio > 4: not an auto
        (230.0, 230.0, False, False, False, ("YN", "YN", None)),  # 1:1 is not an auto
        (500.0, 230.0, False, False, True, ("YN", "A", "D")),  # implied delta tertiary
        (34.5, 13.8, False, False, False, ("YN", "YN", None)),  # both below 50 kV
    ],
)
def test_default_vector_group(hi, lo, gen, load, three, expected):
    got = default_vector_group(hi, lo, lo_is_gen=gen, lo_is_load=load, three_winding=three)
    assert got == expected


def test_winding_resistances():
    # 500/230 kV, 0.0004 pu pair resistance: Z_hi = 2500 ohm.
    r_s, r_c = winding_resistances(2e-4, 2e-4, 500.0, 230.0, 100.0, auto=True)
    assert r_s == pytest.approx(0.5)
    assert r_c == pytest.approx(0.5 / (500 / 230 - 1) ** 2)
    r_h, r_l = winding_resistances(2e-4, 2e-4, 500.0, 230.0, 100.0, auto=False)
    assert r_l == pytest.approx(0.5 / (500 / 230) ** 2)
    assert winding_resistances(0.0, 0.0, 500.0, 13.8, 100.0, auto=False) == (0.25, 0.25)


# ------------------------------------------------------------------ network


def test_nodes_and_grounding(tmp_path):
    case = _read(tmp_path, read_kw={"rg_rule": "pmgmd", "rg_ohm": {3: 0.5}})
    n = _nodes(case)
    assert [k for k in n if k.startswith("dc_sub")] == ["dc_sub1", "dc_sub2", "dc_sub3"]
    assert n["dc_sub1"]["rg_status"] == "given"
    assert n["dc_sub1"]["g_gnd_S"] == pytest.approx(5.0)
    assert n["dc_sub2"]["rg_status"] == "assumed"
    assert n["dc_sub2"]["rg_ohm"] == pytest.approx(0.1)
    assert n["dc_sub3"]["rg_status"] == "override"
    assert n["dc_sub3"]["rg_ohm"] == 0.5
    assert n["dc_bus4"]["g_gnd_S"] == 0.0
    assert case.meta["source_format"] == "psse_raw33+gic3"


def test_regression_rule_is_the_default(tmp_path):
    case = _read(tmp_path)
    sub2 = _nodes(case)["dc_sub2"]
    # Three buses, highest 500 kV: G = 0.73 * 3 + 4.2131 S.
    assert sub2["rg_ohm"] == pytest.approx(1.0 / (0.73 * 3 + 4.2131))
    sub3 = _nodes(case)["dc_sub3"]
    assert sub3["rg_ohm"] == pytest.approx(1.0 / (0.4778 * 1 + 1.6841))


def test_assumption_warning(tmp_path):
    raw_p, gic_p = _write(tmp_path)
    with pytest.warns(AssumptionWarning, match=r"2 substation\(s\).*2 transformer\(s\)"):
        read(raw_p, gic_p)


def test_lines(tmp_path):
    case = _read(tmp_path)
    br = _branches(case)
    line = br["dc_line_1_4_1"]
    assert line["resistance_Ohm"] == pytest.approx(1e-3 * 500**2 / 300)
    assert line["length_km"] == pytest.approx(91.3, abs=0.5)  # 1 degree of longitude at 35 N
    assert line["coupled"] is True
    short = br["dc_line_5_7_1"]
    assert short["length_km"] < 1.0
    assert short["coupled"] is False


def test_rbrn_overrides_line_resistance(tmp_path):
    case = _read(tmp_path, rbrn=3.0)
    assert _branches(case)["dc_line_2_5_1"]["resistance_Ohm"] == pytest.approx(1.0)


def test_line_end_shunt_grounds_the_bus(tmp_path):
    case = _read(tmp_path, rlnshi=6.0)
    assert _nodes(case)["dc_bus2"]["g_gnd_S"] == pytest.approx(0.5)


def test_auto_and_gsu_windings(tmp_path):
    case = _read(tmp_path)
    br = _branches(case)
    n = {r["row"]: r["name"] for r in case.dc_nodes}
    series, common = br["dc_xf_1_2_0_1_series"], br["dc_xf_1_2_0_1_common"]
    assert (n[series["from_row"]], n[series["to_row"]]) == ("dc_bus1", "dc_bus2")
    assert (n[common["from_row"]], n[common["to_row"]]) == ("dc_bus2", "dc_sub1")
    r_s, r_c = winding_resistances(2e-4, 2e-4, 500.0, 230.0, 100.0, auto=True)
    assert series["resistance_Ohm"] == pytest.approx(r_s / 3)
    assert common["resistance_Ohm"] == pytest.approx(r_c / 3)
    # Blank GSU: assumed YN on 500 kV, delta on the generator side.
    gsu = [b for b in br if b.startswith("dc_xf_1_3_0_1")]
    assert gsu == ["dc_xf_1_3_0_1_w1"]
    assert br[gsu[0]]["resistance_Ohm"] == pytest.approx(2500 * 3e-4 / 3)
    rec = {r["label"]: r for r in case.meta["transformers"]}
    assert rec["1_2_0_1"]["assumed"] is False
    assert rec["1_3_0_1"]["assumed"] is True


def test_three_winding_auto_with_delta_tertiary(tmp_path):
    case = _read(tmp_path)
    br = _branches(case)
    names = sorted(b for b in br if b.startswith("dc_xf_4_5_6"))
    assert names == ["dc_xf_4_5_6_1_common", "dc_xf_4_5_6_1_series"]
    # Star equivalent: R_I = (2 + 3 - 4)/2 = 0.5e-3, R_J = (2 + 4 - 3)/2 = 1.5e-3 pu.
    r_s, r_c = winding_resistances(0.5e-3, 1.5e-3, 500.0, 230.0, 100.0, auto=True)
    assert br["dc_xf_4_5_6_1_series"]["resistance_Ohm"] == pytest.approx(r_s / 3)
    assert br["dc_xf_4_5_6_1_common"]["resistance_Ohm"] == pytest.approx(r_c / 3)


def test_three_winding_grounded_wye_uses_star_resistances(tmp_path):
    extra = " 4, 5, 6,'1', 0.0, 0.0, 0.0,0,0,0,'YNyn0yn0', 0, 1.0,0,0,0,0\n"
    case = _read(tmp_path, extra_xf=extra)
    br = _branches(case)
    assert sorted(b for b in br if b.startswith("dc_xf_4_5_6")) == [
        "dc_xf_4_5_6_1_w4",
        "dc_xf_4_5_6_1_w5",
        "dc_xf_4_5_6_1_w6",
    ]
    assert br["dc_xf_4_5_6_1_w6"]["resistance_Ohm"] == pytest.approx(13.8**2 / 100 * 2.5e-3 / 3)


def test_given_winding_resistance_and_neutral_resistor(tmp_path):
    case = _read(tmp_path, wri=0.9, grdri=0.05)
    br = _branches(case)
    assert br["dc_xf_1_2_0_1_series"]["resistance_Ohm"] == pytest.approx(0.3)
    r_s, r_c = winding_resistances(2e-4, 2e-4, 500.0, 230.0, 100.0, auto=True)
    assert br["dc_xf_1_2_0_1_common"]["resistance_Ohm"] == pytest.approx(r_c / 3 + 0.05)


def test_blocking_device_opens_the_neutral(tmp_path):
    case = _read(tmp_path, bdi=1)
    br = _branches(case)
    assert br["dc_xf_1_2_0_1_common"]["status"] == 0
    assert br["dc_xf_1_2_0_1_series"]["status"] == 1


def test_implicit_gsu_and_ties(tmp_path):
    case = _read(tmp_path)
    br = _branches(case)
    # Generator on 230 kV bus 7 (MBASE 200): R = 230 / (120 * 200).
    assert br["dc_gsu_7_1"]["resistance_Ohm"] == pytest.approx(230 / 24000)
    assert "dc_gsu_3_1" not in br  # 13.8 kV generator has an explicit GSU
    ties = [b for b in br if b.startswith("dc_tie_")]
    assert len(ties) == 7
    assert all(br[t]["resistance_Ohm"] == R_TIE_OHM for t in ties)


def test_solve_and_effective_gic(tmp_path):
    case = _read(tmp_path)
    net = PowerGridNetwork(case)
    v_th = net.compute_thevenin_voltages(ex_Vm=1e-3, ey_Vm=0.0)
    names = [b.branch_id for b in net.get_branches()]
    vth = dict(zip(names, v_th, strict=True))
    assert vth["dc_line_1_4_1"] == pytest.approx(91.3, abs=0.5)  # 1 V/km over ~91 km
    assert vth["dc_line_5_7_1"] == 0.0  # shorter than 1 km
    assert vth["dc_xf_1_2_0_1_series"] == 0.0
    res = NAMSolver().solve(
        net, net.assemble_network_admittance(), net.assemble_earthing_impedance(), v_th
    )
    current = dict(zip(res.branch_ids, res.branch_currents_A, strict=True))
    ieff = effective_gic(case, res)
    assert set(ieff) == {"1_2_0_1", "1_3_0_1", "4_5_6_1"}
    assert ieff["1_3_0_1"] == pytest.approx(abs(current["dc_xf_1_3_0_1_w1"]) / 3)
    n = 500 / 230
    i_s = current["dc_xf_1_2_0_1_series"] / 3
    i_c = current["dc_xf_1_2_0_1_common"] / 3
    assert ieff["1_2_0_1"] == pytest.approx(abs(((n - 1) * i_s + i_c) / n))
    assert ieff["1_2_0_1"] > 0.0
    # Current is conserved: what enters the ground at S1 leaves at S2 and S3.
    v = dict(zip(res.node_ids, res.node_voltages_V, strict=True))
    g = {d["name"]: d["g_gnd_S"] for d in case.dc_nodes}
    total = sum(v[k] * g[k] for k in g)
    assert total == pytest.approx(0.0, abs=1e-9)


def test_from_psse(tmp_path):
    raw_p, gic_p = _write(tmp_path)
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", AssumptionWarning)
        net = PowerGridNetwork.from_psse(str(raw_p), str(gic_p), rg_rule=0.3)
    assert len(net.get_nodes()) == 10
    z = np.diag(net.assemble_earthing_impedance())
    assert z[1] == pytest.approx(0.3)  # dc_sub2, assumed
