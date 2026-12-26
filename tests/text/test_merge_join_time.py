"""A join of two long lists compares only the works that can be one (#118)."""
import itertools
import random
import sys

import pytest

from mediavocab import (Appearance, MediaType, Release, ReleaseRelation, ReleaseRelationKind, Work, WorkRelation,
                        WorkRelationKind)
from mediavocab.text import merge, merge_releases
from mediavocab.text.identity import may_be_one_work, outline

compare_module = sys.modules["mediavocab.text.compare"]


def music(title, **kwargs):
    return Work(title=title, media_type=MediaType.MUSIC, **kwargs)


def album(titles, disc=1):
    return music("Album", tracklist=[Appearance(work=music(t), disc=disc, position=i + 1)
                                     for i, t in enumerate(titles)])


def related(titles):
    return music("Album", relations=[WorkRelation(kind=WorkRelationKind.COVERS, target=music(t)) for t in titles])


def names(prefix, form="{} {}"):
    return [form.format(prefix, chr(97 + i % 26) * (i // 26 + 3)) for i in range(40)]


def comparisons(monkeypatch, first, second):
    calls = []
    real = compare_module._work_conflicts
    monkeypatch.setattr(compare_module, "_work_conflicts", lambda *a: calls.append(1) or real(*a))
    merge(first, second)
    return len(calls)


@pytest.mark.parametrize("first, second", [
    (album(names("North")), album(names("Quiet"), disc=2)),
    (album(names("North")), album(names("North")[::-1], disc=2)),
    (related(names("North")), related(names("Quiet"))),
    (album([f"Song {i}" for i in range(1, 41)]), album([f"Song {i}" for i in range(41, 81)], disc=2)),
    (album([f"Suite (Part {i})" for i in range(1, 41)]), album([f"Suite (Part {i})" for i in range(41, 81)], disc=2)),
], ids=["other-works", "same-works", "relations", "numbered", "bracketed-part"])
def test_the_comparisons_grow_with_the_length(monkeypatch, first, second):
    # One comparison of the two records, then at most two for each track.
    assert comparisons(monkeypatch, first, second) <= 1 + 2 * 40


STEMS = ["Harbour Lights", "Harbor Lights", "Song", "Area 51", "Area51", "Rocky", "Three Kings", "3 Kings",
         "Rock & Roll", "Rock and Roll", "Plan", "Song feat. X", "Song ft. Beyoncé,", "Boss Chapter/", "Bos: Chapter"]
TAILS = ["", " 1", " 2", " II", " two", " 01", " Part 1", " Part 2", " Part II", " Segunda Parte", " Vol 2", " Vol. III",
         " (Vol 2)", " (Vol 3)", " (Part Two)", " Vol 3 III", " (Live)", " (Demo)", " HD", ": Part One", " 2001", " C",
         " Pt. 1", " (Part 1)", " - Part I", " One", " Two", " 1 Part 2"]


def test_a_rejected_pair_has_a_conflict():
    works = [music(stem + tail) for stem, tail in itertools.product(STEMS, TAILS)]
    # Neither title as written may hold a number; the normalized ones do.
    works += [music("The Harbour Lights of Boston Chapter/One"), music("The Harbor Lights of Boston Chapter/Two")]
    places: dict = {}
    facts = [outline(work, places) for work in works]
    wrong = [(a.title, b.title) for (a, x), (b, y) in itertools.combinations(zip(works, facts), 2)
             if not may_be_one_work(x, y) and not compare_module._work_conflicts(a, b)]
    assert wrong == []


def random_record(rng):
    def work():
        kind = rng.choice([MediaType.MUSIC] * 7 + [MediaType.MOVIE, MediaType.BOOK, MediaType.EPISODIC_SERIES])
        extra = {"episode": rng.randint(1, 2)} if rng.random() < .1 else {}
        return Work(title=rng.choice(STEMS) + rng.choice(TAILS[:8]), media_type=kind, **extra)

    def tracks():
        return [Appearance(work=work(), disc=rng.choice([1, 2, 3]), position=rng.randrange(6))
                for _ in range(rng.randrange(7))]

    return (music("Album", tracklist=tracks(), relations=[
                WorkRelation(kind=WorkRelationKind.COVERS, target=work()) for _ in range(rng.randrange(7))]),
            Release(work=music("Album"), contents=tracks(), relations=[
                ReleaseRelation(kind=list(ReleaseRelationKind)[0], target=Release(work=work()))
                for _ in range(rng.randrange(5))]))


def test_the_result_is_that_of_every_comparison(monkeypatch):
    rng = random.Random(118)
    records = [(random_record(rng), random_record(rng)) for _ in range(150)]

    def joined():
        return [(merge(a, b, strict=False), merge_releases(x, y, strict=False)) for (a, x), (b, y) in records]

    filtered = joined()
    monkeypatch.setattr(compare_module, "may_be_one_work", lambda a, b: True)
    assert filtered == joined()


@pytest.mark.parametrize("title", ["Live Vol.\u2461", "Suite Part \u00b2", "Suite (Part \u00b2)"])
def test_a_digit_that_is_not_decimal_is_no_number(title):
    record = music("Album", tracklist=[Appearance(work=music(title), position=1)])
    assert compare_module.compare(music(title), music("Other")) != []
    assert merge(record, record) == record
    assert len(merge(record, album([title], disc=2)).tracklist) == 1


def outlines(monkeypatch, first, second):
    made = []
    real = compare_module.outline
    monkeypatch.setattr(compare_module, "outline", lambda *a: made.append(1) or real(*a))
    merge(first, second)
    return len(made)


@pytest.mark.parametrize("build", [album, related], ids=["tracks", "relations"])
@pytest.mark.parametrize("count", [1, 12, 40])
def test_two_equal_lists_need_no_outline(monkeypatch, build, count):
    assert outlines(monkeypatch, build(names("North")[:count]), build(names("North")[:count])) == 0


@pytest.mark.parametrize("build", [album, related], ids=["tracks", "relations"])
def test_a_list_of_one_needs_no_outline(monkeypatch, build):
    assert outlines(monkeypatch, build(names("North")[:1]), build(names("Quiet"))) == 0


def test_two_works_against_many_are_outlined(monkeypatch):
    assert outlines(monkeypatch, related(names("North")), related(names("Quiet")[:2])) == 42


@pytest.mark.parametrize("disc", [1, 2], ids=["same-slot", "other-disc"])
def test_one_work_of_another_title_is_found_without_an_outline(caplog, disc):
    compare_module._log_conflict.cache_clear()
    joined = merge(album(["Rocky II"]), album(["Rocky 2"], disc=disc))
    assert [a.work.title for a in joined.tracklist] == ["Rocky II"]
    assert "differs" not in caplog.text


@pytest.mark.parametrize("first, second", [
    (album(names("North")), album(names("Quiet"), disc=2)),
    (related(names("North")), related(names("Quiet"))),
], ids=["tracks", "relations"])
def test_each_work_is_outlined_once(monkeypatch, first, second):
    assert outlines(monkeypatch, first, second) == 2 * 40
