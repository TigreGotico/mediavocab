"""The query helpers, the provider gate and merge_all give the values that their docs promise."""
import pytest

from mediavocab import (AvailabilityWindow, Credit, EntityKind, EntityRef, MediaType, MetadataProvider, RelationRole, Release, Signals, Work)
from mediavocab.helpers import episodes_of, filmography_of, is_available, release_requires_attribution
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
    ({"imdb": "nm1"}, {"imdb": "  "}, 1),
    ({"imdb": " "}, {"imdb": "nm2"}, 1),
    ({"imdb": "nm1", "tmdb": "578"}, {"imdb": "nm1", "tmdb": "1"}, 1),
], ids=["same-id", "another-id", "no-id", "another-kind-of-id", "empty-id", "blank-id",
        "blank-id-asked", "one-id-agrees"])
def test_a_person_is_found_by_id_and_without_a_shared_kind_by_name(asked, credited, found):
    who = EntityRef(name="Ridley Scott", kind=EntityKind.PERSON, external_ids=asked)
    assert len(filmography_of(who, [film(**credited)])) == found


@pytest.mark.parametrize("licence, asks", [("CC-BY-4.0", True), ("CC0-1.0", False), ("", True)])
def test_a_release_asks_for_attribution(licence, asks):
    assert release_requires_attribution(Release(work=film(), license=licence)) is asks


@pytest.mark.parametrize("wanted, genres, admitted", [
    ({"anime"}, ["anime"], True),
    ({"anime"}, ["Anime "], True),
    ({"Anime"}, ["Anime"], True),
    ({"Anime"}, ["anime"], True),
    ({"Sci-Fi"}, ["Sci-Fi"], True),
    ({"anime"}, ["noir"], False),
    ({"anime"}, [], False),
])
def test_the_gate_reads_a_genre_as_a_work_does(wanted, genres, admitted):
    class Provider:
        genre_filter = wanted

    assert provider_matches(Provider(), Signals(content_genres=genres)) is admitted


@pytest.mark.parametrize("at", ["", None])
def test_an_empty_time_is_not_checked(at):
    ended = Release(work=film(), availability_windows=[AvailabilityWindow(end="2000")])
    assert is_available(ended, at=at) is True
    assert is_available(ended, at="2001") is False


def episode(series_title, number):
    return Work(title=f"Part {number}", media_type=MediaType.EPISODIC_SERIES, series_title=series_title,
                episode=number)


def test_a_series_without_a_title_has_no_episode():
    episodes = [episode(None, 1), episode("", 2), episode("Lost", 3)]
    nameless = Work(title="", media_type=MediaType.EPISODIC_SERIES, external_ids={"tvdb": "73739"})
    assert episodes_of(nameless, episodes) == []


def test_merge_all_of_one_work_gives_a_copy():
    one = film()
    joined = merge_all([one])
    assert joined == one and joined is not one
