# 01. Magnetic-field sources

:::{warning}
**Alpha release: check before you use it.** GeoPulse is {term}`alpha software <alpha release>`: the equations, parameter values and results in these pages are not independently verified, some parameters are placeholders, and the models and API **will change in future versions**.
:::

> **Status:** implemented (synthetic, SuperMAG CSV, INTERMAGNET IAGA-2002); planned (MHD output) · **Code:** `geopulse.sources`, `geopulse.io.iaga2002` · **Next stage:** [02 Earth models](02_earth_models.md)

## The question

A {term}`GIC` study starts with a magnetometer. During a storm the horizontal magnetic field at the ground changes by hundreds of nanotesla over minutes, and everything downstream (the electric field in the ground, the voltage along a pipeline, the current in a transformer neutral) is driven by that record. The record can come from three very different places: an observatory file in the INTERMAGNET format, a SuperMAG export that merges many stations, or a waveform you invent to test an idea. Each has its own units, its own coordinate frame and its own way of marking missing data.

The sources layer exists so that nothing downstream has to care. Every source converts to tesla, to geographic north/east/down, and to seconds, and hands back one object, {py:class}`~geopulse.sources.base.BFieldTimeSeries`. A 500 nT pulse becomes 5.0 × 10⁻⁷ T at the boundary and stays in SI units from there on.

## The model

### One container for every source

{py:class}`~geopulse.sources.base.BFieldTimeSeries` is a frozen dataclass; it is the only object that crosses from the sources to the field computation.

| Field | Meaning | Unit and convention |
|---|---|---|
| `time_s` | sample times | seconds; epoch seconds (UTC) for real data, `start_s + n·dt` for synthetic |
| `bx_T` | north-south component | tesla; geographic **north** positive |
| `by_T` | east-west component | tesla; geographic **east** positive |
| `bz_T` | vertical component | tesla; **down** positive |
| `station_id`, `latitude_deg`, `longitude_deg` | where it was measured | text, degrees north, degrees east |
| `sampling_rate_Hz` | sample rate | Hz; filled in as `1 / median(diff(time_s))` if left at 0 |
| `metadata` | provenance | free-form dict (source, reporting frame, file path) |

The constructor checks that the three components have the same length as `time_s` and raises {py:class}`~geopulse.exceptions.ShapeMismatchError` otherwise.

### From instrument frames to north/east/down

The SuperMAG loader maps its `N`, `E`, `Z` columns directly to `bx_T`, `by_T`, `bz_T` after the conversion $B_\mathrm{T} = 10^{-9}\,B_\mathrm{nT}$. The INTERMAGNET loader handles the reporting frame named in the IAGA-2002 header. For `XYZF` the columns are already north, east, down. For `HDZF` the observatory reports the horizontal magnitude $H$ and the declination $D$ (the angle from geographic north to the horizontal field, positive east), so

$$
X = H\cos D, \qquad Y = H\sin D .
$$

The IAGA-2002 convention gives $D$ in minutes of arc, which the loader assumes by default (`declination_unit="minutes"`). With $H = 18\,000$ nT and $D = 60'$ (one degree) this gives $X = 17\,997.3$ nT and $Y = 314.1$ nT. A declination column whose largest value is around 20 is a sign the file is in degrees; pass `declination_unit="degrees"`. The `DHZF` and `HEZF` frames are also handled; for `HEZF` the loader takes $X=\sqrt{H^2-E^2}$, so $X$ is never negative.

Missing samples (the IAGA sentinels 99999 and 88888) arrive as `NaN`. Nothing in the pipeline fills them: see the limits below.

### Synthetic waveforms

{py:class}`~geopulse.sources.synthetic.SyntheticSource` puts a waveform on `bx_T` and leaves `by_T` and `bz_T` at zero, so the plane-wave relation of [chapter 03](03_efield.md) returns a pure $E_y$ and the answer can be checked by hand. With amplitude $A$ and $t$ measured from `start_s`:

$$
B_x(t)=\begin{cases}
A\,\exp\!\left[-\dfrac{(t-t_0)^2}{2\sigma^2}\right] & \text{gaussian\_pulse}\\[2mm]
0 \text{ for } t<t_0,\; A \text{ for } t>t_0,\; A/2 \text{ at } t=t_0 & \text{step}\\[1mm]
A\,\sin(2\pi f t+\varphi) & \text{sinusoid}
\end{cases}
$$

The pulse defaults to $\sigma = 300$ s centred half-way through the window. The record has $n=\lfloor (t_\mathrm{end}-t_\mathrm{start})/\Delta t\rfloor$ samples, so the end time itself is **not** included: 0 to 3600 s at 1 s gives 3600 samples, the last at 3599 s.

### The frequency domain

The impedance of [chapter 02](02_earth_models.md) is a function of frequency, so the record is transformed once. {py:meth}`~geopulse.sources.base.BFieldSource.to_frequency_domain` returns the positive frequencies and the unnormalised real FFT (`scipy.fft.rfft`) of `bx_T` and `by_T`:

$$
B_x(f_k)=\sum_{n=0}^{N-1} b_x[n]\,e^{-2\pi i kn/N},\qquad f_k=\frac{k}{N\,\Delta t},\quad k=0,\dots,\lfloor N/2\rfloor .
$$

For the 3600-sample, 1 s record the grid has 1801 bins from 0 to the 0.5 Hz Nyquist frequency, spaced by $1/3600 = 2.78\times10^{-4}$ Hz. Because the transform is unnormalised, the DC bin is the sum of the samples. For the 500 nT Gaussian that sum is $A\sigma\sqrt{2\pi}/\Delta t = 5\times10^{-7}\times300\times2.5066 = 3.76\times10^{-4}$ T, which is what the code returns.

## Parameters

This stage has no layered TOML parameters (see [Parameters](../user/parameters.md)); everything is a constructor argument.

| Source | Argument | Meaning | Unit |
|---|---|---|---|
| `SyntheticSource` | `waveform`, `amplitude_nT` | family and peak amplitude | nT |
| | `t0_s`, `sigma_s` | peak/edge time and Gaussian standard deviation (default 300 s) | s |
| | `frequency_Hz`, `phase_rad` | sinusoid frequency (default 0.01 Hz) and phase | Hz, rad |
| | `latitude_deg`, `longitude_deg` | station position (default 45, -75) | deg |
| `INTERMAGNETSource` | `file_path`, `declination_unit` | IAGA-2002 file; `"minutes"` or `"degrees"` for HDZF | |
| `SuperMAGSource` | `file_path`, `iaga` | CSV export; station code to select (case-insensitive) | |

`load(start_s, end_s, dt_s, station_id)` is common to all three. For the two file sources `dt_s` is ignored (the file's own sampling is used) and `start_s`/`end_s` select a window in UTC epoch seconds.

## Using it

```python
from geopulse.sources.synthetic import SyntheticSource

src = SyntheticSource("gaussian_pulse", amplitude_nT=500.0, sigma_s=300.0)
b = src.load(start_s=0.0, end_s=3600.0, dt_s=1.0)
print(b.time_s.size, b.sampling_rate_Hz, f"{b.bx_T.max():.1e}")   # 3600 1.0 5.0e-07
freqs, Bx_f, By_f = src.to_frequency_domain(b)
print(freqs.size, f"{freqs[1]:.3e}", freqs[-1], f"{abs(Bx_f[0]):.2e}")  # 1801 2.778e-04 0.5 3.76e-04
```

A SuperMAG export is read the same way. The loader skips `#` comment lines, accepts common column aliases, and picks the first station in the file unless you pass `iaga`:

```python
import tempfile
from pathlib import Path
from geopulse.sources.supermag import SuperMAGSource

csv = """Date_UTC,IAGA,GEOLAT,GEOLON,N,E,Z
2024-05-10 00:00:00,OTT,45.4,-75.6,120.0,-35.0,60.0
2024-05-10 00:01:00,OTT,45.4,-75.6,180.0,-52.5,64.0
2024-05-10 00:02:00,OTT,45.4,-75.6,260.0,-70.0,70.0
2024-05-10 00:00:00,BLC,64.3,-96.0,10.0,5.0,1.0
"""
path = Path(tempfile.mkdtemp()) / "supermag.csv"
path.write_text(csv)
b = SuperMAGSource(str(path), iaga="ott").load()
print(b.station_id, b.bx_T, round(b.sampling_rate_Hz, 4))   # OTT [1.2e-07 1.8e-07 2.6e-07] 0.0167
```

An unknown waveform name raises {py:class}`~geopulse.exceptions.DataError`, as does an empty time window, a missing file or a missing column. Calls are logged under `geopulse.sources.*`; see [Logging](../user/logging.md).

## Where it lives in the code

| Item | Location | Tests |
|---|---|---|
| `BFieldTimeSeries`, `BFieldSource`, `to_frequency_domain` | `geopulse.sources.base` | `tests/unit/test_sources/test_synthetic.py` |
| synthetic waveforms | `geopulse.sources.synthetic` | `tests/unit/test_sources/test_synthetic.py` |
| INTERMAGNET loader (frame conversion) | `geopulse.sources.intermagnet` | `tests/unit/test_sources/test_intermagnet.py` |
| IAGA-2002 parser | `geopulse.io.iaga2002` | `tests/unit/test_io/test_iaga2002.py` |
| SuperMAG loader | `geopulse.sources.supermag` | `tests/unit/test_sources/test_supermag.py` |
| MHD (SWMF/Gamera) adapter | `geopulse.future.sources.swmf_mhd` (stub) | none yet |

## Assumptions and limits

- **A single station stands for the whole network.** One `BFieldTimeSeries` is one place. The plane-wave stage ([chapter 03](03_efield.md)) applies it uniformly over the footprint of the network; a spatially varying source field is the planned `geopulse.future.efield.nonuniform`.
- **Gaps are not filled.** A missing sample is `NaN`, and a single `NaN` makes **every** bin of the transform `NaN` (all 1801 in the example above). Filter or interpolate before computing the spectrum.
- **The record is treated as periodic.** The FFT assumes the window repeats, so the end of the record is joined to its start. No detrending or windowing is applied. A record that does not start and end near its baseline will leak into the result.
- **Uniform sampling is assumed.** `sampling_rate_Hz` comes from the median step; irregular times are not resampled.
- **HEZF is approximate.** The loader sets $X=\sqrt{H^2-E^2}$, which cannot be negative, and the total-field column (`F`) is read but not used.
- **Only synthetic data carry an exact answer.** The real-data loaders are tested on small fixtures in the repository, not against a published archive.
- **MHD output is not available.** {py:class}`~geopulse.future.sources.swmf_mhd.SWMFSource` raises {py:class}`~geopulse.exceptions.NotImplementedYetError` (roadmap work package WP4).

Next: [02 Earth models and surface impedance](02_earth_models.md).
