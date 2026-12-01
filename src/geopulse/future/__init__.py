"""Planned capabilities: documented stubs that raise ``NotImplementedYetError``.

The packages here mirror where each capability will live once it is
implemented (``geopulse.future.network.cable`` will become
``geopulse.network.cable``). The real packages hold only working code, so
this package is the honest list of what is not there yet: every module has
its full docstring and signatures, and raises
:class:`~geopulse.exceptions.NotImplementedYetError` naming its roadmap
work package when called.

A module graduates into its real package when it is implemented. The old
stub paths were never functional, so they are not kept as aliases.
"""
