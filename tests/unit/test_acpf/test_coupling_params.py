"""``solve_coupled`` takes its defaults from the layered parameters."""

from __future__ import annotations

import warnings

import pytest

pytest.importorskip("pandapower")

import pandapower as pp

from geopulse.acpf.coupling import TransformerContribution, solve_coupled
from geopulse.acpf.pandapower_backend import PandapowerBackend
from geopulse.config import load_parameters
from geopulse.devices.transformer import CoreType
from geopulse.exceptions import AssumptionWarning, ConfigurationError
from geopulse.network.loads import TripCapableLoad


@pytest.fixture
def backend():
    net = pp.create_empty_network()
    b1 = pp.create_bus(net, vn_kv=138.0, name="slack")
    b2 = pp.create_bus(net, vn_kv=138.0, name="load_bus")
    pp.create_ext_grid(net, b1)
    pp.create_line_from_parameters(
        net,
        b1,
        b2,
        length_km=10.0,
        r_ohm_per_km=0.1,
        x_ohm_per_km=0.4,
        c_nf_per_km=10.0,
        max_i_ka=1.0,
    )
    pp.create_load(net, b2, p_mw=10.0, q_mvar=2.0)
    be = PandapowerBackend()
    be.build(network=None, ac_case=net)
    return be


@pytest.fixture
def xfmr():
    return [
        TransformerContribution(
            transformer_id="T1",
            bus_id="load_bus",
            neutral_gic_A=30.0,
            core_type=CoreType.SHELL_FORM,
        )
    ]


@pytest.fixture
def stiff_load():
    return TripCapableLoad(
        bus_id="load_bus",
        p_mw=10.0,
        q_mvar=2.0,
        v_trip_pu=0.99,
        v_trip_delay_s=0.0,
        reconnect_v_pu=1.5,
        reconnect_delay_s=1e6,
    )


def test_mode_defaults_to_the_parameter(backend, xfmr, caplog):
    ps = load_parameters(overrides={"acpf.mode": "iterated"})
    with caplog.at_level("INFO", logger="geopulse.acpf"):
        solve_coupled(xfmr, [], backend, params=ps)
    assert any("solve_coupled(iterated)" in r.getMessage() for r in caplog.records)


def test_max_iter_defaults_to_the_parameter(backend, xfmr, stiff_load):
    ps = load_parameters(overrides={"acpf.mode": "iterated", "acpf.max_iter": 1})
    result = solve_coupled(xfmr, [stiff_load], backend, params=ps)
    assert result.iterations == 1


def test_an_explicit_argument_beats_the_parameter(backend, xfmr, caplog):
    ps = load_parameters(overrides={"acpf.mode": "iterated"})
    with caplog.at_level("INFO", logger="geopulse.acpf"):
        solve_coupled(xfmr, [], backend, mode="single_pass", params=ps)
    assert any("solve_coupled(single_pass)" in r.getMessage() for r in caplog.records)


def test_unchanged_defaults_reproduce_the_old_behaviour(backend, xfmr):
    result = solve_coupled(xfmr, [], backend)
    assert result.iterations == 1
    assert result.delta_q_mvar["load_bus"] == pytest.approx(0.8 * 30.0 / 3.0)


def test_placeholder_k_warns_and_names_the_parameter(backend, xfmr):
    with pytest.warns(AssumptionWarning, match=r"devices\.k_shell_form_Mvar_per_A"):
        solve_coupled(xfmr, [], backend)


def test_strict_policy_aborts_a_study_that_uses_placeholders(backend, xfmr):
    strict = load_parameters(overrides={"policy.assumed": "error"})
    with pytest.raises(ConfigurationError, match="assumed placeholder"):
        solve_coupled(xfmr, [], backend, params=strict)


def test_calibrated_values_run_clean_under_the_strict_policy(backend, tmp_path):
    table = tmp_path / "t.toml"
    table.write_text(
        "[shell_form]\nbreakpoints_A = [0.0, 50.0]\norder_2_pct = [0.0, 10.0]\n", encoding="utf-8"
    )
    ps = load_parameters(
        overrides={
            "policy.assumed": "error",
            "devices.k_shell_form_Mvar_per_A": 0.9,
            "devices.harmonic_table_path": str(table),
        }
    )
    xfmr = [TransformerContribution("T1", "load_bus", 30.0, CoreType.SHELL_FORM)]
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        result = solve_coupled(xfmr, [], backend, params=ps)
    assert result.delta_q_mvar["load_bus"] == pytest.approx(0.9 * 10.0)
