"""An opened line must be truly open: no source, no current, node voltages as if it never existed.

``NAMSolver`` reads ``[Y^n]`` as the record of which lines are in service, so the
documented workflow ``NAMSolver().solve(net, open_line(Y, ...), Z, V_th)`` works.
"""

from __future__ import annotations

import pathlib

import numpy as np
import pytest

from geopulse.network.base import Branch, ConductorNetwork, Node
from geopulse.network.helpers import add_tie, open_line
from geopulse.network.pipeline import PipelineNetwork, PipelineParameters
from geopulse.network.powergrid import PowerGridNetwork
from geopulse.solver.nam import NAMSolver, in_service_conductances

EPRI21 = pathlib.Path(__file__).resolve().parents[3] / "benchmarks" / "horton2012" / "epri21.m"


class Net(ConductorNetwork):
    """A network given as (id, from, to, R) branches between earthed nodes."""

    def __init__(self, names, branches, z_earth=10.0):
        self._nodes = [Node(n, 0.0, 0.0, z_earth) for n in names]
        self._branches = [Branch(i, f, t, r, 1.0) for i, f, t, r in branches]
        self._idx = {n: k for k, n in enumerate(names)}

    def get_nodes(self):
        return self._nodes

    def get_branches(self):
        return self._branches

    def assemble_network_admittance(self):
        y = np.zeros((len(self._nodes),) * 2)
        for b in self._branches:
            i, j, g = self._idx[b.from_node], self._idx[b.to_node], 1.0 / b.resistance_Ohm
            y[i, i] += g
            y[j, j] += g
            y[i, j] -= g
            y[j, i] -= g
        return y

    def assemble_earthing_impedance(self):
        return np.diag([n.earthing_impedance_Ohm for n in self._nodes])

    def compute_thevenin_voltages(self, ex_Vm, ey_Vm, **kwargs):
        raise NotImplementedError

    @classmethod
    def from_file(cls, path):
        raise NotImplementedError


TRIANGLE = [("ab", "A", "B", 1.0), ("bc", "B", "C", 2.0), ("ac", "A", "C", 4.0)]
V_TH = np.array([100.0, 50.0, 80.0])


def solve(net, y, vth):
    return NAMSolver().solve(net, y, net.assemble_earthing_impedance(), np.asarray(vth, float))


class TestOpenedLineIsTrulyOpen:
    def test_carries_no_current(self):
        net = Net("ABC", TRIANGLE)
        y_open = open_line(net.assemble_network_admittance(), 0, 2, line_conductance_S=1 / 4.0)
        result = solve(net, y_open, V_TH)
        assert result.branch_currents_A[2] == 0.0

    def test_same_answer_as_a_network_that_never_had_the_line(self):
        full = Net("ABC", TRIANGLE)
        y_open = open_line(full.assemble_network_admittance(), 0, 2, line_conductance_S=1 / 4.0)
        opened = solve(full, y_open, V_TH)

        never = Net("ABC", TRIANGLE[:2])
        reference = solve(never, never.assemble_network_admittance(), V_TH[:2])

        np.testing.assert_allclose(opened.node_voltages_V, reference.node_voltages_V, atol=1e-12)
        np.testing.assert_allclose(opened.branch_currents_A[:2], reference.branch_currents_A)

    def test_the_opened_lines_source_no_longer_drives_the_nodes(self):
        """Before the fix the node voltages included g * V_th of the opened line."""
        full = Net("ABC", TRIANGLE)
        y_open = open_line(full.assemble_network_admittance(), 0, 2, line_conductance_S=1 / 4.0)
        huge = V_TH.copy()
        huge[2] = 1.0e6  # a wild source on the opened line must change nothing
        a = solve(full, y_open, V_TH).node_voltages_V
        b = solve(full, y_open, huge).node_voltages_V
        np.testing.assert_allclose(a, b, atol=1e-9)

    def test_unedited_matrix_is_unchanged(self):
        net = Net("ABC", TRIANGLE)
        y = net.assemble_network_admittance()
        baseline = solve(net, y, V_TH)
        assert baseline.branch_currents_A[2] != 0.0
        again = solve(net, y.copy(), V_TH)
        np.testing.assert_array_equal(again.branch_currents_A, baseline.branch_currents_A)

    def test_kirchhoff_current_balance_at_every_node(self):
        net = Net("ABC", TRIANGLE)
        y_open = open_line(net.assemble_network_admittance(), 0, 2, line_conductance_S=1 / 4.0)
        r = solve(net, y_open, V_TH)
        ground = r.node_voltages_V / 10.0  # current into the earth at each node
        inflow = np.array(
            [
                -r.branch_currents_A[0],
                r.branch_currents_A[0] - r.branch_currents_A[1],
                r.branch_currents_A[1],
            ]
        )
        np.testing.assert_allclose(inflow, ground, atol=1e-9)


class TestParallelLines:
    PARALLEL = [("one", "A", "B", 1.0), ("two", "A", "B", 1.0), ("bc", "B", "C", 2.0)]

    def test_opening_one_of_two_equal_parallel_lines(self):
        net = Net("ABC", self.PARALLEL)
        y = open_line(net.assemble_network_admittance(), 0, 1, line_conductance_S=1.0)
        opened = solve(net, y, [100.0, 100.0, 50.0])
        single = Net("ABC", [("one", "A", "B", 1.0), ("bc", "B", "C", 2.0)])
        ref = solve(single, single.assemble_network_admittance(), [100.0, 50.0])
        np.testing.assert_allclose(opened.node_voltages_V, ref.node_voltages_V, atol=1e-12)
        assert opened.branch_currents_A[0] + opened.branch_currents_A[1] == pytest.approx(
            ref.branch_currents_A[0]
        )

    def test_opening_both_leaves_nothing(self):
        net = Net("ABC", self.PARALLEL)
        y = open_line(net.assemble_network_admittance(), 0, 1, 1.0)
        y = open_line(y, 0, 1, 1.0)
        r = solve(net, y, [100.0, 100.0, 50.0])
        np.testing.assert_array_equal(r.branch_currents_A[:2], [0.0, 0.0])


class TestTiesAreNotSources:
    def test_a_tie_parallel_to_a_line_does_not_inflate_that_lines_source(self):
        net = Net("ABC", TRIANGLE)
        y = add_tie(net.assemble_network_admittance(), 0, 1, resistance_Ohm=0.5)
        r = solve(net, y, V_TH)
        # Reference: dense solve with the tie in [Y] but the sources of the real branches only.
        j = np.zeros(3)
        for (_, f, t, res), v in zip(TRIANGLE, V_TH, strict=True):
            i, k = "ABC".index(f), "ABC".index(t)
            j[i] -= v / res
            j[k] += v / res
        ref = np.linalg.solve(y + np.diag(np.full(3, 0.1)), j)
        np.testing.assert_allclose(r.node_voltages_V, ref, atol=1e-9)


class TestInServiceConductances:
    ENDS = np.array([[0, 1], [1, 2]])
    G = np.array([2.0, 1.0])

    def y(self, g_ab, g_bc):
        return np.array([[g_ab, -g_ab, 0.0], [-g_ab, g_ab + g_bc, -g_bc], [0.0, -g_bc, g_bc]])

    def test_unedited_is_returned_exactly(self):
        out = in_service_conductances(self.y(2.0, 1.0), self.ENDS, self.G)
        np.testing.assert_array_equal(out, self.G)
        assert out is not self.G

    def test_removed_pair_is_zero(self):
        np.testing.assert_array_equal(
            in_service_conductances(self.y(0.0, 1.0), self.ENDS, self.G), [0.0, 1.0]
        )

    def test_partial_removal_is_shared_in_proportion(self):
        out = in_service_conductances(self.y(1.0, 1.0), self.ENDS, self.G)
        np.testing.assert_allclose(out, [1.0, 1.0])

    def test_extra_conductance_never_increases_a_branch(self):
        out = in_service_conductances(self.y(5.0, 1.0), self.ENDS, self.G)
        np.testing.assert_array_equal(out, self.G)

    def test_rounding_noise_is_not_an_opening(self):
        out = in_service_conductances(self.y(2.0 * (1 - 1e-12), 1.0), self.ENDS, self.G)
        np.testing.assert_array_equal(out, self.G)

    def test_a_self_loop_is_left_alone(self):
        out = in_service_conductances(np.zeros((2, 2)), np.array([[1, 1]]), np.array([3.0]))
        np.testing.assert_array_equal(out, [3.0])


class TestShippedNetworksAreConsistent:
    """The fix must not touch networks whose matrices were not edited."""

    def _check(self, net):
        nodes = [n.node_id for n in net.get_nodes()]
        idx = {n: i for i, n in enumerate(nodes)}
        ends = np.array([(idx[b.from_node], idx[b.to_node]) for b in net.get_branches()])
        g = np.array([1.0 / b.resistance_Ohm for b in net.get_branches()])
        out = in_service_conductances(net.assemble_network_admittance(), ends, g)
        np.testing.assert_array_equal(out, g)

    def test_epri21(self):
        self._check(PowerGridNetwork.from_file(str(EPRI21)))

    def test_pipeline(self):
        params = PipelineParameters(
            length_m=100e3,
            series_impedance_Ohm_per_m=1e-4,
            shunt_admittance_S_per_m=1e-6,
            start_lat_deg=40.0,
            start_lon_deg=-90.0,
            end_lat_deg=40.0,
            end_lon_deg=-89.0,
            n_segments=10,
        )
        self._check(PipelineNetwork(params))
