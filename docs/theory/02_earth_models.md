# 02. Earth models and surface impedance

:::{warning}
**Alpha release: check before you use it.** GeoPulse is {term}`alpha software <alpha release>`: the equations, parameter values and results in these pages are not independently verified, some parameters are placeholders, and the models and API **will change in future versions**.
:::

> **Status:** implemented (1-D layered, coast-effect 2-D); planned (finite-difference 2-D, 3-D) · **Code:** `geopulse.earth`, `geopulse.constants` · **Next stage:** [03 The geoelectric field](03_efield.md)

## The question

The geoelectric field is not set by the magnetic field alone: the same 500 nT disturbance drives a very different electric field over a 4000 ohm-metre Precambrian shield than over a 10 ohm-metre sedimentary basin. The ground answers the changing field with eddy currents, and how strongly it does so depends on its conductivity at the depth the field can reach. That depth is the {term}`surface impedance`'s whole story: low frequencies reach deep, high frequencies are stopped near the surface.

A 100 ohm-metre uniform half-space shows the scale. At 0.01 Hz (a 100 s period) the field penetrates about 50 km; at 1 mHz about 160 km. The model has to say, for each frequency, how many volts per metre one tesla of horizontal field produces. That number is the surface impedance $Z(\omega)$, and GeoPulse treats it as a single abstraction whether the Earth is layered, has a coast in it, or is fully three-dimensional.

## The model

### The plane-wave relation and the impedance classes

For a plane wave over a 1-D Earth, the horizontal electric and magnetic fields are tied by the impedance $Z$ (in ohms, the ratio $E/H$). Writing $H = B/\mu_0$, the code applies, per frequency,

$$
E_x(\omega) = \frac{Z(\omega)}{\mu_0}\,B_y(\omega), \qquad
E_y(\omega) = -\frac{Z(\omega)}{\mu_0}\,B_x(\omega),
$$

with $\mu_0 = 4\pi\times10^{-7}$ H/m. The minus sign on $E_y$ is part of the convention: a positive northward $B_x$ gives a westward (negative) $E_y$. Three classes implement the same {py:meth}`~geopulse.earth.impedance.Impedance.apply`, so [chapter 03](03_efield.md) never asks which one it has:

| Class | Rank | What $Z$ is | Applied relation |
|---|---|---|---|
| {py:class}`~geopulse.earth.impedance.ScalarImpedance` | 0 | one complex number per frequency (1-D Earth) | the two equations above |
| {py:class}`~geopulse.earth.impedance.TensorImpedance` | 2 | a 2 by 2 complex tensor per frequency (2-D Earth) | $E_i = \sum_j Z_{ij} B_j/\mu_0$ |
| {py:class}`~geopulse.earth.impedance.KernelImpedance` | 4 | a spatial kernel (3-D Earth) | planned; `apply` raises `NotImplementedYetError` |

The 1-D case is the special tensor $\left(\begin{smallmatrix}0 & Z\\ -Z & 0\end{smallmatrix}\right)$; `test_tensor_impedance_reduces_to_scalar_for_antidiag` checks that the two paths give identical fields.

### The Wait recursion

A {py:class}`~geopulse.earth.layered_1d.Layered1D` model is a stack of $N$ horizontal layers with conductivities $\sigma_n$ and thicknesses $h_n$, the last layer a half-space. With $\gamma_n=\sqrt{i\omega\mu_0\sigma_n}$ and $\eta_n=i\omega\mu_0/\gamma_n$, the {term}`Wait recursion` (Wait 1954) works from the bottom up:

$$
Z_N = \eta_N, \qquad
Z_n = \eta_n\,\frac{Z_{n+1}+\eta_n\tanh(\gamma_n h_n)}{\eta_n + Z_{n+1}\tanh(\gamma_n h_n)}, \quad n=N-1,\dots,1,
$$

and the surface impedance is $Z_1$. Each layer transforms the impedance seen from below into the impedance seen from above. At zero frequency the code returns $Z=0$: a static field induces no electric field in a finitely conducting Earth.

### The uniform half-space and the skin depth

With a single layer the recursion collapses to

$$
Z(\omega)=\sqrt{\frac{i\omega\mu_0}{\sigma}}, \qquad |Z|=\sqrt{\frac{\omega\mu_0}{\sigma}}, \quad \arg Z = 45^\circ,
$$

and the field penetrates a distance $\delta(\omega)=\sqrt{2/(\omega\mu_0\sigma)}$. For the built-in `uniform_100` model ($\sigma=0.01$ S/m):

| Frequency | Skin depth | $\lvert Z\rvert$ |
|---|---|---|
| 1 mHz | 159 km | 0.00089 ohm |
| 10 mHz | 50 km | 0.00281 ohm |
| 100 mHz | 16 km | 0.00889 ohm |

The test suite checks that the recursion reproduces this closed form to a relative error of $10^{-12}$, and that a stack of identical layers equals the half-space. The 45 degree phase means the electric field leads the magnetic field by an eighth of a cycle, which is why $E$ peaks before $B$ in the example of [chapter 03](03_efield.md).

### Layering and the built-in library

A conductive layer at depth shields what lies below it, and a resistive crust lets low frequencies through. A 100 km layer at $10^{-3}$ S/m over a $0.1$ S/m half-space, for instance, has $|Z|=0.00099$ ohm at 1 mHz but $0.0287$ ohm at 100 mHz, with the phase moving from 76 degrees to 44 degrees as the field stops seeing the half-space. The library holds two models, listed by {py:func}`~geopulse.earth.library.list_models`:

| Name | Layers (thickness; conductivity) | Source |
|---|---|---|
| `uniform_100` | half-space, 0.01 S/m (100 ohm-metre) | textbook check |
| `quebec_7layer` | 15 km, 2.5e-4 S/m; 10 km, 5e-4; 125 km, 1e-3; 200 km, 3.33e-3; half-space, 1 S/m | Quebec regional models after Boteler and co-workers |

![|Z| and phase of the two built-in models](../figures/layered_earth_impedance.png)

*Look at the low-frequency end: the Quebec shield's resistive top 350 km raises $|Z|$ by about a factor of 2.7 over the uniform model at 1 mHz (0.0024 against 0.0009 ohm) and by a factor of 4.2 at 0.1 Hz (0.0376 against 0.0089).*

The name `quebec_7layer` is historical: the model currently has **five** layers, and its source file marks the layer values as awaiting verification against the specific published version (a `TODO(PI)` in `geopulse.earth.library`).

### A coast, in two dimensions

{py:class}`~geopulse.earth.structured_2d.CoastalCorrection2D` is a closed-form stand-in for a finite-difference solve. It blends a land and an ocean 1-D model with a smooth function of the distance $d$ from the coast (positive inland, the coast running east-west), giving an anti-diagonal {py:class}`~geopulse.earth.impedance.TensorImpedance` with a TE and a TM mode:

$$
Z_{TE}= Z_\mathrm{land}+(Z_\mathrm{ocean}-Z_\mathrm{land})\,f_{TE},\qquad f_{TE}=\tfrac12\left[1-\tanh\frac{d}{\delta}\right],
$$

and the same for TM with $\delta$ replaced by $r\,\delta$, where $r$ is `tm_decay_ratio` (default 0.7) and $\delta$ is the skin depth at the geometric-mean surface conductivity $\sqrt{\sigma_\mathrm{land}\sigma_\mathrm{ocean}}$. The limits are exact by construction: $Z\to Z_\mathrm{land}$ far inland, $Z\to Z_\mathrm{ocean}$ far offshore, and at the coast the mean of the two. For a 1000 ohm-metre land and a 1 km seawater layer at 0.01 Hz, $|Z_\mathrm{land}|=0.00889$ ohm and $|Z_\mathrm{ocean}|=0.00030$ ohm, and the model gives $|Z_{TE}|=0.00456$ ohm at the coast, $0.00881$ at 50 km inland and $0.00036$ at 50 km offshore.

## Parameters

Earth models take constructor arguments, not layered TOML parameters (see [Parameters](../user/parameters.md)).

| Parameter | Meaning | Unit | Where set |
|---|---|---|---|
| `ConductivityLayer.thickness_m` | layer thickness; `inf` for the half-space | m | model definition |
| `ConductivityLayer.conductivity_Sm` | layer conductivity, must be positive | S/m | model definition |
| `distance_from_coast_m` | site position relative to the coast, positive inland | m | `CoastalCorrection2D` |
| `tm_decay_ratio` | ratio of TM to TE transition length (> 0) | | `CoastalCorrection2D` |
| `MU_0` | vacuum permeability | H/m | `geopulse.constants` |

## Using it

```python
import numpy as np
from geopulse.earth.base import ConductivityLayer
from geopulse.earth.layered_1d import Layered1D
from geopulse.earth.library import get_model, list_models

print(list_models())                       # ['quebec_7layer', 'uniform_100']
f = np.array([1e-3, 1e-2, 1e-1])           # Hz
for name in list_models():
    Z = get_model(name).compute_impedance(f).Z_values
    print(name, np.round(np.abs(Z), 5))
# quebec_7layer [0.00239 0.00999 0.03764]
# uniform_100 [0.00089 0.00281 0.00889]

# your own stack: 100 km resistive crust over a 0.1 S/m half-space
model = Layered1D([ConductivityLayer(100_000.0, 1e-3), ConductivityLayer(np.inf, 1e-1)])
print(np.round(np.abs(model.compute_impedance(f).Z_values), 5))   # [0.00099 0.00775 0.02869]
```

`get_model("typo")` raises {py:class}`~geopulse.exceptions.UnknownNameError` (also a `KeyError`) listing the valid names. A negative conductivity, a non-positive finite thickness, an empty stack or a stack that does not end in a half-space raises {py:class}`~geopulse.exceptions.DataError`; a negative frequency does too.

## Where it lives in the code

| Item | Location | Tests |
|---|---|---|
| `ConductivityLayer`, `EarthModel` | `geopulse.earth.base` | `tests/unit/test_earth/test_layered_1d.py` |
| Wait recursion | `geopulse.earth.layered_1d` | `tests/unit/test_earth/test_layered_1d.py` |
| `ScalarImpedance`, `TensorImpedance`, `KernelImpedance` | `geopulse.earth.impedance` | `tests/unit/test_earth/test_impedance.py` |
| built-in models | `geopulse.earth.library` | `tests/unit/test_earth/test_library.py` |
| coast effect | `geopulse.earth.structured_2d` | `tests/unit/test_earth/test_structured_2d.py` |
| 3-D unstructured model | `geopulse.future.earth.unstructured_3d` (stub) | none yet |

## Assumptions and limits

- **Horizontal layers, no lateral variation.** `Layered1D` assumes the Earth under the whole network is the same stack. Real conductivity changes sideways; that is what the 2-D and 3-D classes are for.
- **A plane wave is assumed.** The relation holds when the source field is uniform and distant. Near an auroral electrojet that assumption fails, and the non-uniform source is not implemented (`geopulse.future.efield.nonuniform`).
- **The coast model is not a field solution.** {py:class}`~geopulse.earth.structured_2d.CoastalCorrection2D` is a smooth interpolation that obeys the right limits. It is not a substitute for a finite-difference magnetotelluric calculation at percent accuracy. The true 2-D solver, {py:class}`~geopulse.earth.structured_2d.Structured2D`, raises {py:class}`~geopulse.exceptions.NotImplementedYetError` (work package WP-future).
- **3-D is a stub.** `KernelImpedance.apply` and `Unstructured3D.compute_impedance` raise `NotImplementedYetError` (WP3).
- **The Quebec model needs verification.** It has five layers under a seven-layer name, and its values are flagged in the source for confirmation against the primary reference. Treat results over it as illustrative.
- **No frequency-dependent conductivity, no anisotropy.** Each layer has one real conductivity.

Next: [03 The geoelectric field](03_efield.md).
