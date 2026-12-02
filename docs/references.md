# References

Every work cited in the documentation, with where it is used. Citations are copied from the module docstrings, `README.md`, `ROADMAP.md` and `benchmarks/` of the repository; an entry whose full bibliographic data is not in the repository is marked *(bibliographic details to be completed)* rather than guessed. Chapters are linked as [01 Sources](theory/01_sources.md), [02 Earth models](theory/02_earth_models.md), [03 E-field](theory/03_efield.md), [04 Networks](theory/04_networks.md), [05 Solver](theory/05_solver.md), [06 Devices](theory/06_devices.md), [07 AC power-flow coupling](theory/07_acpf.md), [08 Uncertainty](theory/08_uq.md) and [09 Metrics](theory/09_metrics.md).

## Earth impedance and the geoelectric field

- Wait, J. R. (1954). On the relation between telluric currents and the Earth's magnetic field. *Geophysics*, 19(2), 281-289.
  Used in: [02](theory/02_earth_models.md), [03](theory/03_efield.md). The layered-Earth surface-impedance recursion in `geopulse.earth.layered_1d` and `geopulse.earth.impedance`.
- Weaver, J. T. (1994). *Mathematical Methods for Geo-Electromagnetic Induction*. Research Studies Press.
  Used in: [02](theory/02_earth_models.md). Conductivity-contrast background of the 2-D structured Earth model (`geopulse.earth.structured_2d`).
- Boteler, D. H., & Pirjola, R. J. (1998). The complex-image method for calculating the magnetic and electric fields at the surface of the Earth by the auroral electrojet. *Geophysical Journal International*, 132(1), 31-40.
  Used in: [02](theory/02_earth_models.md), [03](theory/03_efield.md). The observation that the TM mode is more perturbed than TE (`structured_2d`); the planned coastal correction (`geopulse.future.efield.coastal`).
- Fernberg, P. (2012). *One-Dimensional Earth Resistivity Models for Selected Areas of Continental United States and Alaska*. EPRI Technical Update 1026430.
  Used in: [02](theory/02_earth_models.md). Source of the regional 1-D models (`geopulse.earth.library`).
- Boteler, D. H., et al. (various dates). Québec regional 1-D conductivity models used for GIC simulation. *(bibliographic details to be completed)*
  Used in: [02](theory/02_earth_models.md). The `quebec_7layer` model in `geopulse.earth.library`.
- Weygand, J. M., et al. (2011). *JGR Space Physics*. https://doi.org/10.1029/2010JA016177 *(title and remaining details to be completed)*
  Used in: [01](theory/01_sources.md). The Spherical Elementary Current System technique for the planned SECS source (`ROADMAP.md`).

## Networks and the GIC solve

- Boteler, D. H. (2014). Methodology for simulation of geomagnetically induced currents in power systems. *Journal of Space Weather and Space Climate*, 4, A21.
  Used in: [04](theory/04_networks.md), [05](theory/05_solver.md), [06](theory/06_devices.md). The nodal-admittance (NAM) method and its power-industry use; Sec. 5 for the redistribution of GIC when a neutral blocker is added (`geopulse.network.helpers`, `geopulse.devices.blocker`).
- Pirjola, R. J., Boteler, D. H., Tuck, L., & Marsal, S. (2022). The Lehtinen-Pirjola method modified for efficient modelling of geomagnetically induced currents in multiple voltage levels of a power network. *Annales Geophysicae*, 40, 205-215. https://doi.org/10.5194/angeo-40-205-2022
  Used in: [05](theory/05_solver.md). The LPm formulation; Eq. 5 for the injected-current vector and Sec. 3 for the symmetric positive-definite structure (`geopulse.solver.nam`).
- Lehtinen, M., & Pirjola, R. (1985). Currents produced in earthed conductor networks by geomagnetically-induced electric fields. *Annales Geophysicae*, 3, 479-484.
  Used in: [05](theory/05_solver.md). The original LP method (historical), cited in `geopulse.solver.nam`.
- Horton, R., Boteler, D., Overbye, T. J., Pirjola, R., & Dugan, R. C. (2012). A test case for the calculation of geomagnetically induced currents. *IEEE Transactions on Power Delivery*, 27(4), 2368-2373.
  Used in: [04](theory/04_networks.md), [05](theory/05_solver.md), [06](theory/06_devices.md). The EPRI 21-bus benchmark (`benchmarks/horton2012/`); Table VII (GIC into each substation ground, reproduced within 1 %); Table I (substation coordinates); Appendix A3 and A7 (WGS84 projection, `geopulse.geo`); Table IX (WGS84 eccentricity, `geopulse.constants`).
- LANL-ANSI. PowerModelsGMD.jl, test case `epri21.m` (BSD-3-Clause). https://github.com/lanl-ansi/PowerModelsGMD.jl
  Used in: [04](theory/04_networks.md), [05](theory/05_solver.md). The MATPOWER transcription of the Horton case read by `geopulse.io.matpower`.
- Pulkkinen, A., et al. (2017). GIC benchmark test suite. *(bibliographic details to be completed)*
  Used in: [05](theory/05_solver.md). Case study 24 (`examples/case_studies/case_24_pulkkinen_benchmark_2017.py`): a field-direction sweep on the Horton network; the original test-case topologies are not transcribed yet.
- Boteler, D. H., & Cookson, M. J. (1986). Telluric currents and their effects on pipelines in the Cook Strait region of New Zealand. *Materials Performance*, 25(3), 27-32.
  Used in: [04](theory/04_networks.md). The equivalent-pi model of a buried pipeline segment (`geopulse.network.pipeline`).
- Boteler, D. H. (1997). Distributed-source transmission line theory for electromagnetic induction studies. In *Supplement of the Proceedings of the 1997 Zurich EMC Symposium*, 401-408.
  Used in: [04](theory/04_networks.md). The DSTL pipe-to-soil voltage model and its analytic solution (`geopulse.network.pipeline`, `examples/04_pipeline_dstl.py`).
- Pulkkinen, A., Pirjola, R., & Viljanen, A. (2001). Determination of ground conductivity and system parameters for optimal modeling of geomagnetically induced current flow in technological systems. *Earth, Planets and Space*, 53(8), 803-813.
  Used in: [04](theory/04_networks.md). Pipeline and system parameter determination (`geopulse.network.pipeline`).

## Railway networks (in review, shibaji7/geopulse#12)

DOIs below were supplied by D. Boteler and verified; see [04](theory/04_networks.md).

- Patterson, C. J., Wild, J. A., Beggan, C. D., Richardson, G. S., & Boteler, D. H. (2024). Modelling electrified railway signalling misoperations during extreme space weather events in the UK. *Scientific Reports*, 14, 1583. https://doi.org/10.1038/s41598-024-51390-3
- Patterson, C. J., Wild, J. A., & Boteler, D. H. (2023). Modeling "wrong side" failures caused by geomagnetically induced currents in electrified railway signaling systems in the UK. *Space Weather*, 21, e2023SW003625. https://doi.org/10.1029/2023SW003625
- Patterson, C. J., Wild, J. A., & Boteler, D. H. (2023). Modeling the impact of geomagnetically induced currents on electrified railway signalling systems in the United Kingdom. *Space Weather*, 21, e2022SW003385. https://doi.org/10.1029/2022SW003385
- Boteler, D. H. (2021). Modeling geomagnetic interference on railway signaling track circuits. *Space Weather*, 19, e2020SW002609. https://doi.org/10.1029/2020SW002609
- Boteler, D. H. (2020). Introduction to Special Issue on Geomagnetic Interference to Railway Track Circuits in Sweden. *Infrastructure Resilience Risk Reporter*, 1(10), 4-9. https://carleton.ca/irrg/journal/
- Alm, E. (1956 / trans. 2020). Measures against geomagnetic disturbances in the entire DC track circuit for automatic signalling systems. *Infrastructure Resilience Risk Reporter*, 1(10), 10-27.
- Lejdström, B., & Svensson, S. (1956 / trans. 2020). Calculation of geomagnetic interference voltages in track circuits. *Infrastructure Resilience Risk Reporter*, 1(10), 28-51.

  Used in: [04](theory/04_networks.md), the planned `RailwayNetwork` model and the railway case studies (`examples/case_studies/README.md`).

## Devices

- Mate, A., Overbye, T. J., Weiss, K. R., & Trakas, D. N. (2021). Modeling and Simulation of Cascading Contingencies Considering Geomagnetic Disturbances. arXiv:2101.05042.
  Used in: [06](theory/06_devices.md). Sec. II-D, eqns 5 to 9: the top-oil and hot-spot model with Tustin discretisation; Table IV row 1 for the default parameters; Fig. 4 (triangular field) and Fig. 5 (hot-spot curves) reproduced by `examples/05_transformer_hotspot.py` (`geopulse.devices.transformer`).
- Kappenman, J.; Overbye, T. J. & Shetye, K. S.; NERC TPL-007 committee data. *(bibliographic details to be completed)*
  Used in: [06](theory/06_devices.md), [07](theory/07_acpf.md). Named in `config/defaults/devices.toml` and the harmonic table as the literature against which the placeholder K-factors and harmonic injection must be calibrated; the linear dQ = K |I_eff| V_pu model.
- Walling and Khan (1991), "W&K 1991": transformer saturation (half-cycle) curves. *(named in the title of shibaji7/geopulse#11 and in `ROADMAP.md`; full bibliographic details to be completed)*
  Used in: [06](theory/06_devices.md). The saturation curves the planned model-based `geopulse.future.devices.half_cycle_harmonics` (`ROADMAP.md`, v0.3.0) needs; `benchmarks/walling_khan_1991/README.md` gives the CSV format.
- Bolduc, L., Granger, M., Paré, G., Saintonge, J., & Brophy, L. (2005). Development of a DC current-blocking device for transformer neutrals. *IEEE Transactions on Power Delivery*, 20(1), 163-168.
  Used in: [06](theory/06_devices.md). The neutral DC-blocking device modelled by `geopulse.devices.blocker`.
- IEEE Std 1613-2009. *IEEE Standard Environmental and Testing Requirements for Communications Networking Devices Installed in Electric Power Substations*.
  Used in: [06](theory/06_devices.md). Voltage-rating context for the blocker (`geopulse.devices.blocker`).
- IEEE Std 519-2014. *IEEE Recommended Practice and Requirements for Harmonic Control in Electric Power Systems*.
  Used in: [09](theory/09_metrics.md). The THD definition the planned `metrics.thd` follows (`ROADMAP.md`). No limits from the standard are encoded in the code.

## AC power flow and loads

- Kundur, P. (1994). *Power System Stability and Control*. *(publisher and further details to be completed)*
  Used in: [07](theory/07_acpf.md). Sec. 7.2, the ZIP load model (`geopulse.network.loads`).
- pandapower. https://www.pandapower.org/ *(authors and citation to be completed)*
  Used in: [07](theory/07_acpf.md). The Newton-Raphson AC power flow behind `geopulse.acpf.pandapower_backend`.

## Metrics and statistics

- North American Electric Reliability Corporation. TPL-007-4, *Transmission System Planned Performance for Geomagnetic Disturbance Events* (the GIC-90 convention).
  Used in: [09](theory/09_metrics.md). The 90th percentile reported by `metrics.gic.summary_stats`.
- Pulkkinen, A., Bernabeu, E., Eichner, J., Beggan, C., & Thomson, A. W. P. (2012). Generation of 100-year geoelectric hazard maps for the mid-Atlantic United States. *Space Weather*, 10(4), S04003. https://doi.org/10.1029/2011SW000750
  Used in: [09](theory/09_metrics.md). The empirical exceedance-curve estimator of `metrics.gic.exceedance_curve`.

## Software

- Hunter, J. D. (2007). Matplotlib: A 2D graphics environment. *Computing in Science & Engineering*, 9(3), 90-95.
  Used in: the figure style guide ([Figures](dev/figures.md)) and `geopulse.viz`.
