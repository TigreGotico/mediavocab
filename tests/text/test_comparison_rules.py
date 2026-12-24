"""The rules that decide whether two values of a record agree (spec: §6.5)."""
import pytest

from mediavocab import MediaType, Signals, Work, compare_signals, signal_hash
from mediavocab.models.signals import match_quality
from mediavocab.text import IdentityConflict, compare, merge, score, score_breakdown, work_hash


def _works(field, a, b, media_type=MediaType.MOVIE):
    x, y = (Work(media_type=media_type, **{"title": "Heat", field: v}) for v in (a, b))
    return [f.field for f in compare(x, y) if f.field == field]


def _signals(field, a, b, medium=MediaType.MOVIE):
    return [f.signal for f in compare_signals(Signals(medium=medium, **{field: a}),
                                              Signals(medium=medium, **{field: b}))]


# --- runtime by medium --------------------------------------------------------

@pytest.mark.parametrize("medium,a,b,agrees", [
    # a film: at most 10 % of the longer runtime
    (MediaType.MOVIE, 5400, 6000, True),
    (MediaType.MOVIE, 5399, 6000, False),
    (MediaType.SHORT_FILM, 600, 660, True),
    (MediaType.SHORT_FILM, 600, 700, False),
    # series and episodes: not compared
    (MediaType.EPISODIC_SERIES, 1200, 3600, True),
    (MediaType.PLAYLIST, 100, 9000, True),
    # the rest keeps its tolerance
    (MediaType.MUSIC, 200, 203, True),
    (MediaType.MUSIC, 200, 204, False),
    (MediaType.PODCAST, 1800, 1861, False),
    (MediaType.BOOK, 100, 101, False),
])
def test_runtime_agrees_by_medium(medium, a, b, agrees):
    for first, second in ((a, b), (b, a)):
        assert (_works("runtime", first, second, medium) == []) is agrees
        assert (_signals("runtime", first, second, medium) == []) is agrees


def test_a_runtime_without_a_medium_on_either_side_keeps_five_seconds():
    assert _signals("runtime", 275.0, 280.0, None) == []
    assert _signals("runtime", 275.0, 290.0, None) == ["runtime"]


# --- sequel numbers -----------------------------------------------------------

@pytest.mark.parametrize("a,b", [
    ("Taxi", "Taxi 2"),
    ("Taboo II", "Taboo III"),
    ("Police Academy 5", "Police Academy 6"),
    ("Rocky II", "Rocky 3"),
    ("Rocky V", "Rocky II"),
    ("Final Fantasy VII", "Final Fantasy X"),
    ("Malcolm X", "Malcolm"),
    ("Taxi 2 (2000 film)", "Taxi 3"),
])
def test_another_sequel_number_is_another_title(a, b):
    for first, second in ((a, b), (b, a)):
        assert _works("title", first, second) == ["title"]
        assert "title" in _signals("title", first, second)


@pytest.mark.parametrize("a,b", [
    ("Rocky II", "Rocky 2"),
    ("The Godfather Part II", "The Godfather Part 2"),
    ("The Terminator", "The Terminator 1"),
    ("The Terminator I", "The Terminator"),
    ("The Terminator I", "The Terminator 1"),
    ("Final Fantasy", "Final Fantasy I"),
    ("Casablanca", "Casablanca (1942)"),
    ("The Adventures of Robin Hood 1938", "The Adventures of Robin Hood 1939"),
    ("Agent of the Secret Service 007", "Agent of the Secret Service"),
    ("Henry V", "Henry 5"),
    ("Malcolm X", "Malcolm X"),
    ("Chapter 7 of the Story", "Chapter 8 of the Story"),
])
def test_these_numbers_are_no_sequel_conflict(a, b):
    assert _works("title", a, b) == []
    assert _signals("title", a, b) == []


@pytest.mark.parametrize("a,b", [
    ("Dune", "Dune: Part One"), ("Dune", "Dune, Vol. 1"),
])
def test_number_one_after_a_part_word_is_no_number(a, b):
    assert _works("title", a, b) == []
    assert _signals("title", a, b) == []


@pytest.mark.parametrize("a,b", [("Taxi", "Taxi 1"), ("Formula", "Formula 1"), ("Interlude", "Interlude 1")])
def test_a_bare_one_is_left_to_the_title_ratio(a, b):
    assert _works("title", a, b) == ["title"]
    assert _signals("title", a, b) == ["title"]


# --- title, edition, source format, series title -----------------------------

def test_compare_signals_reads_a_moved_article_as_compare_does():
    assert _works("title", "The Matrix", "Matrix, The") == []
    assert _signals("title", "The Matrix", "Matrix, The") == []


@pytest.mark.parametrize("field,a,b", [("edition", "Director's Cut", "director's cut"),
                                       ("source_format", "VHS", "vhs")])
def test_case_does_not_count(field, a, b):
    assert _works(field, a, b) == []
    assert _signals(field, a, b) == []


@pytest.mark.parametrize("a,b,agrees", [
    ("Lost", "lost", True),
    ("The Office", "Office, The", True),
    ("Lost", "Heroes", False),
    ("Taxi", "Taxi 2", False),
])
def test_a_series_title_is_compared_as_a_title(a, b, agrees):
    series = MediaType.EPISODIC_SERIES
    assert (_works("series_title", a, b, series) == []) is agrees
    x = Work(title="Pilot", media_type=series, series_title=a)
    y = Work(title="Pilot", media_type=series, series_title=b)
    assert score(x, y) == (1.0 if agrees else 0.5)


# --- country slot -------------------------------------------------------------

def test_score_reads_two_country_slots_apart_as_compare_does():
    x = Work(title="Heat", media_type=MediaType.MOVIE, production_country="GB")
    y = Work(title="Heat", media_type=MediaType.MOVIE, publication_country="US")
    assert compare(x, y) == []
    assert score(x, y) == 1.0


# --- the error of a strict merge ---------------------------------------------

def _strict(**pairs):
    a = Work(title="Heat", media_type=MediaType.MOVIE, **{k: v[0] for k, v in pairs.items()})
    b = Work(title="Heat", media_type=MediaType.MOVIE, **{k: v[1] for k, v in pairs.items()})
    with pytest.raises(IdentityConflict) as error:
        merge(a, b, strict=True)
    return error.value


def test_strict_merge_names_each_field_that_compare_reports():
    a = Work(title="Heat", media_type=MediaType.MOVIE, year=1995)
    b = Work(title="heat", media_type=MediaType.MOVIE, year=2001)
    with pytest.raises(IdentityConflict) as error:
        merge(a, b, strict=True)
    assert (error.value.field, error.value.fields) == ("year", ["year"])
    assert error.value.values == [1995, 2001]
    both = _strict(year=(1995, 2001), language=("en", "pt"))
    assert both.fields == ["year", "language"]
    assert "'year', 'language'" in str(both)


def test_strict_merge_names_the_hash_input_when_compare_reports_nothing():
    assert _strict(runtime=(6000.0, 6200.0)).fields == ["runtime"]
    assert _strict(year=(1995, 1996)).fields == ["year"]
    assert _strict(production_country=("", "GB")).fields == ["production_country"]
    a = Work(title="Heat", media_type=MediaType.MOVIE, production_country="GB")
    b = Work(title="Heat", media_type=MediaType.MOVIE, publication_country="US")
    with pytest.raises(IdentityConflict) as error:
        merge(a, b, strict=True)
    assert error.value.values == ["GB", "US"]


# --- no hash moves ------------------------------------------------------------

def test_values_that_now_agree_keep_their_hashes():
    x = Work(title="Heat", media_type=MediaType.MOVIE, runtime=5400.0)
    y = x.model_copy(update={"runtime": 6000.0})
    assert compare(x, y) == [] and work_hash(x) != work_hash(y)
    a, b = (Signals(title="Heat", medium=MediaType.MOVIE, runtime=r) for r in (5400.0, 6000.0))
    assert compare_signals(a, b) == [] and signal_hash(a) != signal_hash(b)


# --- the sequel rule in the scores --------------------------------------------

def _scores(a, b):
    x, y = (Work(title=t, media_type=MediaType.MOVIE) for t in (a, b))
    return (score(x, y), score_breakdown(x, y).title,
            match_quality(Signals(title=a), Signals(title=b)))


@pytest.mark.parametrize("a,b", [("Taboo II", "Taboo III"), ("Taxi", "Taxi 2"), ("Malcolm X", "Malcolm")])
def test_another_sequel_number_scores_nothing(a, b):
    assert _scores(a, b) == (0.0, 0.0, 0.0)
    assert _scores(b, a) == (0.0, 0.0, 0.0)


@pytest.mark.parametrize("a,b,figure", [
    # 2 * matched characters / all characters of "rocky ii" and "rocky 2"
    ("Rocky II", "Rocky 2", 0.8),
    ("Taxi", "Taxi 1", 0.8),
    ("Taxi 2", "Taxi 2", 1.0),
])
def test_equal_sequel_numbers_keep_their_score(a, b, figure):
    assert _scores(a, b) == (figure, figure, figure)


def test_score_takes_the_best_title_that_has_the_number():
    query = Work(title="Taxi", media_type=MediaType.MOVIE)
    other = Work(title="Taxi 2", media_type=MediaType.MOVIE)
    assert score(query, other) == 0.0
    assert score(query, other.model_copy(update={"aka": ["Taxi"]})) == 1.0
