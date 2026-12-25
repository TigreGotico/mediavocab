"""A join of credits and tracks says what it drops (#118)."""
import logging
import sys

import pytest

from mediavocab import (Appearance, Credit, EntityKind, EntityRef, MediaType, RelationRole, Release, Work)
from mediavocab.text import merge, merge_releases

compare_module = sys.modules["mediavocab.text.compare"]


def credit(name="Jonny Greenwood", role="Voice", note=None, **ids):
    who = EntityRef(name=name, kind=EntityKind.PERSON, external_ids=ids)
    return Credit(entity=who, role=role, relation_role=RelationRole.PERFORMER, note=note)


def song(*credits):
    return Work(title="Song", media_type=MediaType.MUSIC, credits=list(credits))


def track(title, position, disc=1, **kwargs):
    return Appearance(work=Work(title=title, media_type=MediaType.MUSIC), position=position, disc=disc, **kwargs)


def album(*tracks):
    return Work(title="Album", media_type=MediaType.MUSIC, tracklist=list(tracks))


@pytest.fixture
def warnings_of(caplog):
    def run(first, second, join=merge):
        compare_module._log_conflict.cache_clear()
        caplog.clear()
        with caplog.at_level(logging.WARNING, logger="mediavocab.text.compare"):
            joined = join(first, second)
            assert join(joined, second) == joined
        return joined, [r.getMessage() for r in caplog.records if r.name == "mediavocab.text.compare"]
    return run


@pytest.mark.parametrize("first, second, lost", [
    (song(credit(role="Guitar")), song(credit(role="Keyboards")), ["'Keyboards'"]),
    (song(credit(note="Homer")), song(credit(note="Bart")), ["'Bart'"]),
    (song(credit("Prince", imdb="nm1")), song(credit("Cher", imdb="nm1")), ["'Cher'"]),
    (song(credit(role="Guitar", note="Homer")), song(credit(role="Bass", note="Bart")), ["'Bass'", "'Bart'"]),
    (album(track("Interlude", 2)), album(track("Interlude", 4)), ["'Interlude'", "disc 1, position 4"]),
    (album(track("Alpha", 1)), album(track("Alpha (Demo)", 5)), ["'Alpha (Demo)'", "disc 1, position 5"]),
    (album(track("Alpha", 1)), album(track("Alpha (Demo)", 1)), ["'Alpha (Demo)'", "disc 1, position 1"]),
    (album(track("Alpha", 1)), album(track("Alpha", 1, title_override="Alpha, the first")),
     ["'Alpha, the first'"]),
], ids=["role", "note", "name", "role-and-note", "second-slot", "demo", "demo-in-the-slot", "title-override"])
def test_one_warning_names_what_is_dropped(warnings_of, first, second, lost):
    joined, warnings = warnings_of(first, second)
    assert (len(joined.credits), len(joined.tracklist)) == (len(first.credits), len(first.tracklist))
    assert len(warnings) == 1
    assert all(text in warnings[0] for text in lost)


@pytest.mark.parametrize("first, second", [
    (song(credit(role="Guitar", note="Homer")), song(credit(" jonny  greenwood", "GUITAR", " homer "))),
    (song(credit(role="Guitar", note="Homer")), song(credit(role=""))),
    (song(credit("P!nk")), song(credit("Pink"))),
    (song(credit("Beyoncé")), song(credit("Beyonce"))),
    (album(track("Alpha", 1), track("Beta", 2)), album(track("ALPHA ", 1), track("Beta", 2))),
    # Another credit of the first record holds what the matched one lacks.
    (song(credit(note="Homer"), credit(note="Bart")), song(credit(note="Bart"))),
    (album(), album(track("Alpha", 1))),
], ids=["clean-up", "nothing-more", "name-form", "marks", "tracks", "held-by-another", "empty"])
def test_no_warning_when_nothing_is_lost(warnings_of, first, second):
    assert warnings_of(first, second)[1] == []


def test_a_release_says_what_it_drops(warnings_of):
    first, second = (Release(work=album(), contents=[track("Interlude", at)]) for at in (2, 4))
    joined, warnings = warnings_of(first, second, merge_releases)
    assert len(joined.contents) == 1
    assert len(warnings) == 1 and "contents" in warnings[0] and "disc 1, position 4" in warnings[0]
