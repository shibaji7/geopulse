# 09. Metrics and risk assessment

:::{warning}
**Alpha release: check before you use it.** GeoPulse is {term}`alpha software <alpha release>`: the equations, parameter values and results in these pages are not independently verified, some parameters are placeholders, and the models and API **will change in future versions**.
:::

> **Status:** implemented (summary statistics and exceedance curves, `metrics.gic`; THD, `metrics.thd`); planned (return period, hot-spot proxy) · **Code:** `geopulse.metrics`, `geopulse.devices.harmonics`; stubs in `geopulse.future.metrics`

## The question

A GIC calculation ends with a time series, and a decision-maker wants a number: how big, how often, how bad. "The peak was 40 A" ignores that the series was above 20 A for 16 minutes; "the 99th percentile" says nothing about whether a transformer overheated. Metrics are the step that turns the output of the earlier chapters into statements a planner can compare with a limit or a design standard, without a single worst case standing for everything.

This chapter is mostly a statement of intent, and it says so. The `geopulse.metrics` package exports nothing yet. Every function in it, and the two in `geopulse.devices.harmonics`, raises `NotImplementedYetError` on this branch; some have pull requests open, others are not started. What does exist is the set of quantities the other chapters already report, listed below, and the definitions the stubs document.

## The model

### What is computed today

| Quantity | Where it comes from | Chapter |
|---|---|---|
| GIC in each branch (A), ground-potential rise at each node (V) | `SolverResult.branch_currents_A`, `node_voltages_V` | [05](05_solver.md) |
| peak and top-oil / hot-spot temperature, and whether the 8-hour (240 degC) and 1-hour (280 degC) limits were exceeded | `TransformerModel.inject_gic(...).metadata` (`peak_hotspot_C`, `peak_top_oil_C`, `avg_limit_exceeded`, `inst_limit_exceeded`) | [06](06_devices.md) |
| blocker voltage, peak power, dissipated energy | `ResistiveBlocker.inject_gic(...).metadata` | [06](06_devices.md) |
| per-bus reactive absorption, harmonic injection, THD, voltage, load states, unserved MW | `CoupledResult` from `solve_coupled` | [07](07_acpf.md) |

Each of these is a single-run result. What is missing is the summary across time and across events.

### What the package defines

**Summary statistics** ({py:func}`~geopulse.metrics.gic.summary_stats`, implemented). It returns a {py:class}`~geopulse.metrics.gic.GICStats` with the peak and RMS, the 50th, 90th and 99th percentiles of $\lvert I\rvert$ (the 90th is the NERC GIC-90 convention of TPL-007-4), the number of finite samples used (NaN and inf are dropped), and the time above each threshold (5, 10, 50 and 100 A by default). For a series $I_k$ of $N$ samples with step $\Delta t$ (`dt_s`):

$$
I_\mathrm{peak} = \max_k \lvert I_k\rvert, \qquad
I_\mathrm{rms} = \sqrt{\tfrac{1}{N}\textstyle\sum_k I_k^2}, \qquad
T_{>x} = \Delta t \cdot \#\{k : \lvert I_k\rvert > x\}
$$

**Exceedance curve** ({py:func}`~geopulse.metrics.gic.exceedance_curve`, implemented; the empirical estimator of Pulkkinen et al. 2012, with no parametric fit). The fraction of samples at or above each level $x$,

$$
F(x) = \frac{\#\{k : \lvert I_k\rvert \ge x\}}{N},
$$

returned as `(levels, prob)` on `n_points` levels (100 by default) spanning the non-zero range, on a log grid unless the range is narrow; plot `prob` against `levels`. It summarises a whole storm as one curve instead of one number.

**Return period** (`future.metrics.exceedance.return_period`, WP4, planned). The expected recurrence interval of a GIC level. By the usual definition it is the reciprocal of the annual rate of events that exceed the level; the stub does not fix an estimator, and the roadmap schedules multi-signal and per-substation exceedance maps for 0.5.0.

**Total harmonic distortion** ({py:func}`~geopulse.metrics.thd.compute_thd`, implemented). {py:func}`~geopulse.devices.harmonics.extract_harmonics` takes a uniformly sampled current waveform and returns a {py:class}`~geopulse.devices.harmonics.HarmonicSpectrum`: the RMS amplitude at each integer multiple of the fundamental (40 orders by default, from the FFT bin nearest each multiple), with the DC component kept separately. The THD is the harmonic content relative to the fundamental, returned as a ratio (multiply by 100 for percent),

$$
\mathrm{THD} = \frac{\sqrt{\sum_{n=2}^{N} I_n^2}}{I_1}.
$$

The {term}`THD` follows the IEEE 519-2014 definition, with DC excluded by default; `include_dc=True` folds it in (the distortion-factor definition). The code does not encode IEEE 519's limits, so compare with them yourself. Note that the coupled AC solve of [chapter 07](07_acpf.md) does not use this function: it estimates bus THD as the root-sum-square of the table's injection percentages.

**Hot-spot proxy** (`future.metrics.hotspot.hotspot_proxy`, WP3, planned for 0.3.0). A transformer hot-spot estimate straight from a GIC time series, wrapping the outputs of `geopulse.devices.transformer`.

### A worked reading of the thermal output

The thermal example of [chapter 06](06_devices.md) (100 A switched on after one hour, 60 s steps, six hours) gives a peak hot-spot of 117.6 degC. That one number is already informative: it is 122.4 degC below the 240 degC 8-hour limit, so on this transformer and this load a 100 A step is not a thermal threat. The same series also supports a duration statement: the hot-spot first exceeds 100 degC at 1.02 h and stays above it for the remaining 300 minutes. A planner reading the two together learns more than from the peak alone, which `summary_stats` gives for the GIC series and the planned `hotspot_proxy` is meant to give for temperature for a whole catalogue of storms.

## Parameters

There are no layered TOML parameters for metrics. The thresholds that matter are arguments to the functions they feed:

| Threshold | Meaning | Unit | Where set |
|---|---|---|---|
| `hs_avg_limit_C`, `hs_inst_limit_C` | hot-spot limits (240 degC for 8 h, 280 degC for 1 h) | degC | `ThermalParams` ([chapter 06](06_devices.md)) |
| `v_trip_pu`, `thd_trip_pct` | load trip thresholds | pu, % | `TripCapableLoad` ([chapter 07](07_acpf.md)) |
| exceedance levels, duration threshold $x$ | the levels you ask about | A | arguments (planned) |

## Using it

Today a metric is a few lines of NumPy on the arrays you already have. This is not the planned API, only the definitions above in code:

```python
import numpy as np

t = np.arange(0.0, 3600.0, 10.0)                              # one hour at 10 s
gic = 40.0 * np.exp(-(((t - 1800.0) / 600.0) ** 2))           # a 40 A pulse (A)

print(round(float(np.max(np.abs(gic))), 1))                   # 40.0   peak
print(round(float(np.sqrt(np.mean(gic**2))), 2))              # 18.28  RMS
print(round(float(np.percentile(np.abs(gic), 90)), 2))        # 36.56  90th percentile
print(round(float(np.sum(np.abs(gic) > 20.0) * 10.0 / 60.0), 1))   # 16.5   minutes above 20 A

levels = np.array([5.0, 10.0, 20.0, 30.0, 40.0])
print([round(float((np.abs(gic) > L).mean()), 3) for L in levels])
# [0.481, 0.392, 0.275, 0.181, 0.0]   fraction of time above each level
```

The planned functions raise a clear error until they land:

```python
from geopulse.metrics.gic import summary_stats

summary_stats(gic)
# NotImplementedYetError: gic.summary_stats is not yet implemented. See GeoPulse roadmap work package WP2.
```

## Where it lives in the code

| Item | Location | Status | Tests |
|---|---|---|---|
| `GICStats`, `summary_stats`, `exceedance_curve` | `geopulse.metrics.gic` | implemented | `tests/unit/test_metrics/test_gic.py` |
| `compute_thd` | `geopulse.metrics.thd` | implemented | `tests/unit/test_metrics/test_thd.py` |
| `HarmonicSpectrum`, `extract_harmonics` | `geopulse.devices.harmonics` | implemented | `tests/unit/test_devices/test_harmonics.py` |
| `return_period` | `geopulse.future.metrics.exceedance` | planned (WP4) | `tests/unit/test_future.py` |
| `hotspot_proxy` | `geopulse.future.metrics.hotspot` | planned (WP3) | `tests/unit/test_future.py` |
| hot-spot, blocker and coupled-run results | [chapters 06](06_devices.md) and [07](07_acpf.md) | implemented | see those chapters |

## Assumptions and limits

- **Most of this chapter is roadmap.** On this branch no function of the `metrics` package runs; the table above says which have open pull requests. Check the pull requests before relying on an API: the final signatures may differ from the stubs.
- **Definitions, not estimators.** The formulas here are the standard definitions, taken from the stubs and the roadmap. Which estimator the return period uses, how percentiles interpolate and how THD windows the waveform are decisions the implementations will make.
- **No standard's limits are encoded.** The code does not contain IEEE 519 voltage or current limits, or NERC thresholds; those belong in your comparison.
- **Single run in, summary out.** A metric describes the series you give it. Event statistics (return periods) need a catalogue of events, which GeoPulse does not provide.
- **No uncertainty in the metrics.** Nothing here propagates an `Uncertain` ([chapter 08](08_uq.md)); a percentile of a nominal series carries no error bar.

Back to the [theory overview](index.md).
