"""Pipeline DSTL: pipe-to-soil voltage along a buried pipeline.

Question: how large is the pipe-to-soil voltage along a 100 km buried steel pipeline in a uniform 1 V/km eastward electric field, and does the network solver agree with the closed-form distributed-source transmission-line (DSTL) solution?

Input: a pipeline of 40 equivalent-pi segments, solved with the NAM solver, and the analytic DSTL solution of Boteler (1997) overlaid on the same axes.

Expect: a profile that is antisymmetric about the midpoint, with its largest magnitude at the two ends, equal to (E/gamma) tanh(gamma L / 2). The script prints about 40.38 V analytic and 40.55 V from the network, a difference of 0.42 %. The script converts degrees to metres with a rounded 111 km per degree, which makes the pipe 100.46 km long; that accounts for almost all of the difference.

Output: ``outputs/examples/pipeline_dstl.png``.
"""

from __future__ import annotations

from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np

from geopulse.network.pipeline import (
    PipelineNetwork,
    PipelineParameters,
    pipe_to_soil_voltage_analytic,
)
from geopulse.solver.nam import NAMSolver
from geopulse.viz.style import PALETTE, apply_style, save

# 100 km pipeline, typical steel + degraded coating.
L_m = 100_000.0
z, y = 3e-4, 1e-6  # Ω/m, S/m
dlon = L_m / (111_000.0 * np.cos(np.radians(45.0)))
params = PipelineParameters(
    length_m=L_m,
    series_impedance_Ohm_per_m=z,
    shunt_admittance_S_per_m=y,
    start_lat_deg=45.0,
    start_lon_deg=-75.0,
    end_lat_deg=45.0,
    end_lon_deg=-75.0 + dlon,
    n_segments=40,
)
net = PipelineNetwork(params)
Y = net.assemble_network_admittance()
Z = net.assemble_earthing_impedance()
V_th = net.compute_thevenin_voltages(ex_Vm=1e-3, ey_Vm=0.0)  # 1 V/km east
result = NAMSolver().solve(net, Y, Z, V_th)

x_km = net.node_positions_m / 1000.0
V_analytic = pipe_to_soil_voltage_analytic(1e-3, L_m, z, y, net.node_positions_m)

apply_style()
fig, ax = plt.subplots(figsize=(8, 4))
ax.plot(x_km, np.abs(V_analytic), color=PALETTE["deep_blue"], lw=2, label="Closed-form DSTL")
ax.plot(
    x_km,
    np.abs(result.node_voltages_V),
    color=PALETTE["accent_red"],
    marker="o",
    ls="none",
    ms=4,
    label="Equivalent-π + LPM (40 seg)",
)
ax.set_xlabel("Along-pipe distance (km)")
ax.set_ylabel("|V_pipe-to-soil| (V)")
ax.set_title(f"DSTL pipeline: L = {L_m / 1000:.0f} km, E = 1 V/km east")
ax.legend()
ax.grid(alpha=0.3)
fig.tight_layout()

out = Path(__file__).resolve().parents[1] / "outputs" / "examples" / "pipeline_dstl.png"
out.parent.mkdir(parents=True, exist_ok=True)
save(fig, out)
print(f"wrote {out}")
print(
    f"peak |V|:  analytic {np.max(np.abs(V_analytic)):.2f} V, "
    f"network {np.max(np.abs(result.node_voltages_V)):.2f} V"
)
