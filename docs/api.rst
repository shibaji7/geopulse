API Reference
=============

Auto-generated from NumPy-style docstrings in ``src/geopulse/``. Each
module below expands to a dedicated page with all public classes,
functions, and their signatures.

Every module listed under a real package is implemented. Planned
capabilities live under ``geopulse.future`` (last section): they raise
:class:`~geopulse.exceptions.NotImplementedYetError` when called, naming their
roadmap work package. See :doc:`dev/adr/0002-stubs-live-in-future`.

Top-level package
-----------------

.. autosummary::
   :toctree: api/_autosummary
   :recursive:

   geopulse.constants
   geopulse.exceptions
   geopulse.types
   geopulse.geo
   geopulse.config
   geopulse.config.loader
   geopulse.config.schema
   geopulse.config.provenance
   geopulse.config.overrides
   geopulse.config.validate
   geopulse.config.pipeline
   geopulse.units
   geopulse.log
   geopulse.cli

B-field sources
---------------

.. autosummary::
   :toctree: api/_autosummary
   :recursive:

   geopulse.sources
   geopulse.sources.base
   geopulse.sources.synthetic
   geopulse.sources.intermagnet
   geopulse.sources.supermag

Earth models & impedance
------------------------

.. autosummary::
   :toctree: api/_autosummary
   :recursive:

   geopulse.earth
   geopulse.earth.base
   geopulse.earth.impedance
   geopulse.earth.layered_1d
   geopulse.earth.library
   geopulse.earth.structured_2d

Geoelectric field
-----------------

.. autosummary::
   :toctree: api/_autosummary
   :recursive:

   geopulse.efield
   geopulse.efield.planewave

Conductor networks
------------------

.. autosummary::
   :toctree: api/_autosummary
   :recursive:

   geopulse.network
   geopulse.network.base
   geopulse.network.powergrid
   geopulse.network.pipeline
   geopulse.network.helpers
   geopulse.network.loads
   geopulse.network.railway

Circuit solvers
---------------

.. autosummary::
   :toctree: api/_autosummary
   :recursive:

   geopulse.solver
   geopulse.solver.base
   geopulse.solver.nam
   geopulse.solver.mna

AC power flow (optional extra ``[acpf]``)
-----------------------------------------

.. autosummary::
   :toctree: api/_autosummary
   :recursive:

   geopulse.acpf
   geopulse.acpf.base
   geopulse.acpf.coupling
   geopulse.acpf.pandapower_backend

Devices
-------

.. autosummary::
   :toctree: api/_autosummary
   :recursive:

   geopulse.devices
   geopulse.devices.base
   geopulse.devices.transformer
   geopulse.devices.blocker
   geopulse.devices.harmonics

Metrics
-------

.. autosummary::
   :toctree: api/_autosummary
   :recursive:

   geopulse.metrics
   geopulse.metrics.gic
   geopulse.metrics.thd

Uncertainty quantification
--------------------------

.. autosummary::
   :toctree: api/_autosummary
   :recursive:

   geopulse.uq
   geopulse.uq.uncertain

I/O
---

.. autosummary::
   :toctree: api/_autosummary
   :recursive:

   geopulse.io
   geopulse.io.hdf5
   geopulse.io.matpower
   geopulse.io.psse_gic
   geopulse.io.iaga2002

Metrics
-------

.. autosummary::
   :toctree: api/_autosummary
   :recursive:

   geopulse.metrics
   geopulse.metrics.thd

Visualisation
-------------

.. autosummary::
   :toctree: api/_autosummary
   :recursive:

   geopulse.viz
   geopulse.viz.network_map
   geopulse.viz.network_schematic
   geopulse.viz.presets
   geopulse.viz.style
   geopulse.viz.timeseries

Planned capabilities (``geopulse.future``)
------------------------------------------

Documented stubs that raise
:class:`~geopulse.exceptions.NotImplementedYetError` and name their
roadmap work package. Each moves into its real package when implemented
(``geopulse.future.network.cable`` becomes ``geopulse.network.cable``).
See :doc:`dev/adr/0002-stubs-live-in-future`.

.. autosummary::
   :toctree: api/_autosummary
   :recursive:

   geopulse.future
   geopulse.future.devices.cp_unit
   geopulse.future.devices.half_cycle_harmonics
   geopulse.future.devices.rectifier
   geopulse.future.earth.unstructured_3d
   geopulse.future.efield.coastal
   geopulse.future.efield.convolution
   geopulse.future.efield.nonuniform
   geopulse.future.io.geojson
   geopulse.future.metrics.exceedance
   geopulse.future.metrics.hotspot
   geopulse.future.network.cable
   geopulse.future.network.graph
   geopulse.future.network.thevenin
   geopulse.future.solver.pyspice_bridge
   geopulse.future.solver.sparse
   geopulse.future.sources.swmf_mhd
   geopulse.future.uq.distributions
   geopulse.future.uq.montecarlo
   geopulse.future.uq.sensitivity
   geopulse.future.viz.spectra
