"""``Signals.series_title``: the series of an episode (#168)."""
import pytest

from mediavocab import MediaType, Signals, Work, compare_signals, signal_hash
from mediavocab.models.signals import match_quality, merge_signals, signals_from


def pilot(series=None):
    return Signals(title="Pilot", medium=MediaType.EPISODIC_SERIES, season=1, episode=1, series_title=series)


def test_two_pilots_of_two_series_conflict():
    conflicts = compare_signals(pilot("The Office"), pilot("Lost"))
    assert [(c.signal, c.ours, c.theirs) for c in conflicts] == [("series_title", "The Office", "Lost")]
    assert match_quality(pilot("The Office"), pilot("Lost")) == 0.5


@pytest.mark.parametrize("ours, theirs", [
    ("The Office", "the office"), ("The Office", "The  Office "), ("The Office", None), (None, None), ("", "Lost"),
])
def test_one_series_or_no_series_does_not_conflict(ours, theirs):
    assert compare_signals(pilot(ours), pilot(theirs)) == []
    assert match_quality(pilot(ours), pilot(theirs)) == 1.0


def test_work_and_signals_carry_the_series():
    work = Work(title="Pilot", media_type=MediaType.EPISODIC_SERIES, season=1, episode=1, series_title="Lost")
    assert signals_from(work).series_title == "Lost"
    assert Work.from_signals(signals_from(work)).series_title == "Lost"
    assert merge_signals(pilot(), pilot("Lost")).series_title == "Lost"
    assert Signals.as_query(title="Pilot", series_title="Lost").series_title == "Lost"


def test_the_hash_does_not_read_the_series():
    assert signal_hash(pilot("Lost")) == signal_hash(pilot()) == "da7f9f3f51c0231e3eed3a2c21f775f65ec1ce58"


# The dump of mediavocab 4.0.11a2, which has no series_title.
DUMP = ('{"title":"Pilot","artist":null,"year":null,"country":null,"runtime":null,"medium":"episodic_series",'
        '"language":null,"season":1,"episode":1,"content_genres":[],"variant_kind":null,"edition":null,'
        '"region":null,"source_format":null,"fanedit_subtype":null,"include_variants":false,"content_form":null,'
        '"playback_type":null,"picture_format":null,"programme_format":null,"accessibility":[],"role":"query"}')


@pytest.mark.parametrize("series", [None, ""])
def test_signals_without_a_series_dump_as_before(series):
    assert pilot(series).model_dump_json() == DUMP


def test_signals_with_a_series_dump_it():
    assert Signals.model_validate_json(pilot("Lost").model_dump_json()).series_title == "Lost"
