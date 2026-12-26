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
    # Only US, USA, UK, GB, AU, NZ and CA are codes, and only in capitals.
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


@pytest.mark.parametrize("medium", [MediaType.GAME, MediaType.MOVIE, MediaType.MUSIC, MediaType.BOOK,
                                    MediaType.TV, None])
def test_two_regions_of_a_release_are_one_work(medium):
    ours, theirs = "Sonic the Hedgehog (Japan)", "Sonic the Hedgehog (USA)"
    a, b = Signals(title=ours, medium=medium), Signals(title=theirs, medium=medium)
    assert compare_signals(a, b) == []
    assert match_quality(a, b) > 0.5
    if medium:
        x, y = Work(title=ours, media_type=medium), Work(title=theirs, media_type=medium)
        assert compare(x, y) == []
        assert score(x, y) > 0.5


def test_a_country_counts_only_when_both_records_are_series():
    a = Signals(title="The Office (UK)", medium=MediaType.EPISODIC_SERIES)
    for medium in (None, MediaType.MOVIE):
        b = Signals(title="The Office (US)", medium=medium)
        assert "title" not in [c.signal for c in compare_signals(a, b)]
        assert "title" not in [c.signal for c in compare_signals(b, a)]


@pytest.mark.parametrize("medium", [MediaType.EPISODIC_SERIES, MediaType.PODCAST, MediaType.AUDIO_DRAMA])
def test_each_series_kind_reads_the_country(medium):
    x, y = Work(title="The Office (UK)", media_type=medium), Work(title="The Office (US)", media_type=medium)
    assert [c.field for c in compare(x, y)] == ["title"]


@pytest.mark.parametrize("medium", [MediaType.GAME, MediaType.MOVIE, MediaType.MUSIC])
def test_two_years_count_for_every_medium(medium):
    x, y = Work(title="Doom (1993)", media_type=medium), Work(title="Doom (2016)", media_type=medium)
    assert [c.field for c in compare(x, y)] == ["title"]


@pytest.mark.parametrize("ours, theirs, conflicts", [
    ("Fargo (TV)", "Fargo (US)", []),
    ("Fargo (TV)", "Fargo (UK)", []),
    ("Fargo (Tuvalu)", "Fargo (US)", ["series_title"]),
])
def test_tv_is_no_country_code(ours, theirs, conflicts):
    assert [c.field for c in compare(pilot(ours), pilot(theirs))] == conflicts


@pytest.mark.parametrize("ours, theirs", [("US", "UK"), ("USA", "GB"), ("AU", "NZ"), ("CA", "US"),
                                          ("Germany", "France"), ("Norway", "Italy")])
def test_these_codes_and_names_in_full_are_countries(ours, theirs):
    a, b = pilot(f"Harbour Lights ({ours})"), pilot(f"Harbour Lights ({theirs})")
    assert [c.field for c in compare(a, b)] == ["series_title"]


@pytest.mark.parametrize("ours, theirs", [("DE", "FR"), ("NO", "IT"), ("PG", "MA"), ("AM", "PM"), ("CD", "TV"),
                                          ("SE", "BD"), ("DEU", "FRA"), ("UAE", "US"), ("DE", "US")])
def test_other_capitals_are_no_country(ours, theirs):
    a, b = pilot(f"Harbour Lights ({ours})"), pilot(f"Harbour Lights ({theirs})")
    assert compare(a, b) == []
    x, y = show(f"Harbour Lights ({ours})"), show(f"Harbour Lights ({theirs})")
    assert compare(x, y) == []


def test_year_fields_that_agree_outrank_the_bracket_years():
    a, b = show("King of Bays (1997)", year=1959), show("King of Bays (2011)", year=1959)
    assert compare(a, b) == []
    assert compare_signals(signals(a), signals(b)) == []
    b = show("King of Bays (2011)", year=1975)
    assert [c.field for c in compare(a, b)] == ["title", "year"]


@pytest.mark.parametrize("medium_a, medium_b", [(MediaType.BOOK, MediaType.BOOK), (MediaType.BOOK, None),
                                                (None, MediaType.BOOK)])
def test_a_year_in_brackets_does_not_split_two_books(medium_a, medium_b):
    a = Signals(title="Tales of the Wild [1825]", medium=medium_a)
    b = Signals(title="Tales of the Wild [1867]", medium=medium_b)
    assert compare_signals(a, b) == []
    assert match_quality(a, b) > 0.5
    if medium_a and medium_b:
        x, y = Work(title=a.title, media_type=medium_a), Work(title=b.title, media_type=medium_b)
        assert compare(x, y) == []
        assert score(x, y) > 0.5


@pytest.mark.parametrize("name", ["Reunion", "Réunion"])
def test_reunion_is_an_episode_word(name):
    assert compare(pilot(f"Harbour Lights ({name})"), pilot("Harbour Lights (US)")) == []


@pytest.mark.parametrize("ours, theirs", [("U.S.", "UK"), ("U.K.", "US")])
def test_codes_with_stops(ours, theirs):
    a, b = pilot(f"Harbour Lights ({ours})"), pilot(f"Harbour Lights ({theirs})")
    assert [c.field for c in compare(a, b)] == ["series_title"]
