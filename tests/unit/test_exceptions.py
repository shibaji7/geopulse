"""Tests for :mod:`geopulse.exceptions`: hierarchy, messages, pickling, exit codes."""

from __future__ import annotations

import pickle
import warnings

import pytest

from geopulse import exceptions as ex

ALL_ERRORS = [
    ex.ConfigurationError,
    ex.UnknownNameError,
    ex.MissingParameterError,
    ex.DataError,
    ex.ShapeMismatchError,
    ex.TopologyError,
    ex.ConvergenceError,
    ex.OptionalDependencyError,
    ex.NotImplementedYetError,
]


def _make(cls: type[ex.GeoPulseError]) -> ex.GeoPulseError:
    """Build a representative instance of each class (their signatures differ)."""
    if cls is ex.OptionalDependencyError:
        return cls("pandapower", "acpf", feature="the AC backend")
    if cls is ex.NotImplementedYetError:
        return cls("Thing.method", "WP9")
    if cls is ex.ConvergenceError:
        return cls("did not converge", iterations=12, residual=3.5e-4, hint="loosen tol")
    return cls("something is wrong", hint="look at x")


class TestHierarchy:
    @pytest.mark.parametrize("cls", ALL_ERRORS)
    def test_every_error_is_a_geopulse_error(self, cls):
        assert issubclass(cls, ex.GeoPulseError)
        assert issubclass(cls, Exception)

    @pytest.mark.parametrize(
        ("cls", "builtin"),
        [
            (ex.DataError, ValueError),
            (ex.ShapeMismatchError, ValueError),
            (ex.MissingParameterError, KeyError),
            (ex.UnknownNameError, KeyError),
            (ex.OptionalDependencyError, ImportError),
            (ex.NotImplementedYetError, NotImplementedError),
        ],
    )
    def test_also_the_matching_builtin(self, cls, builtin):
        assert issubclass(cls, builtin)

    def test_unknown_name_is_a_configuration_error(self):
        assert issubclass(ex.UnknownNameError, ex.ConfigurationError)

    def test_shape_mismatch_is_a_data_error(self):
        assert issubclass(ex.ShapeMismatchError, ex.DataError)

    def test_warning_classes(self):
        assert issubclass(ex.AssumptionWarning, ex.GeoPulseWarning)
        assert issubclass(ex.GeoPulseWarning, UserWarning)

    def test_all_lists_every_public_name(self):
        public = {
            n
            for n, obj in vars(ex).items()
            if isinstance(obj, type) and obj.__module__ == ex.__name__
        }
        assert public == set(ex.__all__)


class TestMessages:
    def test_hint_is_appended_on_its_own_line(self):
        e = ex.ConfigurationError("bad key 'x'", hint="check the spelling")
        assert str(e) == "bad key 'x'\n  hint: check the spelling"
        assert e.hint == "check the spelling"

    def test_no_hint_no_suffix(self):
        assert str(ex.DataError("bad data")) == "bad data"

    def test_keyerror_message_is_not_quoted(self):
        """``KeyError.__str__`` repr-quotes its message; GeoPulse errors must not."""
        assert str(ex.MissingParameterError("acpf.v_tol is TBD")) == "acpf.v_tol is TBD"
        assert str(ex.UnknownNameError("No such earth model: 'x'")) == "No such earth model: 'x'"

    def test_not_implemented_message(self):
        e = ex.NotImplementedYetError("Foo.bar", "WP3")
        assert str(e) == "Foo.bar is not yet implemented. See GeoPulse roadmap work package WP3."
        assert (e.feature, e.work_package) == ("Foo.bar", "WP3")

    def test_not_implemented_default_work_package(self):
        assert ex.NotImplementedYetError("Foo").work_package == "TBD"

    def test_optional_dependency_names_the_extra(self):
        e = ex.OptionalDependencyError("pandapower", "acpf", feature="the AC backend")
        assert "the AC backend requires" in str(e)
        assert "'pandapower'" in str(e)
        assert "pip install 'geopulse[acpf]'" in str(e)
        assert (e.package, e.extra) == ("pandapower", "acpf")

    def test_optional_dependency_without_feature(self):
        assert str(ex.OptionalDependencyError("x", "y")).startswith("This feature requires")

    def test_convergence_error_carries_numbers(self):
        e = ex.ConvergenceError("no luck", iterations=7, residual=1e-3)
        assert (e.iterations, e.residual) == (7, 1e-3)


class TestPickle:
    @pytest.mark.parametrize("cls", ALL_ERRORS)
    def test_round_trip_preserves_type_message_and_attributes(self, cls):
        original = _make(cls)
        clone = pickle.loads(pickle.dumps(original))
        assert type(clone) is cls
        assert str(clone) == str(original)
        assert clone.args == original.args
        assert clone.__dict__ == original.__dict__

    def test_not_implemented_message_is_not_formatted_twice(self):
        clone = pickle.loads(pickle.dumps(ex.NotImplementedYetError("Foo.bar", "WP3")))
        assert str(clone).count("is not yet implemented") == 1

    def test_optional_dependency_hint_survives(self):
        clone = pickle.loads(pickle.dumps(ex.OptionalDependencyError("p", "e")))
        assert clone.hint == "pip install 'geopulse[e]'"


class TestExitCodes:
    @pytest.mark.parametrize(
        ("cls", "code"),
        [
            (ex.GeoPulseError, 1),
            (ex.ConfigurationError, 2),
            (ex.UnknownNameError, 2),
            (ex.MissingParameterError, 2),
            (ex.DataError, 3),
            (ex.ShapeMismatchError, 3),
            (ex.TopologyError, 3),
            (ex.ConvergenceError, 4),
            (ex.NotImplementedYetError, 5),
            (ex.OptionalDependencyError, 6),
        ],
    )
    def test_documented_exit_codes(self, cls, code):
        assert cls.exit_code == code


class TestWarnings:
    def test_assumption_warning_is_filterable(self):
        with warnings.catch_warnings(record=True) as caught:
            warnings.simplefilter("always")
            warnings.warn("K is a placeholder", ex.AssumptionWarning, stacklevel=1)
        assert [w.category for w in caught] == [ex.AssumptionWarning]

    def test_assumption_warning_can_be_escalated(self):
        with warnings.catch_warnings():
            warnings.simplefilter("error", ex.AssumptionWarning)
            with pytest.raises(ex.AssumptionWarning):
                warnings.warn("K is a placeholder", ex.AssumptionWarning, stacklevel=1)
