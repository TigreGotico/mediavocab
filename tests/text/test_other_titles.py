"""Signals.aka, signals_from and match_keys (spec: §6.5)."""
import time

import pytest
from pydantic import ValidationError

from mediavocab import (
    Credit, EntityKind, EntityRef, LocalizedTitle, MediaType, RelationRole,
    Signals, Work, compare_signals, match_quality, merge_signals, signal_hash, signals_from,
)
from mediavocab.text import compare, match_keys, score


def _conflicts(title_a, title_b, aka_a=(), aka_b=(), medium=MediaType.MOVIE, **both):
    a = Signals(title=title_a, aka=list(aka_a), medium=medium, **both)
    b = Signals(title=title_b, aka=list(aka_b), medium=medium, **both)
    forward = [c.signal for c in compare_signals(a, b)]
    assert forward == [c.signal for c in compare_signals(b, a)]
    return forward


@pytest.mark.parametrize("aka_a,aka_b", [
    (["Le Démon du village"], []),
    ([], ["A Rural Demon"]),
])
def test_a_known_title_of_one_side_agrees_with_the_main_title_of_the_other(aka_a, aka_b):
    assert _conflicts("A Rural Demon", "Le Démon du village", aka_a, aka_b) == []


@pytest.mark.parametrize("a,b,shared,medium", [
    ("The Fellowship of the Ring", "The Two Towers", "The Lord of the Rings", MediaType.MOVIE),
    ("Rose", "Dalek", "Doctor Who", MediaType.EPISODIC_SERIES),
    ("A Rural Demon", "Le Démon du village", "Demonio rural", MediaType.MOVIE),
])
def test_two_other_titles_alone_join_nothing(a, b, shared, medium):
    assert _conflicts(a, b, [shared], [shared], medium) == ["title"]
    x, y = (Signals(title=t, aka=[shared], medium=medium) for t in (a, b))
    assert match_quality(x, y) == match_quality(x.model_copy(update={"aka": []}), y.model_copy(update={"aka": []}))


@pytest.mark.parametrize("short", ["!", "★", "V", "x"])
def test_a_sign_or_one_latin_letter_joins_nothing(short):
    assert _conflicts("Alpha One", "Zeta Movie", [short], [short]) == ["title"]
    assert _conflicts("Alpha One", short, [short]) == ["title"]
    x, y = (Work(title="Alpha One", aka=[short], media_type=MediaType.MOVIE),
            Work(title=short, media_type=MediaType.MOVIE))
    assert score(y, x) == score(y, x.model_copy(update={"aka": []}))
    assert [c.field for c in compare(x, y)] == ["title"]


@pytest.mark.parametrize("short", ["愛", "7"])
def test_one_cjk_character_or_digit_is_a_title(short):
    assert _conflicts("Alpha One", short, [short]) == []


def test_other_titles_that_differ_keep_the_conflict():
    assert _conflicts("A Rural Demon", "Le Démon du village", ["The Imp"], ["Der Kobold"]) == ["title"]


@pytest.mark.parametrize("a,b", [("Taxi", "Taxi 2"), ("Annual 2009", "Annual 2010"), ("Rocky II", "Rocky III")])
def test_no_other_title_joins_two_numbers_of_one_title(a, b):
    assert _conflicts(a, b, ["The Ride"], [a, "The Ride"]) == ["title"]


def test_an_other_title_passes_the_number_rule():
    assert _conflicts("Pervoe delo", "First Case", ["First Case 2"], []) == ["title"]
    assert _conflicts("Pervoe delo", "First Case II", ["First Case 2"], []) == []


def test_an_other_title_passes_the_subtitle_rule_of_books():
    book = MediaType.BOOK
    assert _conflicts("Duna", "Dune: Messiah", ["Dune"], [], book) == ["title"]
    assert _conflicts("Duna", "Dune: Messiah", ["Dune"], [], book, year=1969, artist="Frank Herbert") == []


@pytest.mark.parametrize("short", ["", "  "])
def test_an_empty_other_title_joins_nothing(short):
    assert _conflicts("A Rural Demon", "Le Démon du village", [short], [short]) == ["title"]


def test_the_hash_does_not_read_other_titles():
    assert signal_hash(Signals(title="Dune", aka=["Duna"])) == signal_hash(Signals(title="Dune"))


def test_merged_signals_keep_every_other_title():
    merged = merge_signals(Signals(title="Dune", aka=["Duna"]), Signals(aka=["Wüstenplanet", "Duna"]))
    assert merged.aka == ["Duna", "Wüstenplanet"]


def test_an_unknown_signal_still_raises():
    with pytest.raises(ValidationError):
        Signals(title="Dune", akas=["Duna"])


def _credit(name, role):
    return Credit(entity=EntityRef(name=name, kind=EntityKind.PERSON), relation_role=role)


def test_signals_from_a_stored_work():
    work = Work(title="Dune", media_type=MediaType.MOVIE, year=2021, runtime=9300.0,
                production_country="US", language="en", aka=["Duna", "Dune"],
                localized_titles=[LocalizedTitle(language="de", title="Der Wüstenplanet")],
                credits=[_credit("Timothée Chalamet", RelationRole.ACTOR),
                         _credit("Denis Villeneuve", RelationRole.DIRECTOR)])
    signals = signals_from(work)
    assert signals == Signals(
        title="Dune", aka=["Duna", "Der Wüstenplanet"], artist="Denis Villeneuve", year=2021,
        runtime=9300.0, country="US", language="en", medium=MediaType.MOVIE,
        content_form=work.content_form)
    assert compare_signals(signals, Signals(title="Duna", year=2021, medium=MediaType.MOVIE)) == []


def test_signals_from_reads_back_what_from_signals_stored():
    signals = Signals(title="Imagine", aka=["Imagina"], artist="John Lennon", medium=MediaType.MUSIC,
                      content_genres=["pop"], season=1, episode=2, edition="remaster",
                      source_format="vinyl")
    again = signals_from(Work.from_signals(signals))
    assert again == signals.model_copy(update={"content_form": again.content_form})


def test_match_keys_are_one_for_each_known_title():
    work = Work(title="The Punisher", media_type=MediaType.EPISODIC_SERIES, aka=["Marvel's The Punisher"])
    assert match_keys(work) == {"episodic_series:punisher", "episodic_series:marvel s the punisher"}
    assert match_keys(signals_from(work)) == match_keys(work)


def test_match_keys_of_two_records_of_one_work_share_a_key():
    dune = match_keys(Work(title="Dune", media_type=MediaType.MOVIE, year=1984))
    assert dune & match_keys(Signals(title="Duna", aka=["Dune"], medium=MediaType.MOVIE, year=2021))
    assert not dune & match_keys(Work(title="Arrival", media_type=MediaType.MOVIE))
    assert not dune & match_keys(Work(title="Dune", media_type=MediaType.BOOK))


def test_twenty_titles_on_both_sides_stay_fast():
    # About 1 ms on an idle laptop, and 40 times that with a fuzzy ratio for each
    # pair. The limit leaves room for a loaded or traced CI runner.
    a, b = (Signals(title=f"{name} main title", medium=MediaType.MOVIE,
                    aka=[f"{name} other title {chr(97 + i) * 3} of the film" for i in range(20)])
            for name in ("alpha", "omega"))
    best = float("inf")
    for _ in range(20):
        start = time.perf_counter()
        compare_signals(a, b)
        best = min(best, time.perf_counter() - start)
    assert best < 0.01


# --- the word before a volume or part number -----------------------------------

@pytest.mark.parametrize("a,b", [
    ("Fullmetal Alchemist, Volume 3", "Fullmetal Alchemist, Vol. 3"),
    ("Akira, Vol 3", "Akira, Tome 3"),
    ("Akira #3", "Akira, Band 3"),
    ("Akira v. 3", "Akira nº 3"),
    ("Akira, Volume III", "Akira Vol. 3"),
    ("Dune, Part 2", "Dune, Pt. 2"),
    ("Akira, Volume 6", "Akira, Vol. 06"),
])
def test_one_form_of_the_word_before_a_number(a, b):
    assert _conflicts(a, b, medium=MediaType.BOOK) == []
    assert match_quality(Signals(title=a), Signals(title=b)) == 1.0
    assert _conflicts("Kira", "Other", [a], [b], MediaType.BOOK) == []


@pytest.mark.parametrize("a,b", [
    ("Akira, Part 2", "Akira, Volume 2"),
    ("Akira, Vol. 2", "Akira, Volume 3"),
    ("Akira, Vol. 3", "Monster, Volume 3"),
    ("Husband 3", "Hus, Volume 3"),
    ("Vol. 3", "Tome 3"),
])
def test_other_numbers_words_and_titles_stay_different(a, b):
    assert _conflicts(a, b, medium=MediaType.BOOK) == ["title"]


def _quality(title_a, title_b, aka_a=(), aka_b=()):
    a = Signals(title=title_a, aka=list(aka_a), medium=MediaType.MOVIE)
    b = Signals(title=title_b, aka=list(aka_b), medium=MediaType.MOVIE)
    assert match_quality(a, b) == match_quality(b, a)
    return match_quality(a, b)


@pytest.mark.parametrize("aka_a,aka_b", [
    (["Le Démon du village"], []),
    ([], ["A Rural Demon"]),
])
def test_match_quality_takes_the_best_title(aka_a, aka_b):
    assert _quality("A Rural Demon", "Le Démon du village", aka_a, aka_b) == 1.0


def test_match_quality_keeps_two_numbers_of_one_title_apart():
    assert _quality("Taxi", "Taxi 2", ["The Ride"], ["Taxi", "The Ride"]) == 0.0


@pytest.mark.parametrize("short", ["", "  "])
def test_a_blank_other_title_adds_nothing_to_match_quality(short):
    assert _quality("A Rural Demon", "Der Kobold", [short], [short]) == _quality("A Rural Demon", "Der Kobold")


def test_a_dump_without_other_titles_has_no_aka_key():
    bag = Signals(title="Dune")
    assert "aka" not in bag.model_dump() and "aka" not in bag.model_dump_json()
    assert Signals(title="Dune", aka=["Duna"]).model_dump()["aka"] == ["Duna"]


@pytest.mark.parametrize("a,b", [
    ("E.T.", "ET"), ("S.W.A.T.", "SWAT"), ("AC/DC", "ACDC"), ("9-1-1", "911"), ("X-Men", "Xmen"),
    ("U 2", "U2"), ("Dune: Part One", "Dune"), ("Kill Bill: Volume 1", "Kill Bill"),
])
def test_two_titles_that_agree_as_main_titles_agree_as_other_titles(a, b):
    assert _conflicts(a, b) == []
    assert _conflicts("Pervoe delo", b, [a]) == []
    assert _conflicts(a, "Second Case", [], [b]) == []


@pytest.mark.parametrize("meta", [None, "x", [], {"artist": 5}, {"artist": ["A"]}, {"artist": None}])
def test_signals_from_reads_no_artist_from_other_data(meta):
    work = Work(title="Dune", media_type=MediaType.MOVIE, extra={"signals_meta": meta})
    assert signals_from(work).artist is None


def test_signals_from_reads_the_artist_that_from_signals_stored():
    work = Work(title="Dune", media_type=MediaType.MOVIE, extra={"signals_meta": {"artist": "Jane Doe"}})
    assert signals_from(work).artist == "Jane Doe"
