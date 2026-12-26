"""The query helpers, the provider gate and merge_all give the values that their docs promise."""
import pytest

from mediavocab import (Credit, EntityKind, EntityRef, MediaType, MetadataProvider, RelationRole, Release, Signals, Work)
from mediavocab.helpers import filmography_of, release_requires_attribution
from mediavocab.models.protocols import provider_matches
from mediavocab.text import merge_all


def film(**ids):
    who = EntityRef(name="Ridley Scott", kind=EntityKind.PERSON, external_ids=ids)
    return Work(title="Alien", media_type=MediaType.MOVIE,
                credits=[Credit(entity=who, relation_role=RelationRole.DIRECTOR)])


@pytest.mark.parametrize("asked, credited, found", [
    ({"imdb": "nm1"}, {"imdb": "nm1"}, 1),
    ({"imdb": "nm1"}, {"imdb": "nm2"}, 0),
    ({"imdb": "nm1"}, {}, 1),
    ({"imdb": "nm1"}, {"tmdb": "578"}, 1),
    ({"imdb": "nm1"}, {"imdb": ""}, 1),
    ({"imdb": "nm1", "tmdb": "578"}, {"imdb": "nm1", "tmdb": "1"}, 1),
], ids=["same-id", "another-id", "no-id", "another-kind-of-id", "empty-id", "one-id-agrees"])
def test_a_person_is_found_by_id_and_without_a_shared_kind_by_name(asked, credited, found):
    who = EntityRef(name="Ridley Scott", kind=EntityKind.PERSON, external_ids=asked)
    assert len(filmography_of(who, [film(**credited)])) == found


@pytest.mark.parametrize("licence, asks", [("CC-BY-4.0", True), ("CC0-1.0", False), ("", True)])
def test_a_release_asks_for_attribution(licence, asks):
    assert release_requires_attribution(Release(work=film(), license=licence)) is asks


class Anime:
    genre_filter = {"anime"}


@pytest.mark.parametrize("genres, admitted", [(["anime"], True), (["Anime "], True), (["noir"], False), ([], False)])
def test_the_gate_reads_a_genre_as_a_work_does(genres, admitted):
    assert provider_matches(Anime(), Signals(content_genres=genres)) is admitted


def test_merge_all_of_one_work_gives_a_copy():
    one = film()
    joined = merge_all([one])
    assert joined == one and joined is not one
