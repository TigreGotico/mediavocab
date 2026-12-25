"""Brackets with two years or two countries name two things (#182)."""
import pytest

from mediavocab import MediaType, Signals, Work, compare_signals
from mediavocab.models.signals import match_quality
from mediavocab.text import IdentityConflict, compare, match_keys, merge, score, work_hash


def show(title, **kwargs):
    return Work(title=title, media_type=MediaType.EPISODIC_SERIES, **kwargs)


def pilot(series, **kwargs):
    return Work(title="Pilot", media_type=MediaType.EPISODIC_SERIES, season=1, episode=1,
                series_title=series, **kwargs)


def signals(work):
    return Signals(title=work.title, series_title=work.series_title, year=work.year, medium=work.media_type,
                   season=work.season, episode=work.episode)


TWO = [
    ("The Office (UK)", "The Office (US)"),
    ("Battlestar Galactica (1978)", "Battlestar Galactica (2004)"),
    ("Shameless [GB]", "Shameless [USA]"),
    ("Wallander (Sweden)", "Wallander (England)"),
    ("Doctor Who (2005) (UK)", "Doctor Who (1963) (UK)"),
]
ONE = [
    ("The Office (US)", "The Office"),
    ("The Office (UK)", "The Office (GB)"),
    ("The Office (UK)", "The Office (England)"),
    ("The Office (US)", "The Office (USA)"),
    ("Doctor Who (2005)", "Doctor Who (UK)"),
    ("Doctor Who (2005) (UK)", "Doctor Who (2005)"),
    # Years one apart are one year, as in the year rule.
    ("Casablanca (1942)", "Casablanca (1943)"),
    ("Amelie (English)", "Amelie (French)"),
    ("Kind of Blue (Remastered)", "Kind of Blue (2009 Remaster)"),
    ("Kind of Blue (Legacy Edition)", "Kind of Blue (Mono)"),
    # Two or three letters name a country only in capitals.
    ("Come With (us)", "Come With (it)"),
    ("Here We Are (And)", "Here We Are (Are)"),
]


@pytest.mark.parametrize("ours, theirs", TWO)
def test_two_titles_conflict(ours, theirs):
    a, b = show(ours), show(theirs)
    assert [c.field for c in compare(a, b)] == ["title"]
    assert [c.signal for c in compare_signals(signals(a), signals(b))] == ["title"]
    assert score(a, b) == 0.0
    assert match_quality(signals(a), signals(b)) == 0.0
    with pytest.raises(IdentityConflict):
        merge(a, b)


@pytest.mark.parametrize("ours, theirs", TWO)
def test_two_series_conflict(ours, theirs):
    a, b = pilot(ours), pilot(theirs)
    assert [c.field for c in compare(a, b)] == ["series_title"]
    assert [c.signal for c in compare_signals(signals(a), signals(b))] == ["series_title"]
    assert score(a, b) == 0.5
    assert match_quality(signals(a), signals(b)) == 0.5


@pytest.mark.parametrize("ours, theirs", ONE)
def test_one_name(ours, theirs):
    assert compare(show(ours), show(theirs)) == []
    assert compare(pilot(ours), pilot(theirs)) == []


def test_a_year_field_that_agrees_with_the_other_bracket():
    a, b = show("Harbour Lights (2001)", year=2004), show("Harbour Lights (2004)", year=2004)
    assert compare(a, b) == []
    assert compare(b, a) == []


def test_another_title_does_not_join_two_bracketed_titles():
    a = show("The Office (UK)", aka=["The Office"])
    b = show("The Office (US)", aka=["The Office"])
    assert [c.field for c in compare(a, b)] == ["title"]


def test_hash_and_keys_do_not_read_the_brackets():
    a, b = pilot("The Office (UK)"), pilot("The Office (US)")
    assert work_hash(a) == work_hash(b)
    assert match_keys(show("The Office (UK)")) == match_keys(show("The Office (US)"))
