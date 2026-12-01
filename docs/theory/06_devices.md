# 06. Devices: transformers, harmonics and blockers

:::{warning}
**Alpha release: check before you use it.** GeoPulse is {term}`alpha software <alpha release>`: the equations, parameter values and results in these pages are not independently verified, some parameters are placeholders, and the models and API **will change in future versions**.
:::

> **Status:** partly implemented · **Code:** `geopulse.devices.transformer`, `geopulse.devices.blocker`, `geopulse.devices.base`; stubs in `geopulse.future.devices` · **Figures:** [K-factor curves](../figures/kfactor_curves.png), [harmonic injection](../figures/harmonic_injection_curves.png)

## The question

The [NAM solver](05_solver.md) ends with a number of amperes in a transformer neutral. That number is not yet an impact. A power transformer is built to run on the linear part of its magnetisation curve; a quasi-DC current in the neutral shifts the core flux, so on one half of every AC cycle the core saturates. The transformer then draws a large, distorted magnetising current. Two consequences matter. The current is mostly reactive, so the transformer becomes a {term}`reactive power` sink that pulls the bus voltage down. And the distortion contains even harmonics, which a healthy system hardly has and which can mis-operate protection. On top of that, the stray flux heats the windings.

This chapter holds the device models that turn "amperes in a neutral" into those three things: reactive absorption, harmonic injection and winding temperature. It also holds the one mitigation device, the neutral blocker. As a concrete scale: with 30 A in the neutral of a shell-form transformer, GeoPulse's placeholder model gives 10 A of effective current per phase, 8 Mvar of absorbed reactive power, and a 2nd-harmonic injection of 4 % of the fundamental.

## The model

### Reactive absorption

To a good first approximation the extra reactive demand is linear in the effective DC current per phase (Kappenman; Overbye and Shetye, as named in the module docstring):

$$
\Delta Q\,[\mathrm{Mvar}] \;=\; K \,\lvert I_\mathrm{eff}\rvert\, V_\mathrm{pu},
\qquad I_\mathrm{eff} = \frac{I_\mathrm{neutral}}{3}
$$

$I_\mathrm{eff}$ is the effective current per phase in A, $V_\mathrm{pu}$ the operating voltage in per unit, and $K$ (Mvar/A) the {term}`K-factor`, which depends on how the core is built. The sign of the current is ignored. A single-phase bank carrying 25 A at 1.02 pu absorbs $1.0 \times 25 \times 1.02 = 25.5$ Mvar (the doctest in `gic_to_reactive`).

{py:class}`~geopulse.devices.transformer.CoreType` orders the designs from least to most susceptible, so that for the same current $\Delta Q$ is ordered three-limb < five-limb < shell-form < single-phase bank:

| `CoreType` | Why | $K$ placeholder (Mvar/A) | $\Delta Q$ at 25 A/phase (Mvar) |
|---|---|---|---|
| `THREE_LIMB_CORE` | high zero-sequence reluctance keeps flux out of the iron | 0.3 | 7.5 |
| `FIVE_LIMB_CORE` | outer legs give the flux a low-reluctance return path | 0.6 | 15.0 |
| `SHELL_FORM` | high susceptibility | 0.8 | 20.0 |
| `SINGLE_PHASE_BANK` | no inter-phase flux cancellation at all | 1.0 | 25.0 |
| `AUTOTRANSFORMER` | effective current is a weighted sum of series and common winding currents | none shipped | needs `k_override` |

![ΔQ against effective current for the four core types: four straight lines with slopes 0.3, 0.6, 0.8 and 1.0 Mvar/A.](../figures/kfactor_curves.png)

*The four lines never cross, which is the core-type ordering. Read off any current to compare designs.*

**The K values are placeholders.** They are ranked correctly but are only order-of-magnitude, and the module says they must be calibrated against the literature (Kappenman; Overbye and Shetye; NERC TPL-007 data) before a published result. They live in `config/defaults/devices.toml` with status `assumed`, so the [publication policy](../user/parameters.md#publication-policy) warns when they are used. The linear form also breaks down at deep saturation; the `gic_to_reactive` docstring gives a rule of thumb of about 30 to 50 A per phase, above which the linear form should not be trusted.

### Harmonic injection

Saturation is asymmetric, so it produces even harmonics as well as odd ones. {py:func}`~geopulse.devices.transformer.saturation_harmonics` looks the injected harmonic current up in a table keyed by core type and interpolates piecewise-linearly in $\lvert I_\mathrm{eff}\rvert$:

$$
H_n(I) \;=\; \mathrm{interp}\big(\lvert I\rvert;\; I_k,\; H_{n,k}\big), \qquad n = 2,\dots,5, \qquad H_1 \equiv 100\ \%
$$

The result is an array of length `max_order`: element 0 is the fundamental (always 100), elements 1 to `max_order - 1` are $H_2,\dots$ as a percentage of it. For a shell-form core at 10 A per phase the shipped table gives `[100, 4.0, 1.4, 2.2, 0.8]`: the even orders (4.0 and 2.2) exceed the odd ones (1.4 and 0.8). At 30 A it interpolates between the 20 A and 50 A breakpoints, so $H_2 = 8 + 8\cdot(10/30) = 10.67\ \%$. Beyond the last breakpoint (50 A) the value is clamped, and a `WARNING` is logged. Orders the table does not carry (above 5) come back as 0 rather than extrapolated physics.

![Harmonic injection curves H2 to H5 against effective current for each core type.](../figures/harmonic_injection_curves.png)

*Even harmonics dominate and grow with current; the curves flatten at the last breakpoint, 50 A.*

The table is `devices/data/harmonic_injection.toml`. It is also an order-of-magnitude placeholder. To use your own, copy the file, edit it, and set `devices.harmonic_table_path` to your copy; {py:func}`~geopulse.devices.transformer.validate_harmonic_table` checks the structure (breakpoints start at 0 A and strictly increase; each `order_N_pct` curve is non-negative, zero at 0 A, one value per breakpoint).

### Winding temperature

{py:class}`~geopulse.devices.transformer.TransformerModel` is the Mate et al. (2021) top-oil and hot-spot model (their Sec. II-D, eqns 5 to 9). The steady top-oil rise follows the loading $k(t)$, the dynamic rise relaxes with time constant $\tau_e$ (discretised by the Tustin rule), and the GIC adds a hot-spot rise proportional to $\lvert I_e\rvert$:

$$
\delta_u = \delta_r\,k^2, \qquad
\tau_e \frac{d\delta_e}{dt} + \delta_e = \delta_u, \qquad
\rho_h = \rho + \delta_e + R_e\,\lvert I_e\rvert
$$

With the defaults (Mate Table IV row 1: $\rho = 25$ degC, $\delta_r = 75$ degC, $\tau_e = 71$ min, $R_e = 0.63$ degC/A) and the loading $k = 0.63$ the paper uses, the steady top-oil rise is $75 \times 0.63^2 = 29.8$ degC. A step of 100 A adds $0.63 \times 100 = 63$ degC at the hot spot. The model starts at ambient, so its top-oil temperature rises over the first hours. The limits it reports against are 240 degC (8-hour average) and 280 degC (1-hour instantaneous). `examples/05_transformer_hotspot.py` drives it with the Horton EPRI21 network and a triangular field.

### The blocker

{py:class}`~geopulse.devices.blocker.ResistiveBlocker` instruments a resistor (or, as $R \to \infty$, a DC-blocking capacitor) in a neutral. It does not change the network: raise the earthing impedance first with {py:func}`~geopulse.network.helpers.apply_resistive_blocker`, solve, then hand the neutral current to the blocker for $v = iR$, $p = i^2R$, the peak and the energy $\int p\,dt$ (trapezoidal). It is linear, so it injects no harmonics (`thd = 0`).

## Parameters

| Parameter | Meaning | Unit | Where set |
|---|---|---|---|
| `devices.k_three_limb_core_Mvar_per_A` (and `five_limb_core`, `shell_form`, `single_phase_bank`) | the K-factor | Mvar/A | TOML, status `assumed`; or `k_override` per call |
| `devices.harmonic_table_path` | `builtin` or the path of your own table | none | TOML, status `assumed` while `builtin` |
| `policy.assumed` | what happens when an assumed value is used | none | TOML, status `setting` |
| `ThermalParams` (`ambient_C`, `to_rated_rise_C`, `to_time_constant_min`, `hs_coeff_C_per_A`, `hs_avg_limit_C`, `hs_inst_limit_C`) | Mate 2021 Table IV row 1 | degC, min, degC/A | dataclass defaults in code; not yet layered TOML parameters |
| `ResistiveBlocker(resistance_Ohm)` | blocker resistance, strictly positive | ohm | constructor |

See [Parameters](../user/parameters.md) for the layers and for how to calibrate the table.

## Using it

```python
from geopulse.devices.transformer import CoreType, gic_to_reactive, saturation_harmonics

i_eff = 30.0 / 3                                   # 30 A in the neutral, 3 phases
dq = gic_to_reactive(i_eff, CoreType.SHELL_FORM)   # an Uncertain; deterministic here
print(float(dq.nominal))                           # 8.0  (Mvar)
print(saturation_harmonics(i_eff, CoreType.SHELL_FORM))   # [100.  4.  1.4  2.2  0.8]
```

Both calls read placeholders, so each emits an `AssumptionWarning` naming the parameter. Supply your own value and the warning goes away; under `policy.assumed = "error"` a placeholder stops the run:

```python
from geopulse.config import load_parameters

strict = load_parameters(overrides={"policy.assumed": "error",
                                    "devices.k_shell_form_Mvar_per_A": 0.9})
print(float(gic_to_reactive(10.0, CoreType.SHELL_FORM, params=strict).nominal))   # 9.0
saturation_harmonics(10.0, CoreType.SHELL_FORM, params=strict)
# ConfigurationError: devices.harmonic_table_path = 'builtin' is an assumed placeholder ...
```

The thermal model and the blocker:

```python
import numpy as np
from geopulse.devices.transformer import TransformerModel
from geopulse.devices.blocker import ResistiveBlocker

t_s = np.arange(0.0, 6 * 3600.0 + 1, 60.0)
gic_A = np.where(t_s > 3600.0, 100.0, 0.0)                  # 100 A after one hour
resp = TransformerModel().inject_gic(t_s, gic_A)
print(round(resp.metadata["peak_top_oil_C"], 1), round(resp.metadata["peak_hotspot_C"], 1))  # 54.6 117.6
print(resp.metadata["inst_limit_exceeded"])                 # False

t = np.linspace(0, 60, 601)
m = ResistiveBlocker(10.0).inject_gic(t, 5.0 * np.ones_like(t)).metadata
print(m["blocker_peak_voltage_V"], m["blocker_peak_power_W"], round(m["blocker_dissipated_energy_J"]))  # 50.0 250.0 15000
```

For an `Uncertain` current or `k_override`, `gic_to_reactive` takes the deterministic fast path when nothing carries uncertainty and otherwise propagates by Monte Carlo (see [chapter 08](08_uq.md)). `CoreType.AUTOTRANSFORMER` raises `DataError` unless you pass `k_override`.

## Where it lives in the code

| Item | Location | Tests |
|---|---|---|
| `CoreType`, `gic_to_reactive`, K-factor view | `geopulse.devices.transformer` | `tests/unit/test_devices/test_transformer.py` |
| harmonic table, `saturation_harmonics`, `validate_harmonic_table` | `geopulse.devices.transformer`, `devices/data/harmonic_injection.toml` | `tests/unit/test_devices/test_harmonic_table.py` |
| `TransformerModel`, `ThermalParams` | `geopulse.devices.transformer` | `tests/unit/test_devices/test_transformer.py` |
| `ResistiveBlocker` | `geopulse.devices.blocker` | `tests/unit/test_devices/test_blocker.py` |
| K-factor and table parameters | `geopulse/config/defaults/devices.toml` | `tests/unit/test_config/test_parameters.py` |
| `DeviceModel`, `DeviceResponse` | `geopulse.devices.base` | `tests/unit/test_devices/` |
| `CathodicProtectionModel`, `RectifierModel` | `geopulse.future.devices` (planned, WP3) | `tests/unit/test_future.py` |
| `half_cycle_harmonics` (spectrum from a DC bias, Walling & Khan 1991 curves) | `geopulse.future.devices.half_cycle_harmonics` (planned, WP3.b) | `tests/unit/test_devices/test_half_cycle_harmonics.py` |
| `HarmonicSpectrum`, `extract_harmonics` (FFT of a waveform; THD in `geopulse.metrics.thd`) | `geopulse.devices.harmonics` | `tests/unit/test_devices/test_harmonics.py` |

## Assumptions and limits

- **The K-factors and the harmonic table are placeholders.** They are ordered correctly and wrong in absolute value. Do not quote a result that used them without replacing them (see the [publication policy](../user/parameters.md#publication-policy)).
- **Linear reactive absorption.** It is not trustworthy at deep saturation (above roughly 30 to 50 A per phase). The code does not stop you at 300 A; it returns a number.
- **Balanced positive sequence.** The model treats the transformer as one effective per-phase current. GIC is zero-sequence, so the bookkeeping is a simplification the handoff spec flags.
- **Autotransformers** have no placeholder K and no table entry: the weighting between series and common windings is subtle and left to you (`k_override`).
- **The harmonic model is empirical.** The analytical B-H integration (`model="analytical"`) raises `NotImplementedYetError`.
- **Thermal model.** It is a lumped top-oil and hot-spot model with fixed loading; it requires uniformly sampled time; its parameters are Mate's single-phase GSU row, not your transformer's.
- **`geopulse.future.devices`** (cathodic-protection unit, rectifier, `half_cycle_harmonics`) are planned stubs that raise `NotImplementedYetError`. FFT harmonic extraction from a waveform is implemented ({py:func}`~geopulse.devices.harmonics.extract_harmonics`) and works on a measured or simulated current waveform.
- **The blocker** is linear and DC-only. It has no over-voltage bypass and does not check the rating of the device.

Next: [07 AC power-flow coupling](07_acpf.md).
