"""The rules that decide whether two values of a record agree (spec: §6.5)."""
import itertools
import time

import pytest

from mediavocab import (Credit, EntityKind, EntityRef, MediaType, RelationRole, Release, Signals, Work, compare_signals,
                        signal_hash)
from mediavocab.models.signals import match_quality, signals_from
from mediavocab.text.compare import _one_artist
from mediavocab.text.identity import same_by_initials
from mediavocab.text import IdentityConflict, compare, merge, merge_releases, score, score_breakdown, work_hash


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
    ("Agent of the Secret Service 007", "Agent of the Secret Service"),
    ("Henry V", "Henry 5"),
    ("Malcolm X", "Malcolm X"),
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


@pytest.mark.parametrize("a,b", [
    ("Chapter 7 of the Story", "Chapter 8 of the Story"), ("Iron Man 2 HD", "Iron Man 3 HD"),
    ("Symphony No. 3 in D", "Symphony No. 5 in D"), ("Saga Part II: Dawn", "Saga Part III: Dawn"),
])
def test_one_other_number_at_the_same_place_is_a_conflict(a, b):
    assert _works("title", a, b) == ["title"]
    assert _signals("title", a, b) == ["title"]
    assert _scores(a, b) == (0.0, 0.0, 0.0)


@pytest.mark.parametrize("a,b", [
    ("The Long Summer of the Red Kites 1080p", "The Long Summer of the Red Kites 720p"), ("Story of 1917 and War", "Story of 1918 and War"),
])
def test_a_tag_or_a_year_inside_is_no_number(a, b):
    assert _works("title", a, b) == []
    assert _signals("title", a, b) == []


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


def test_strict_merge_takes_what_compare_takes():
    heat = dict(title="Heat", media_type=MediaType.MOVIE)
    for first, second in (({"runtime": 6000.0}, {"runtime": 6200.0}), ({"year": 1995}, {"year": 1996}),
                          ({}, {"country": "GB"})):
        merge(Work(**heat, **first), Work(**heat, **second), strict=True)


def test_strict_merge_raises_on_two_countries():
    a = Work(title="Heat", media_type=MediaType.MOVIE, country="GB")
    b = Work(title="Heat", media_type=MediaType.MOVIE, country="US")
    with pytest.raises(IdentityConflict) as error:
        merge(a, b, strict=True)
    assert (error.value.field, error.value.values) == ("country", ["GB", "US"])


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


# --- a year at the end of a title ----------------------------------------------

@pytest.mark.parametrize("a,b", [
    ("Horrid Henry's annual 2009", "Horrid Henry's annual 2010"),
    ("The Best American Short Stories 1974", "The Best American Short Stories 1975"),
])
def test_another_year_at_the_end_of_a_title_is_another_work(a, b):
    assert _works("title", a, b) == ["title"]
    assert "title" in _signals("title", a, b)
    assert _scores(a, b) == (0.0, 0.0, 0.0)


@pytest.mark.parametrize("a,b", [
    ("Casablanca (1942)", "Casablanca (1943)"),
    ("Casablanca (1942 film)", "Casablanca"),
    ("Summer Catalogue of the Gallery 2009", "Summer Catalogue of the Gallery"),
])
def test_a_year_in_brackets_or_on_one_side_is_no_other_work(a, b):
    assert _works("title", a, b) == []
    assert _signals("title", a, b) == []


# --- whole names of artists ------------------------------------------------------

@pytest.mark.parametrize("a,b,agrees", [
    ("Simon & Garfunkel", "Simon and Garfunkel", True),
    ("The Beatles", "Beatles", True),
    ("Queen & David Bowie", "Queen", True),
    ("Queen & David Bowie", "David Bowie", True),
    ("Santana feat. Rob Thomas", "Rob Thomas", True),
    ("Crosby, Stills, Nash & Young", "Young", True),
    ("Fyodor Dostoevsky", "Fyodor Dostoyevsky", True),
    ("Prince", "Prince Royce", False),
    ("Alexander McCall Smith", "Alexander McCall", False),
    ("The Rolling Stones Tribute Band", "The Rolling Stones Tribute", False),
    ("Queen & David Bowie", "Queen & Paul Rodgers", False),
])
def test_one_artist_name_is_inside_another_only_as_a_whole_name(a, b, agrees):
    assert (_signals("artist", a, b, MediaType.MUSIC) == []) is agrees
    assert (_signals("artist", b, a, MediaType.MUSIC) == []) is agrees


# --- a subtitle on one side, for books ------------------------------------------

def _titles(a, b, medium=MediaType.BOOK, **both):
    x, y = (Signals(title=t, medium=medium, **both) for t in (a, b))
    return [c.signal for c in compare_signals(x, y)]


@pytest.mark.parametrize("a,b", [("Alien", "Alien: Covenant"), ("Dune", "Dune - Part One")])
def test_a_subtitle_on_one_side_needs_the_year_and_the_creator(a, b):
    medium = MediaType.BOOK
    assert _titles(a, b, medium, year=2017, artist="Ridley Scott") == []
    assert _titles(a, b, medium, year=2017) == ["title"]
    assert _titles(a, b, medium, artist="Ridley Scott") == ["title"]
    assert _titles(a, b, medium) == ["title"]


@pytest.mark.parametrize("medium", [MediaType.MUSIC, MediaType.MOVIE, MediaType.EPISODIC_SERIES, None])
def test_no_creator_vouches_for_a_subtitle_of_another_medium(medium):
    assert _titles("Alien", "Alien: Covenant", medium, year=2017, artist="Ridley Scott") == ["title"]


def test_a_long_title_does_not_hide_the_subtitle_of_a_book():
    title = "The Complete Illustrated History of the Royal Navy"
    assert _titles(title, title + ": II") == ["title"]
    assert _works("title", title, title + ": B", MediaType.BOOK) == ["title"]
    assert _works("title", title, title + ": B", MediaType.MOVIE) == []


def test_a_subtitle_with_another_year_or_creator_is_a_conflict():
    a = Signals(title="Alien", year=1979, artist="Ridley Scott", medium=MediaType.BOOK)
    b = Signals(title="Alien: Covenant", year=2017, artist="Ridley Scott", medium=MediaType.BOOK)
    assert [c.signal for c in compare_signals(a, b)] == ["title"]


@pytest.mark.parametrize("a,b", [
    ("Song", "Song - Live"), ("Song", "Song - Instrumental"), ("Song", "Song - Acoustic"),
    ("Song", "Song - Karaoke Version"), ("Song", "Song - Demo"), ("Song", "Song - Remix"),
    ("1989", "1989: The Remixes"), ("Requiem", "Requiem: Lacrimosa"),
    ("The Four Seasons", "The Four Seasons: Spring"),
])
def test_a_version_or_a_movement_is_not_the_whole_piece_of_music(a, b):
    assert _titles(a, b, MediaType.MUSIC, year=2000, artist="Jane Doe") == ["title"]


# --- the year of a book --------------------------------------------------------

def test_another_year_alone_is_no_conflict_between_two_books():
    assert _works("year", 1956, 1968, MediaType.BOOK) == []
    assert _signals("year", 1956, 1968, MediaType.BOOK) == []
    assert _works("year", 1956, 1968, MediaType.MOVIE) == ["year"]
    assert _signals("year", 1956, 1968) == ["year"]
    x, y = (Work(title="Stoner", media_type=MediaType.BOOK, year=v) for v in (1965, 2003))
    assert score(x, y) == 1.0 and work_hash(x) != work_hash(y)
    assert match_quality(Signals(title="Stoner", year=1965, medium=MediaType.BOOK),
                         Signals(title="Stoner", year=2003, medium=MediaType.BOOK)) == 1.0


# --- the order of the two records ---------------------------------------------

@pytest.mark.parametrize("titles", [("Dune", "Dune"), ("Dune", "Dune: Part One")])
def test_two_media_give_one_answer_in_both_orders(titles):
    pair = [(titles[0], MediaType.BOOK, 1965), (titles[1], MediaType.MOVIE, 1984)]
    works = [Work(title=t, media_type=m, year=y) for t, m, y in pair]
    bags = [Signals(title=t, medium=m, year=y, artist="Frank Herbert") for t, m, y in pair]
    for (x, y), compare_two, name in ((works, compare, "field"), (bags, compare_signals, "signal")):
        assert [getattr(c, name) for c in compare_two(x, y)] == [getattr(c, name) for c in compare_two(y, x)]
    assert score(*works) == score(*works[::-1])
    assert score_breakdown(*works) == score_breakdown(*works[::-1])
    assert match_quality(*bags) == match_quality(*bags[::-1])


# --- a volume number in brackets or with a zero in front -----------------------

@pytest.mark.parametrize("a, b", [
    ("Harbour Lights (Vol 2)", "Harbour Lights (Vol 1)"),
    ("Harbour Lights [Vol. 2]", "Harbour Lights Vol 1"),
    ("Harbour Lights-Vol 06", "Harbour Lights -Vol 02"),
    ("Harbour Lights, Vol. 06", "Harbour Lights, Vol. 2"),
    ("Harbour Lights (Volume 2) (Paperback)", "Harbour Lights (Volume 3)"),
    ("Harbour Lights (Part II)", "Harbour Lights (Part 3)"),
])
def test_two_volume_numbers_are_two_titles(a, b):
    for x, y in ((a, b), (b, a)):
        assert _signals("title", x, y, MediaType.BOOK) == ["title"]
        assert _works("title", x, y, MediaType.BOOK) == ["title"]


@pytest.mark.parametrize("a, b", [
    ("Harbour Lights (Vol 2)", "Harbour Lights Vol. 2"),
    ("Harbour Lights [Vol 02]", "Harbour Lights, Volume 2"),
    ("Harbour Lights-Vol 06", "Harbour Lights Vol. 6"),
    ("Harbour Lights (Vol 2)", "Harbour Lights"),
])
def test_one_volume_number_in_two_forms_is_one_title(a, b):
    assert _signals("title", a, b, MediaType.BOOK) == []
    assert _signals("title", b, a, MediaType.BOOK) == []


@pytest.mark.parametrize("a, b", [
    ("Jujutsu Kaisen Volume 0", "Jujutsu Kaisen Vol. 2"),
    ("Saga #0", "Saga Vol. 7"),
    ("Harbour Lights Part 0", "Harbour Lights Pt. 2"),
    ("Harbour Lights Vol. 0", "Harbour Lights Vol. 1"),
    ("Harbour Lights (Vol 0)", "Harbour Lights (Vol 1)"),
    ("Harbour Lights (Part One)", "Harbour Lights (Part Two)"),
    ("Harbour Lights (Volume One)", "Harbour Lights (Volume Two)"),
])
def test_zero_and_number_words_are_volume_numbers(a, b):
    for x, y in ((a, b), (b, a)):
        assert _signals("title", x, y, MediaType.BOOK) == ["title"]
        assert _works("title", x, y, MediaType.BOOK) == ["title"]


@pytest.mark.parametrize("a, b", [
    ("Harbour Lights (Vol 0)", "Harbour Lights Vol. 0"),
    ("Harbour Lights (Volume Two)", "Harbour Lights Vol. 2"),
    ("Harbour Lights (Part Time)", "Harbour Lights"),
])
def test_zero_and_number_words_in_two_forms_are_one_title(a, b):
    assert _signals("title", a, b, MediaType.BOOK) == []
    assert _signals("title", b, a, MediaType.BOOK) == []


@pytest.mark.parametrize("main, aka", [("Harbour Lights (Vol 2)", "Luzes"), ("Luzes", "Harbour Lights (Vol 2)")])
def test_another_volume_among_the_other_titles_does_not_score_in_either_order(main, aka):
    one = Work(title="Harbour Lights (Vol 1)", media_type=MediaType.BOOK)
    two = Work(title=main, media_type=MediaType.BOOK, aka=[aka])
    assert max(score(one, two), score(two, one)) < 0.9
    signals = [signals_from(w) for w in (one, two)]
    assert match_quality(*signals) == match_quality(*signals[::-1]) < 0.9


# --- usual forms of one artist name -------------------------------------------

@pytest.mark.parametrize("a, b", [
    ("P!nk", "Pink"),
    ("AC/DC", "ACDC"),
    ("Bach, Johann Sebastian", "Johann Sebastian Bach"),
    ("Various Artist", "Various"),
    ("Various Artists", "V.A."),
    ("Various Artists", "Various"),
])
def test_usual_forms_of_one_artist_name_agree(a, b):
    for x, y in ((a, b), (b, a)):
        assert _signals("artist", x, y, MediaType.MUSIC) == []


@pytest.mark.parametrize("a, b", [
    ("J. R. R. Tolkien", "Christopher John Reuel Tolkien"),
    ("M. Jackson", "Michael Jackson"),
    ("Dan Gelo", "D'Angelo"),
    ("The M", "Them"),
    ("H.O.S.T.", "The Host"),
    ("May-a", "Maya"),
    ("C/A/T", "Cat"),
    ("I, Robot", "Roboti"),
    ("M.I.A.", "MIA"),
    ("V & A", "Various Artists"),
    ("J. Smith", "Jane Jones"),
    ("J. Smith", "Smith"),
    ("A Tribe", "Alpha Tribe"),
    ("Plan B", "Plan Bee"),
    ("Bach, Johann Sebastian", "Johann Christian Bach"),
    ("Simon, Garfunkel", "Simon Smith"),
    ("Various Artists", "Queen"),
    ("Various Artists", "Various Cruelties"),
    ("V. A.", "Victor Adams"),
])
def test_two_artists_stay_two(a, b):
    for x, y in ((a, b), (b, a)):
        assert _signals("artist", x, y, MediaType.MUSIC) == ["artist"]


@pytest.mark.parametrize("a, b", [("P!nk", "Pink"), ("AC/DC", "ACDC")])
def test_a_merge_of_two_forms_holds_one_credit(a, b):
    def song(name):
        return Work(title="Intro", media_type=MediaType.MUSIC, credits=[Credit(
            entity=EntityRef(name=name, kind=EntityKind.PERSON), relation_role=RelationRole.PERFORMER)])

    merged = merge(song(a), song(b))
    assert [c.entity.name for c in merged.credits] == [a]
    assert work_hash(merged) == work_hash(song(a))


def _song(*credits, media_type=MediaType.MUSIC):
    return Work(title="Intro", media_type=media_type, credits=[
        Credit(entity=EntityRef(name=name, kind=EntityKind.PERSON, external_ids=ids),
               relation_role=RelationRole.PERFORMER) for name, ids in credits])


@pytest.mark.parametrize("a, b", [("AC/DC", "ACDC"), ("P!nk", "Pink")])
def test_two_ids_of_one_kind_decide_over_a_form(a, b):
    with pytest.raises(IdentityConflict):
        merge(_song((a, {"mb": "1"})), _song((b, {"mb": "2"})))


@pytest.mark.parametrize("credits", [
    [("AC/DC", {"mb": "1"}), ("ACDC", {"mb": "2"}), ("AC DC", {})],
    [("AC/DC", {"mb": "1"}), ("ACDC", {}), ("AC DC", {"dz": "5"})],
    [("Pink", {"mb": "1"}), ("P!nk", {"mb": "2"}), ("Pink", {})],
], ids=["two ids", "one name each", "one name twice"])
def test_a_merge_moves_no_id_between_forms_in_any_order(credits):
    results = []
    for order in itertools.permutations(credits):
        merged = merge(*[_song(c, media_type=MediaType.MOVIE) for c in order])
        results.append({(c.entity.name, *sorted(c.entity.external_ids.items())) for c in merged.credits})
    assert all(result == results[0] for result in results)
    assert {name for name, *_ in results[0]} == {name for name, _ in credits}
    assert {item for _, *ids in results[0] for item in ids} == {item for _, ids in credits for item in ids.items()}


# --- forms of a version mark and of a number ----------------------------------

@pytest.mark.parametrize("marked", ["Heroes (Live, 1994)", "Heroes (Live Session)", "Heroes (Remixed)"])
def test_a_version_mark_is_another_recording(marked):
    assert _signals("title", "Heroes", marked, MediaType.MUSIC) == ["title"]
    assert _signals("title", marked, "Heroes", MediaType.MUSIC) == ["title"]


@pytest.mark.parametrize("subtitle", ["The Place Where We Live", "Born to Live", "Long Live"])
def test_a_subtitle_that_ends_in_live_is_no_mark(subtitle):
    assert _signals("title", "Heaven", f"Heaven ({subtitle})", MediaType.MUSIC) == []


@pytest.mark.parametrize("a, b, medium", [
    ("Friday the 13th", "Friday the 12th", MediaType.MOVIE),
    ("Harbour Lights (Part First)", "Harbour Lights (Part Second)", MediaType.BOOK),
    ("Harbour Lights (Volume Zero)", "Harbour Lights (Volume One)", MediaType.BOOK),
])
def test_ordinals_and_zero_tell_two_titles_apart(a, b, medium):
    assert _signals("title", a, b, medium) == ["title"]
    assert _signals("title", b, a, medium) == ["title"]


@pytest.mark.parametrize("a, b", [
    ("The Thirty-Nine Steps", "The 39 Steps"),
    ("Ninety Nine Red Balloons", "99 Red Balloons"),
    ("Fifteen Men", "15 Men"),
    ("Harbour Lights (Volume Zero)", "Harbour Lights Vol. 0"),
    ("Harbour Lights (Part First)", "Harbour Lights Part 1"),
])
def test_one_number_in_words_and_digits_is_one_title(a, b):
    assert _signals("title", a, b, MediaType.BOOK) == []
    assert _signals("title", b, a, MediaType.BOOK) == []


@pytest.mark.parametrize("mark", ["- ", ": "])
def test_many_subtitle_marks_take_linear_time(mark):
    title = "x " + mark * 3000
    start = time.perf_counter()
    _signals("title", title, title + "y", MediaType.BOOK)
    assert time.perf_counter() - start < 1


@pytest.mark.parametrize("one, two", [(["Lina"], ["Li Na", "Lina"]), (["Li Na", "Lina"], ["Lina"])])
def test_a_merge_gives_the_exact_name_its_own_credit(one, two):
    merged = merge(*[_song(*[(name, {}) for name in names], media_type=MediaType.MOVIE) for names in (one, two)])
    assert sorted(c.entity.name for c in merged.credits) == ["Li Na", "Lina"]


# --- score reads the other titles of both records ------------------------------

@pytest.mark.parametrize("one, two, expected", [
    (("Luzes", ["Harbour Lights"]), ("Harbour Lights", []), 1.0),
    (("Luzes", ["Harbour Lights"]), ("Harbour Lights", ["Fanale"]), 1.0),
    # Two other titles are never compared with each other.
    (("Luzes", ["Harbour Lights"]), ("Fanale", ["Harbour Lights"]), None),
])
def test_score_is_the_same_in_both_orders(one, two, expected):
    a, b = (Work(title=title, aka=aka, media_type=MediaType.BOOK) for title, aka in (one, two))
    assert score(a, b) == score(b, a)
    assert score(a, b) == expected if expected else score(a, b) < 0.5


@pytest.mark.parametrize("one, two", [
    ("Alien 3", "Alien 2"), ("Rocky III", "Rocky II"), ("Dune Vol. 3", "Dune Vol. 2"),
])
def test_no_other_title_joins_two_numbered_main_titles(one, two):
    a = Work(title=one, aka=[two], media_type=MediaType.BOOK)
    b = Work(title=two, media_type=MediaType.BOOK)
    assert score(a, b) == score(b, a) == 0.0


# --- a phrase that ends in "live", and many brackets ---------------------------

@pytest.mark.parametrize("tail", [
    "(Love You Live)", "(Part I Live)", "(Disc I Live)", "(Act I Live)", "(Pt. I Live)", "(Remix, Long Live)",
])
def test_a_tail_that_only_looks_like_a_phrase_keeps_its_mark(tail):
    assert _signals("title", "Hot Stuff", f"Hot Stuff {tail}", MediaType.MUSIC) == ["title"]


@pytest.mark.parametrize("tail", ["(The Place Where We Live)", "(Born to Live)", "(Long Live)", "(Here I Live)"])
def test_a_phrase_that_ends_in_live_is_no_mark(tail):
    assert _signals("title", "Heaven", f"Heaven {tail}", MediaType.MUSIC) == []


@pytest.mark.parametrize("bracket", ["(a) ", "(we live) "])
def test_many_brackets_take_little_time(bracket):
    title = "x " + bracket * 3000
    start = time.perf_counter()
    _signals("title", title, title + "y", MediaType.MUSIC)
    assert time.perf_counter() - start < 0.3


@pytest.mark.parametrize("tail", ["(Every Day I Live)", "(The Night I Live)", "(The Part I Live)", "(This Side I Live)"])
def test_the_i_of_a_sentence_is_no_number(tail):
    assert _signals("title", "Heaven", f"Heaven {tail}", MediaType.MUSIC) == []


# --- an external ID that a merge drops ------------------------------------------

@pytest.mark.parametrize("kind", ["work", "release"])
def test_a_merge_warns_about_the_external_id_it_drops(caplog, kind):
    def record(ids):
        work = Work(title=f"Dropped {kind}", media_type=MediaType.MOVIE, external_ids=ids if kind == "work" else {})
        return work if kind == "work" else Release(work=work, external_ids=ids)

    join = merge if kind == "work" else merge_releases
    merged = join(record({"imdb": "tt1", "tmdb": "7", "tvdb": ""}), record({"imdb": "tt2", "tmdb": "7", "tvdb": "9"}))
    assert merged.external_ids == {"imdb": "tt1", "tmdb": "7", "tvdb": "9"}
    warnings = [r.getMessage() for r in caplog.records if r.name == "mediavocab.text.compare"]
    assert len(warnings) == 1
    assert "external_ids[imdb]" in warnings[0] and "tt2" in warnings[0]


# --- a shared other title does not hide what the main titles say ----------------

@pytest.mark.parametrize("aka", [[], ["Severnaya doroga 2"]], ids=["plain", "shared aka"])
@pytest.mark.parametrize("a, b, medium", [
    ({"title": "Northern Road: Part Two", "year": 2015}, {"title": "Northern Road", "year": 2015},
     MediaType.MOVIE),
    ({"title": "Night Shift: Short Cuts", "year": 2012}, {"title": "Night Shift", "year": 2011},
     MediaType.EPISODIC_SERIES),
], ids=["part", "spin-off"])
def test_a_shared_other_title_does_not_join_a_part_or_a_spin_off(a, b, medium, aka):
    x, y = (Signals(medium=medium, aka=aka, **fields) for fields in (a, b))
    assert [c.signal for c in compare_signals(x, y)] == ["title"]
    assert [c.signal for c in compare_signals(y, x)] == ["title"]


INITIALS = [
    ("J. R. R. Tolkien", "John Ronald Reuel Tolkien"),
    ("J.R.R. Tolkien", "Tolkien, John Ronald Reuel"),
    ("G. W. Pabst", "Georg Wilhelm Pabst"),
    ("Robert M. Young", "Robert Milton Young"),
    ("Jerome K. Jerome", "Jerome Klapka Jérôme"),
]


@pytest.mark.parametrize("a, b", INITIALS)
def test_compare_signals_reads_initials(a, b):
    for x, y in ((a, b), (b, a)):
        assert _signals("artist", x, y, MediaType.MUSIC) == []


@pytest.mark.parametrize("a, b", [
    ("M. Jackson", "Marlon Jackson"),                   # one single initial
    ("A Tribe", "Alpha Tribe"),
    ("JRR Tolkien", "John Ronald Reuel Tolkien"),       # "JRR" can be a name
    ("J. R. Tolkien", "John Ronald Reuel Tolkien"),     # another number of names
    ("J. R. K. Tolkien", "John Ronald Reuel Tolkien"),  # another initial
    ("J. R. R. Tolkien", "John Ronald Reuel Tolkein"),  # another family name
    ("John R. Tolkien", "James R. Tolkien"),            # another first name
    ("J. Ronald Reuel Tolkien", "John Ronald Reuel Tolkien"),
    ("J. R. R. Tolkien & Ann Lee", "John Ronald Reuel Tolkien"),
    ("王 小 明", "王小 小華 明"),
])
def test_initials_that_do_not_name_one_artist(a, b):
    assert not same_by_initials(a, b) and not same_by_initials(b, a)


@pytest.mark.parametrize("a, b", INITIALS)
def test_initials_join_no_credit_no_id_and_no_hash(a, b):
    def song(name, ident):
        return Work(title="Intro", media_type=MediaType.MUSIC, credits=[Credit(
            entity=EntityRef(name=name, kind=EntityKind.PERSON, external_ids={ident: "1"}),
            relation_role=RelationRole.PERFORMER)])

    first, second = song(a, "imdb"), song(b, "wikidata")
    assert [c.field for c in compare(first, second)] == []
    assert not _one_artist(first, second)
    with pytest.raises(IdentityConflict, match="artist"):
        merge(first, second)
    assert [(c.entity.name, c.entity.external_ids) for c in merge(first, second, strict=False).credits] == [
        (a, {"imdb": "1"})]
    assert work_hash(first) != work_hash(second)
    assert signal_hash(Signals(artist=a, medium=MediaType.MUSIC)) != signal_hash(Signals(artist=b, medium=MediaType.MUSIC))


def test_a_subtitle_of_a_book_is_vouched_by_initials():
    ours = Signals(medium=MediaType.BOOK, title="Educated", year=2018, artist="J. R. R. Tolkien")
    theirs = Signals(medium=MediaType.BOOK, title="Educated: The Story of a Girl", year=2018, artist="John Ronald Reuel Tolkien")
    assert compare_signals(ours, theirs) == []
