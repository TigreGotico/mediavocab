"""A join of credits and tracks says what it drops (#118)."""
import logging
import sys
import unicodedata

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


NFD = "Re\u0301alisateur"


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
    (song(credit(role="Guitar")), song(credit(role="Keyboards")),
     ["'Song' and 'Song': credits drops role 'Keyboards' of 'Jonny Greenwood'"]),
    (song(credit(note="Homer")), song(credit(note="Bart")),
     ["'Song' and 'Song': credits drops note 'Bart' of 'Jonny Greenwood'"]),
    (song(credit("Prince", imdb="nm1")), song(credit("Cher", imdb="nm1")),
     ["'Song' and 'Song': credits drops name 'Cher' of 'Prince'"]),
    (song(credit(role="Guitar", note="Homer")), song(credit(role="Bass", note="Bart")),
     ["'Song' and 'Song': credits drops role 'Bass' of 'Jonny Greenwood'",
      "'Song' and 'Song': credits drops note 'Bart' of 'Jonny Greenwood'"]),
    (album(track("Interlude", 2)), album(track("Interlude", 4)),
     ["'Album' and 'Album': tracklist drops 'Interlude' at disc 1, position 4"]),
    (album(track("Alpha", 1)), album(track("Alpha (Demo)", 5)),
     ["'Album' and 'Album': tracklist drops 'Alpha (Demo)' at disc 1, position 5"]),
    (album(track("Alpha", 1)), album(track("Alpha (Demo)", 1)),
     ["'Album' and 'Album': tracklist drops 'Alpha (Demo)' at disc 1, position 1"]),
    (album(track("Alpha", 1)), album(track("Alpha", 1, title_override="Alpha, the first")),
     ["'Album' and 'Album': tracklist drops 'Alpha, the first' at disc 1, position 1"]),
], ids=["role", "note", "name", "role-and-note", "second-slot", "demo", "demo-in-the-slot", "title-override"])
def test_a_single_loss_of_a_kind_is_named(warnings_of, first, second, lost):
    joined, warnings = warnings_of(first, second)
    assert (len(joined.credits), len(joined.tracklist)) == (len(first.credits), len(first.tracklist))
    assert warnings == [f"merge: {text}: kept the first" for text in lost]


def test_many_slots_are_one_line_with_the_count(warnings_of):
    titles = [f"Track {chr(97 + i % 26) * (i // 26 + 1)}" for i in range(1000)]
    first, second = (album(*(track(t, i + 1, disc) for i, t in enumerate(titles))) for disc in (1, 2))
    joined, warnings = warnings_of(first, second)
    assert len(joined.tracklist) == 1000
    assert warnings == ["merge: 'Album' and 'Album': tracklist drops 1000 slots: 'Track a' at disc 2, position 1; "
                        "'Track b' at disc 2, position 2; 'Track c' at disc 2, position 3: kept the first"]


def test_many_role_texts_and_titles_are_one_line_each(warnings_of):
    names = ["Ann", "Bea", "Cyd", "Dee"]
    _, warnings = warnings_of(song(*(credit(n, "Lead") for n in names)), song(*(credit(n, "Choir") for n in names)))
    assert warnings == ["merge: 'Song' and 'Song': credits drops 4 role texts: role 'Choir' of 'Ann'; "
                        "role 'Choir' of 'Bea'; role 'Choir' of 'Cyd': kept the first"]
    first, second = (album(*(track(f"{n}{tail}", i + 1) for i, n in enumerate(names))) for tail in ("", " (Demo)"))
    _, warnings = warnings_of(first, second)
    assert warnings == ["merge: 'Album' and 'Album': tracklist drops 4 titles: 'Ann (Demo)' at disc 1, position 1; "
                        "'Bea (Demo)' at disc 1, position 2; 'Cyd (Demo)' at disc 1, position 3: kept the first"]


@pytest.mark.parametrize("first, second", [
    (song(credit(role="Guitar", note="Homer")), song(credit(" jonny  greenwood", "GUITAR", " homer "))),
    (song(credit(role="Guitar", note="Homer")), song(credit(role=""))),
    (song(credit("P!nk")), song(credit("Pink"))),
    (song(credit("Beyoncé")), song(credit("Beyonce"))),
    (album(track("Alpha", 1), track("Beta", 2)), album(track("ALPHA ", 1), track("Beta", 2))),
    # Another credit of the first record holds what the matched one lacks.
    (song(credit(note="Homer"), credit(note="Bart")), song(credit(note="Bart"))),
    (album(), album(track("Alpha", 1))),
    # A track holds its override, the title of its work and each other title of the work.
    (album(track("Alpha", 1, title_override="Alpha, the first")), album(track("Alpha", 1))),
    (album(Appearance(work=Work(title="Alpha", media_type=MediaType.MUSIC, aka=["Alpha (Demo)"]), position=1)),
     album(track("Alpha (Demo)", 1))),
    (song(credit(role="Réalisateur", note="Café")),
     song(credit(role=NFD, note=unicodedata.normalize("NFD", "Café")))),
    # A credit that the join adds holds it.
    (song(credit(role="Bass")), song(credit(role="Réalisateur"), credit(role=NFD).model_copy(
        update={"relation_role": None}))),
    # A name is one of the person, whatever the role of the credit that holds it.
    (song(credit("Cher", "Voice", imdb="nm1"),
          credit("Prince", "Bass").model_copy(update={"relation_role": RelationRole.COMPOSER})),
     song(credit("Prince", "Voice", imdb="nm1"))),
    (song(credit("Cher", "Voice", imdb="nm1"), credit(unicodedata.normalize("NFD", "Beyoncé"), "Bass")),
     song(credit("Beyoncé", "Voice", imdb="nm1"))),
], ids=["clean-up", "nothing-more", "name-form", "marks", "tracks", "held-by-another", "empty", "title-of-the-work",
        "aka", "composed-form", "held-by-an-added-one", "name-of-another-role",
        "name-in-composed-form"])
def test_no_warning_when_nothing_is_lost(warnings_of, first, second):
    assert warnings_of(first, second)[1] == []


def test_two_persons_of_one_name_are_two_losses(warnings_of):
    first, second = (song(*(credit("John Smith", role, imdb=i) for i in ("nm1", "nm2"))) for role in ("Lead", "Choir"))
    _, warnings = warnings_of(first, second)
    assert warnings == ["merge: 'Song' and 'Song': credits drops 2 role texts: role 'Choir' of 'John Smith'; "
                        "role 'Choir' of 'John Smith': kept the first"]


def test_two_long_texts_that_differ_at_the_end_are_two_losses(warnings_of):
    notes = ["x" * 90 + tail for tail in ("a", "b")]
    first = song(credit(note="Homer"))
    second = song(*(credit(note=n) for n in notes))
    _, warnings = warnings_of(first, second)
    assert warnings[0].startswith("merge: 'Song' and 'Song': credits drops 2 notes: ")


def test_a_credit_of_another_relation_role_holds_no_role_text(warnings_of):
    composer = credit(role="Guitar").model_copy(update={"relation_role": RelationRole.COMPOSER})
    _, warnings = warnings_of(song(credit(role="Bass"), composer), song(credit(role="Guitar")))
    assert warnings == ["merge: 'Song' and 'Song': credits drops role 'Guitar' of 'Jonny Greenwood': kept the first"]


@pytest.mark.parametrize("first, second, lost", [
    (song(credit(note="Bart")), song(credit(note="Homer"), credit(note="homer ")),
     "'Song' and 'Song': credits drops note 'Homer' of 'Jonny Greenwood'"),
    (album(track("Alpha", 1)), album(track("Alpha (Demo)", 1), track("alpha (demo)", 1)),
     "'Album' and 'Album': tracklist drops 'Alpha (Demo)' at disc 1, position 1"),
], ids=["note", "title"])
def test_one_text_in_two_forms_is_one_loss(warnings_of, first, second, lost):
    assert warnings_of(first, second)[1] == [f"merge: {lost}: kept the first"]


def test_a_release_says_what_it_drops(warnings_of):
    first, second = (Release(work=album(), contents=[track("Interlude", at)]) for at in (2, 4))
    joined, warnings = warnings_of(first, second, merge_releases)
    assert len(joined.contents) == 1
    assert warnings == ["merge: 'Album' and 'Album': contents drops 'Interlude' at disc 1, position 4: kept the first"]
