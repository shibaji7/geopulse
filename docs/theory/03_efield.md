# 03. The geoelectric field

:::{warning}
**Alpha release: check before you use it.** GeoPulse is {term}`alpha software <alpha release>`: the equations, parameter values and results in these pages are not independently verified, some parameters are placeholders, and the models and API **will change in future versions**.
:::

> **Status:** implemented (plane wave); planned (coast correction, time-domain convolution, non-uniform source) · **Code:** `geopulse.efield.planewave` · **Next stage:** [04 Conductor networks](04_networks.md)

## The question

A magnetometer record in tesla and an Earth model in ohms are still two separate things. The geoelectric field is what joins them: the electric field in volts per metre that drives current along every long conductor on the surface. Faraday's law says a changing magnetic field makes an electric field; the ground decides how large it is.

Take the 500 nT Gaussian pulse of [chapter 01](01_sources.md) (standard deviation 300 s, centred at 30 minutes) over the Quebec Earth of [chapter 02](02_earth_models.md). The result is a peak electric field of 0.34 mV/m, which is 0.34 V/km, reached about four minutes **before** the magnetic field peaks. A 100 km pipeline lying along that field would collect about 34 V between its ends. This stage computes that curve; [chapter 04](04_networks.md) turns it into voltages on a network.

## The model

### Four steps

For a plane-wave source over a 1-D Earth, the field is computed in the frequency domain, where the ground's response is a simple multiplication:

1. transform the record: $B_x(f),\,B_y(f)$ from `to_frequency_domain` ([chapter 01](01_sources.md));
2. get the surface impedance $Z(f)$ on the same frequency grid from the Earth model ([chapter 02](02_earth_models.md));
3. apply it with {py:func}`~geopulse.efield.planewave.compute_efield_planewave`;
4. transform back to the time domain with the inverse real FFT (`scipy.fft.irfft`, with `n` set to the record length).

Step 3 is the whole physics. In SI units, with $\mu_0 = 4\pi\times10^{-7}$ H/m,

$$
E_x(f) = \frac{Z(f)}{\mu_0}\,B_y(f), \qquad E_y(f) = -\frac{Z(f)}{\mu_0}\,B_x(f).
$$

The function itself does nothing but call {py:meth}`~geopulse.earth.impedance.Impedance.apply` on whatever impedance object it is given. That is deliberate: a scalar, a tensor or a kernel impedance all go through the same line, and the caller never branches on the Earth's dimensionality. The `freqs_Hz` argument is accepted for symmetry and ignored, because the impedance already carries its own frequency grid.

The units work out: ohm times tesla divided by henry per metre is volt per metre. The sign is the one fixed in [chapter 02](02_earth_models.md): a positive northward $B_x$ gives a negative, westward $E_y$, so a pure $B_x$ record produces a pure $E_y$ and the $E_x$ output is exactly zero.

### What the ground does to the pulse

For a uniform half-space $Z=\sqrt{i\omega\mu_0/\sigma}$, so

$$
E_y(\omega) = -\frac{1}{\sqrt{\mu_0\sigma}}\,(i\omega)^{1/2}\,B_x(\omega),
$$

which says the electric field is a **half-order time derivative** of the magnetic field. It responds to how fast $B$ changes, not to its size, and the phase of $Z$ (45 degrees for a uniform ground) puts the electric field ahead of the magnetic one. For a steady sinusoid the relation is exact and easy to check: a 100 nT sinusoid at 0.01 Hz over the uniform 100 ohm-metre model has $|E|=\sqrt{\omega/(\mu_0\sigma)}\,|B| = 0.2236$ mV/m, and the numerical pipeline returns 0.2235 mV/m.

For the Gaussian pulse the same effect is visible in two Earth models:

| Earth model | Peak $E_y$ | Time of the peak (B peaks at 30.0 min) |
|---|---|---|
| `uniform_100` | -0.183 mV/m | 27.3 min |
| `quebec_7layer` | -0.340 mV/m | 25.9 min |

The Quebec shield gives nearly twice the field because a resistive crust over a conductor has a larger $|Z|$ at the frequencies in the pulse. The peak also comes earlier there, consistent with the larger phase of $Z$ (54 to 68 degrees across this band, against 45 for the uniform model).

![First GIC: a 500 nT Gaussian pulse and the electric field it drives over the Quebec model](../figures/ex_first_gic.png)

*Top: the magnetic pulse, peaking at 30 minutes. Bottom: the electric field it drives: it peaks earlier and has the opposite sign.*

### The same pipeline on a larger event

The Hydro-Quebec example (`examples/case_studies/case_01_hydro_quebec_1989.py`) scales the pulse to 2000 nT with a standard deviation of 900 s (the script calls it a "March-1989-scale" pulse). Over the same Quebec model the peak field is 0.49 mV/m. The example is honest about what it is: the field is synthetic, and because the Hydro-Quebec network is not distributed, the grid in its figure is the EPRI21 test system used as a topology proxy. It shows the chain working end to end; it is not a reconstruction of the event.

![The Hydro-Quebec 1989 stand-in: synthetic field, Quebec Earth, EPRI21 proxy grid](../figures/ex_hydro_quebec_1989.png)

*Top: the 2000 nT synthetic pulse. Middle: the electric field over the Quebec model. Bottom: the GIC the proxy grid draws at each substation at the peak.*

## Parameters

This stage has no layered TOML parameters (see [Parameters](../user/parameters.md)).

| Argument | Meaning | Unit |
|---|---|---|
| `freqs_Hz` | frequency grid (ignored; the impedance has its own) | Hz |
| `Bx_f`, `By_f` | complex spectra of the horizontal field, shape `(n_freqs,)` | T |
| `impedance` | any `Impedance` subclass | ohm |

The outputs `Ex_f`, `Ey_f` are complex spectra in V/m, with the same shape.

## Using it

```python
import numpy as np
from scipy.fft import irfft

from geopulse.earth.library import get_model
from geopulse.efield.planewave import compute_efield_planewave
from geopulse.sources.synthetic import SyntheticSource

src = SyntheticSource("gaussian_pulse", amplitude_nT=500.0, sigma_s=300.0)
b = src.load(start_s=0.0, end_s=3600.0, dt_s=1.0)
freqs, Bx_f, By_f = src.to_frequency_domain(b)
Z = get_model("quebec_7layer").compute_impedance(freqs)

Ex_f, Ey_f = compute_efield_planewave(freqs, Bx_f, By_f, Z)
Ey = irfft(Ey_f, n=b.time_s.size)
k = np.abs(Ey).argmax()
print(f"peak Ey = {Ey[k] * 1e3:.3f} mV/m at {b.time_s[k] / 60:.1f} min")  # peak Ey = -0.340 mV/m at 25.9 min
print(np.abs(irfft(Ex_f, n=b.time_s.size)).max())                         # 0.0
```

Mismatched array lengths raise {py:class}`~geopulse.exceptions.ShapeMismatchError`. The full smoke test of the chain (`tests/integration/test_smoke_1d.py`) and `examples/01_first_gic.py` follow the same steps.

## Where it lives in the code

| Item | Location | Tests |
|---|---|---|
| plane-wave relation | `geopulse.efield.planewave` | `tests/unit/test_efield/test_planewave.py` |
| impedance `apply` (scalar, tensor) | `geopulse.earth.impedance` | `tests/unit/test_earth/test_impedance.py` |
| end-to-end 1-D chain | `examples/01_first_gic.py` | `tests/integration/test_smoke_1d.py` |
| coastal correction (Boteler-Pirjola) | `geopulse.future.efield.coastal` (stub, WP2) | none yet |
| time-domain causal convolution | `geopulse.future.efield.convolution` (stub, WP1) | none yet |
| non-uniform source field | `geopulse.future.efield.nonuniform` (stub, WP3) | none yet |

## Assumptions and limits

- **The source is a uniform plane wave.** One magnetometer record is applied everywhere. Close to an electrojet, or for a network hundreds of kilometres across, the real field varies in space; the non-uniform computation is not implemented (`compute_efield_nonuniform` raises {py:class}`~geopulse.exceptions.NotImplementedYetError`).
- **The Earth is whatever the impedance says.** Under a 1-D model the field depends only on the stack under the site. A coast or a conductivity contrast needs the tensor path; the closed-form stand-in is {py:class}`~geopulse.earth.structured_2d.CoastalCorrection2D`, while the Boteler-Pirjola correction itself is a stub.
- **The result is periodic.** The inverse FFT assumes the record repeats, so energy near the end of the window re-enters at the start. The 3600 s pulse above decays to almost nothing at both ends (the field at the first sample is 0.003 mV/m), but a record that starts or ends away from its baseline will carry a visible artefact. There is no padding or tapering.
- **The mean of $B$ is discarded.** $Z(0)=0$, so a constant offset in the field produces no electric field.
- **Gaps break the transform.** A `NaN` in the record makes the whole spectrum `NaN` ([chapter 01](01_sources.md)).
- **Only the horizontal field is used.** `bz_T` plays no part in the 1-D plane-wave relation.
- **The field is validated by a closed form and an order-of-magnitude test.** The sinusoid check above is exact, and the chain test asserts only that the Gaussian-over-Quebec peak lies between $10^{-4}$ and $10^{2}$ mV/m. There is no comparison against a published electric-field time series.
- **The Hydro-Quebec figure is a proxy.** Synthetic field, proxy grid; do not read its numbers as the 1989 event. The Quebec Earth model also awaits verification ([chapter 02](02_earth_models.md)).
- **Time-domain convolution is not available.** The frequency-domain route is acausal in the numerical sense (it needs the whole record); the causal $E = z * b$ form is the stub `compute_efield_convolution` (WP1).

Next: [04 Conductor networks](04_networks.md).
