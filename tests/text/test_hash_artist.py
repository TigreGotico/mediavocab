"""The artist is part of the fingerprint of a music Work (spec: §6.3)."""
import pytest

from mediavocab import Credit, EntityKind, EntityRef, MediaType, RelationRole, Signals, Work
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


@pytest.mark.parametrize("other", [song("M83"), song()], ids=["another artist", "no artist"])
def test_a_strict_merge_names_the_artist(other):
    with pytest.raises(IdentityConflict) as error:
        merge(song("The xx"), other, strict=True)
    assert error.value.field == "artist"
    assert error.value.values == [["The xx"], other._artist_names()]
