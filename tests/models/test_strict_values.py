"""A value that no field can hold raises (spec: §5.3)."""
import pytest
from pydantic import ValidationError

from mediavocab import ContentForm, Entity, EntityKind, MediaType, Signals, Work
from mediavocab.models.signals import compare_signals


def work(**kw):
    return Work(title="Dune", media_type=MediaType.MOVIE, **kw)


def test_a_negative_runtime_of_a_work_raises():
    assert work(runtime=0).runtime == 0
    with pytest.raises(ValidationError, match="runtime"):
        work(runtime=-5)


def test_a_negative_runtime_of_signals_is_empty(caplog):
    assert Signals(runtime=0).runtime == 0
    assert Signals(runtime=-4020).runtime is None
    assert caplog.messages == ["-4020.0 is not a runtime: left empty"]


@pytest.mark.parametrize("item, name, value", [
    (work(), "year", "abc"), (work(), "runtime", -1), (work(), "media_type", MediaType.GENERIC),
    (work(), "yaer", 1984), (Signals(), "year", "abc"),
    (Entity(name="x", kind=EntityKind.PERSON), "birth_year", "abc"),
])
def test_an_assignment_is_checked(item, name, value):
    with pytest.raises((ValidationError, ValueError), match=name if name != "media_type" else "sentinel"):
        setattr(item, name, value)


def test_an_assigned_country_is_cleaned():
    item, signals = work(), Signals()
    item.country = signals.country = "UK"
    assert (item.country, signals.country) == ("GB", "GB")


@pytest.mark.parametrize("form, conflicts", [
    (None, []), (ContentForm.PRIMARY, []), (ContentForm.TRAILER, ["content_form"]),
])
def test_a_trailer_is_not_the_film(form, conflicts):
    found = compare_signals(Signals(title="Dune"), Signals(title="Dune", content_form=form))
    assert [c.signal for c in found] == conflicts
