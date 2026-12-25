"""A value that no field can hold raises (spec: §5.3)."""
import pytest
from pydantic import ValidationError

from mediavocab import (
    AvailabilityWindow, ContentForm, Entity, EntityKind, EntityRef, Membership, MediaType, Release,
    Signals, TemporalState, Work,
)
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


@pytest.mark.parametrize("record, name, value", [
    (Release(work=Work(title="Heat", media_type=MediaType.MOVIE)), "match_confidence", 2.0),
    (Release(work=Work(title="Heat", media_type=MediaType.MOVIE)), "sample_rate", 0),
    (Release(work=Work(title="Heat", media_type=MediaType.MOVIE)), "frame_rate", -1.0),
    (Release(work=Work(title="Heat", media_type=MediaType.MOVIE), regions_available=["PT"]),
     "region_locked", False),
    (Release(work=Work(title="Heat", media_type=MediaType.MOVIE), region_locked=False),
     "regions_available", ["PT"]),
    (Release(work=Work(title="Heat", media_type=MediaType.MOVIE)), "availability_windows",
     [AvailabilityWindow(start="2020-01-01"), AvailabilityWindow(start="2021-01-01")]),
    (AvailabilityWindow(start="2020-01-01"), "end", "2019-01-01"),
    (Membership(entity=EntityRef(name="A", kind=EntityKind.PERSON), date_to="2020",
                temporal=TemporalState.ENDED), "temporal", TemporalState.ACTIVE),
    (Entity(name="A", kind=EntityKind.PERSON, birth_year=1950), "death_year", 1900),
    (Entity(name="A", kind=EntityKind.PERSON, birth_year=1950), "kind", EntityKind.GROUP),
    (Work(title="Heat", media_type=MediaType.MOVIE), "media_type", MediaType.GENERIC),
], ids=lambda v: v if isinstance(v, str) else "")
def test_a_refused_assignment_leaves_the_record_as_it_was(record, name, value):
    before, given = record.model_dump(), set(record.model_fields_set)
    with pytest.raises(ValueError):
        setattr(record, name, value)
    assert (record.model_dump(), record.model_fields_set) == (before, given)
