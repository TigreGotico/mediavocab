"""The artist is part of the fingerprint of a music Work (spec: §6.3)."""
import pytest

from mediavocab import Appearance, Credit, EntityKind, EntityRef, MediaType, RelationRole, Signals, Work
from mediavocab.models.signals import signals_from
from mediavocab.text import IdentityConflict, merge, work_hash


def song(*artists, media_type=MediaType.MUSIC):
    return Work(title="Intro", media_type=media_type, credits=[
        Credit(entity=EntityRef(name=name, kind=EntityKind.PERSON), relation_role=RelationRole.PERFORMER) for name in artists])


def test_two_artists_give_two_hashes():
    assert work_hash(song("The xx")) != work_hash(song("M83"))


def test_case_and_order_of_the_names_have_no_effect():
    assert work_hash(song("Simon", "Garfunkel")) == work_hash(song("GARFUNKEL", "simon"))


def test_the_artist_of_from_signals_counts():
    a = Work.from_signals(Signals(title="Intro", medium=MediaType.MUSIC, artist="M83"))
    assert work_hash(a) == work_hash(song("M83"))


def test_other_media_keep_the_hash_without_credits():
    assert work_hash(song("A", media_type=MediaType.MOVIE)) == work_hash(song(media_type=MediaType.MOVIE))


def test_a_strict_merge_names_two_artists():
    with pytest.raises(IdentityConflict) as error:
        merge(song("The xx"), song("M83"), strict=True)
    assert (error.value.field, error.value.values) == ("artist", ["The xx", "M83"])


@pytest.mark.parametrize("other", [song(), song("THE XX"), song("The xx", "Sampha")],
                         ids=["no artist", "another case", "one name shared"])
def test_a_strict_merge_takes_an_artist_that_does_not_differ(other):
    merge(song("The xx"), other, strict=True)


def test_a_track_by_another_artist_is_not_the_same_track():
    def album(*artists):
        return Work(title="Mix", media_type=MediaType.MUSIC, tracklist=[
            Appearance(work=song(name), position=1) for name in artists])

    assert len(merge(album("The xx"), album("The xx")).tracklist) == 1
    assert [a.work._artist_names() for a in merge(album("The xx"), album("M83")).tracklist] == [["The xx"]]


def _by(name, **ids):
    performer = EntityRef(name=name, kind=EntityKind.PERSON, external_ids=ids)
    return Work(title="Intro", media_type=MediaType.MUSIC,
                credits=[Credit(entity=performer, relation_role=RelationRole.PERFORMER)])


@pytest.mark.parametrize("first, second", [
    ("Prince", "The Artist Formerly Known as Prince"), ("Ye", "Kanye West"), ("AC/DC", "ACDC"),
])
def test_two_names_with_one_external_id_are_one_artist(first, second):
    merged = merge(_by(first, musicbrainz="x"), _by(second, musicbrainz="x"), strict=True)
    assert [c.entity.name for c in merged.credits] == [first]


def test_two_names_with_two_external_ids_stay_two_artists():
    with pytest.raises(IdentityConflict):
        merge(_by("Ye", musicbrainz="x"), _by("Kanye West", musicbrainz="y"), strict=True)


def test_an_empty_external_id_does_not_count():
    with pytest.raises(IdentityConflict):
        merge(_by("Prince", musicbrainz=""), _by("Queen", musicbrainz=""), strict=True)


def test_an_external_id_of_only_spaces_does_not_count():
    with pytest.raises(IdentityConflict):
        merge(_by("Prince", musicbrainz=" "), _by("Queen", musicbrainz=" "), strict=True)
