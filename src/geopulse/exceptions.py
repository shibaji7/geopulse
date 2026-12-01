"""Exceptions and warnings used across GeoPulse.

Every GeoPulse error derives from :class:`GeoPulseError`, so one ``except``
clause catches them all. Where a standard-library type describes the
problem too, the GeoPulse class also derives from it (``DataError`` is a
``ValueError``, ``OptionalDependencyError`` an ``ImportError``, ...), so
existing ``except ValueError`` code keeps working.

::

    GeoPulseError
     +- ConfigurationError            bad file, typo key, bad override or choice
     |   +- UnknownNameError (KeyError)   a name is not in a registry
     +- MissingParameterError (KeyError)  a parameter is still ``TBD``
     +- DataError (ValueError)            malformed or missing input data
     |   +- ShapeMismatchError
     +- TopologyError                     the network is not a valid circuit
     +- ConvergenceError                  an iteration did not converge
     +- OptionalDependencyError (ImportError)  an optional extra is missing
     +- NotImplementedYetError (NotImplementedError)  planned, not coded
    GeoPulseWarning (UserWarning)
     +- AssumptionWarning                 a result rests on a placeholder

Each class carries an ``exit_code`` used by the command-line interface.

Convention (see ``docs/dev/conventions.md``): raise an error when no
meaningful result is possible; *return* a flagged result when the failure
is the physics (an AC power flow that does not converge); warn with
:class:`AssumptionWarning` when a result is valid but rests on an
unsourced placeholder.
"""

from __future__ import annotations

from typing import Any, ClassVar

__all__ = [
    "AssumptionWarning",
    "ConfigurationError",
    "ConvergenceError",
    "DataError",
    "GeoPulseError",
    "GeoPulseWarning",
    "MissingParameterError",
    "NotImplementedYetError",
    "OptionalDependencyError",
    "ShapeMismatchError",
    "TopologyError",
    "UnknownNameError",
]


def _rebuild(cls: type[GeoPulseError], args: tuple[Any, ...]) -> GeoPulseError:
    """Recreate an exception without calling its ``__init__`` (used when unpickling).

    Subclasses build their message from structured arguments, so calling
    ``cls(*self.args)`` on the *formatted* message would format it twice.
    """
    obj = cls.__new__(cls)
    BaseException.__init__(obj, *args)
    return obj


class GeoPulseError(Exception):
    """Base class of every GeoPulse error.

    Each class also has a class-level ``exit_code``: the process exit
    status the ``geopulse`` command uses when the error ends a command.

    Parameters
    ----------
    message : str
        What went wrong. Name the setting, module or file to look at.
    hint : str, optional
        One line on how to fix it; appended to ``str(exc)``.

    Attributes
    ----------
    hint : str or None
        The fix suggestion, if one was given.
    """

    exit_code: ClassVar[int] = 1

    def __init__(self, message: str = "", *, hint: str | None = None) -> None:
        super().__init__(message)
        self.hint = hint

    def __str__(self) -> str:
        """Return the message, with the hint on a second line when there is one."""
        # BaseException.__str__ directly: KeyError.__str__ would wrap the
        # message in quotes (its repr), which is ugly in a CLI error line.
        text = BaseException.__str__(self)
        return f"{text}\n  hint: {self.hint}" if self.hint else text

    def __reduce__(self) -> tuple[Any, ...]:
        """Pickle support: Monte-Carlo and multiprocessing workers pickle exceptions."""
        return (_rebuild, (type(self), self.args), self.__dict__.copy())


class ConfigurationError(GeoPulseError):
    """A configuration file, parameter file, override or option is invalid."""

    exit_code = 2


class UnknownNameError(ConfigurationError, KeyError):
    """A name (earth model, preset, theme, ...) is not in its registry.

    Derives from :class:`KeyError` so lookups that used to raise a bare
    ``KeyError`` stay compatible.
    """


class MissingParameterError(GeoPulseError, KeyError):
    """A parameter is ``TBD`` (status ``unknown``): the code refuses to guess its value."""

    exit_code = 2


class DataError(GeoPulseError, ValueError):
    """Input data is malformed, missing, or has the wrong units."""

    exit_code = 3


class ShapeMismatchError(DataError):
    """Array shapes do not match the expected contract."""


class TopologyError(GeoPulseError):
    """The network is not a valid circuit (isolated node, no earth path, singular system)."""

    exit_code = 3


class ConvergenceError(GeoPulseError):
    """A numerical iteration did not converge.

    Not used for AC power flow: there, non-convergence is a physical
    result and is reported by ``ACPFResult.converged`` instead.

    Parameters
    ----------
    message : str
        What failed to converge.
    iterations : int, optional
        Iterations performed.
    residual : float, optional
        Final residual.
    hint : str, optional
        How to fix it.
    """

    exit_code = 4

    def __init__(
        self,
        message: str = "",
        *,
        iterations: int | None = None,
        residual: float | None = None,
        hint: str | None = None,
    ) -> None:
        super().__init__(message, hint=hint)
        self.iterations = iterations
        self.residual = residual


class OptionalDependencyError(GeoPulseError, ImportError):
    """A feature needs an optional extra that is not installed.

    Parameters
    ----------
    package : str
        The missing import name (e.g. ``"pandapower"``).
    extra : str
        The ``geopulse[...]`` extra that installs it (e.g. ``"acpf"``).
    feature : str, optional
        What needed it (e.g. ``"PandapowerBackend"``).
    """

    exit_code = 6

    def __init__(self, package: str, extra: str, *, feature: str | None = None) -> None:
        needed = f"{feature} requires" if feature else "This feature requires"
        super().__init__(
            f"{needed} the optional dependency {package!r}.",
            hint=f"pip install 'geopulse[{extra}]'",
        )
        self.package = package
        self.extra = extra
        self.feature = feature


class NotImplementedYetError(GeoPulseError, NotImplementedError):
    """A feature that is on the roadmap but not coded yet.

    Parameters
    ----------
    feature : str
        Short human-readable feature name (e.g. ``"TensorImpedance.apply"``).
    work_package : str, optional
        Roadmap work-package identifier (e.g. ``"WP2"``). Default: ``"TBD"``.
    """

    exit_code = 5

    def __init__(self, feature: str, work_package: str = "TBD") -> None:
        super().__init__(
            f"{feature} is not yet implemented. See GeoPulse roadmap work package {work_package}."
        )
        self.feature = feature
        self.work_package = work_package


class GeoPulseWarning(UserWarning):
    """Base class of every warning GeoPulse emits."""


class AssumptionWarning(GeoPulseWarning):
    """A result rests on an assumed placeholder rather than a sourced value.

    Filter it like any warning, or set ``policy.assumed = "error"`` to turn
    it into a failure for publication runs.
    """
