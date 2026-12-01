"""The library's log lines: what each stage says at INFO, DEBUG and WARNING."""

from __future__ import annotations

import logging

import numpy as np
import pytest

from geopulse.devices.transformer import CoreType, saturation_harmonics
from geopulse.exceptions import TopologyError
from geopulse.solver.nam import solve_nam


class TestNamSolver:
    def test_singular_system_is_a_topology_error_with_a_hint(self, monkeypatch):
        def singular(*_a, **_k):
            raise np.linalg.LinAlgError("Singular matrix")

        monkeypatch.setattr(np.linalg, "solve", singular)
        Y = np.array([[1.0, -1.0], [-1.0, 1.0]])
        with pytest.raises(TopologyError, match="singular") as info:
            solve_nam(
                Y, np.diag([10.0, 10.0]), np.array([1.0]), np.array([[0, 1]]), np.array([1.0])
            )
        assert "earthing path" in str(info.value)
        assert isinstance(info.value.__cause__, np.linalg.LinAlgError)


class TestTransformerClamp:
    def test_beyond_the_table_warns(self, caplog):
        with caplog.at_level(logging.WARNING, logger="geopulse.devices.transformer"):
            saturation_harmonics(500.0, CoreType.SHELL_FORM)
        assert any("beyond the table range" in r.getMessage() for r in caplog.records)
        assert all(r.levelno == logging.WARNING for r in caplog.records)

    def test_inside_the_table_is_silent(self, caplog):
        with caplog.at_level(logging.DEBUG, logger="geopulse.devices.transformer"):
            saturation_harmonics(10.0, CoreType.SHELL_FORM)
        assert caplog.records == []


pp = pytest.importorskip("pandapower")


@pytest.fixture
def backend():
    from geopulse.acpf.pandapower_backend import PandapowerBackend

    net = pp.create_empty_network()
    b1 = pp.create_bus(net, vn_kv=138.0)
    b2 = pp.create_bus(net, vn_kv=138.0)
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


class TestCoupling:
    def test_info_lines_for_start_and_finish(self, backend, caplog):
        from geopulse.acpf.coupling import solve_coupled

        with caplog.at_level(logging.INFO, logger="geopulse.acpf"):
            solve_coupled([], [], backend)
        messages = [r.getMessage() for r in caplog.records]
        assert any("solve_coupled(single_pass)" in m and "0 transformer" in m for m in messages)
        assert any("done" in m and "AC converged=True" in m for m in messages)
        ours = [r for r in caplog.records if r.name.startswith("geopulse")]
        assert not any(r.levelno >= logging.WARNING for r in ours)

    def test_debug_adds_per_iteration_detail(self, backend, caplog):
        from geopulse.acpf.coupling import solve_coupled

        with caplog.at_level(logging.DEBUG, logger="geopulse.acpf"):
            solve_coupled([], [], backend, mode="iterated")
        assert any(r.getMessage().startswith("iteration 1:") for r in caplog.records)
        assert any("pandapower runpp converged" in r.getMessage() for r in caplog.records)

    def test_non_convergence_warns_and_is_not_an_exception(self, backend, caplog):
        import pandapower as pandapower_mod

        from geopulse.acpf.coupling import solve_coupled

        backend._net.load.loc[:, "p_mw"] = 1.0e6  # unservable: the AC power flow diverges
        with caplog.at_level(logging.WARNING, logger="geopulse.acpf"):
            result = solve_coupled([], [], backend)
        assert pandapower_mod is pp
        assert result.acpf.converged is False
        warnings_ = [r.getMessage() for r in caplog.records if r.levelno == logging.WARNING]
        assert any("did not converge" in m for m in warnings_)
