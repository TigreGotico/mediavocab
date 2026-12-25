"""merge() and merge_releases(): conflicts, stated values and joined lists."""
import logging
from importlib import import_module

import pytest

from mediavocab import (
    Appearance, Credit, EntityKind, EntityRef, IdentityConflict, MediaType,
    RelationRole, Release, ReleaseRelation, ReleaseRelationKind, ReleaseStatus,
    StreamMode, Work, WorkRelation, WorkRelationKind,
)
from mediavocab.models.work import AvailabilityWindow, Chapter
from mediavocab.text import merge, merge_releases


@pytest.fixture(autouse=True)
def every_warning_again():
    import_module("mediavocab.text.compare")._log_conflict.cache_clear()


def movie(**kw):
    return Work(title="Dune", media_type=MediaType.MOVIE, **kw)


def release(**kw):
    return Release(work=kw.pop("work", movie()), **kw)


def director(name):
    return Credit(entity=EntityRef(name=name, kind=EntityKind.PERSON), role="Director")


def track(title, position):
    return Appearance(work=Work(title=title, media_type=MediaType.MUSIC), position=position)


def test_strict_takes_a_value_that_only_one_record_has():
    assert merge(movie(), movie(year=1984), strict=True).year == 1984
    assert merge(movie(year=1984), movie(), strict=True).year == 1984


def test_strict_compares_with_the_result_so_far():
    with pytest.raises(IdentityConflict) as error:
        merge(movie(), movie(year=1984), movie(year=2021), strict=True)
    assert (error.value.field, error.value.values) == ("year", [1984, 2021])


@pytest.mark.parametrize("first, second, field", [
    (release(codec="h264"), release(codec="hevc"), "codec"),
    (release(region="US"), release(region="PT"), "region"),
    (release(work=movie(year=1984)), release(work=movie(year=2021)), "year"),
])
def test_strict_releases_raise_on_a_conflict(first, second, field):
    with pytest.raises(IdentityConflict) as error:
        merge_releases(first, second, strict=True)
    assert error.value.field == field


def test_strict_releases_read_a_field_as_release_hash_does():
    merged = merge_releases(release(codec="H.264"), release(codec="h264", region="US"),
                            strict=True)
    assert (merged.codec, merged.region) == ("H.264", "US")


def test_loose_keeps_the_first_value_and_warns_one_time(caplog):
    with caplog.at_level(logging.WARNING, logger="mediavocab.text.compare"):
        for _ in range(50):
            assert merge(movie(year=1901), movie(year=1999)).year == 1901
    assert [r.getMessage() for r in caplog.records] == [
        "merge: 'Dune' and 'Dune': year differs, 1901 and 1999: kept the first"]


def test_lists_are_joined_first_record_first_and_do_not_grow_twice():
    first = movie(credits=[director("David Lynch")], tracklist=[track("Intro", 1)])
    second = movie(credits=[director("david  lynch"), director("Denis Villeneuve")],
                   tracklist=[track("Intro", 1), track("Outro", 2)])
    merged = merge(first, second)
    assert [c.entity.name for c in merged.credits] == ["David Lynch", "Denis Villeneuve"]
    assert [a.work.title for a in merged.tracklist] == ["Intro", "Outro"]
    again = merge(merged, second)
    assert (again.credits, again.tracklist) == (merged.credits, merged.tracklist)


def test_the_same_name_in_two_roles_is_two_credits():
    writer = Credit(entity=director("David Lynch").entity, role="Writer")
    merged = merge(movie(credits=[director("David Lynch")]), movie(credits=[writer]))
    assert [c.role for c in merged.credits] == ["Director", "Writer"]


def test_relations_to_two_works_are_both_kept():
    def adapted(title):
        return WorkRelation(kind=WorkRelationKind.ADAPTED_FROM,
                            target=Work(title=title, media_type=MediaType.BOOK))

    second = movie(relations=[adapted("Dune"), adapted("Emma")])
    merged = merge(movie(relations=[adapted("Dune")]), second)
    assert [r.target.title for r in merged.relations] == ["Dune", "Emma"]
    assert merge(merged, second).relations == merged.relations


def test_release_lists_are_joined():
    first = release(chapters=[Chapter(offset=0, title="A")],
                    availability_windows=[AvailabilityWindow(start="2020", end="2022")])
    second = release(chapters=[Chapter(offset=0, title="B"), Chapter(offset=60, title="C")],
                     availability_windows=[AvailabilityWindow(start="2020", end="2022"),
                                           AvailabilityWindow(start="2024")])
    merged = merge_releases(first, second)
    assert [c.title for c in merged.chapters] == ["A", "C"]
    assert [a.start for a in merged.availability_windows] == ["2020", "2024"]
    assert merge_releases(merged, second) == merged


@pytest.mark.parametrize("merge_two, make", [(merge, movie), (merge_releases, release)])
def test_a_status_that_a_record_does_not_state_does_not_win(merge_two, make):
    announced = make(release_status=ReleaseStatus.ANNOUNCED)
    released = make(release_status=ReleaseStatus.RELEASED)
    assert merge_two(make(), announced).release_status == ReleaseStatus.ANNOUNCED
    assert merge_two(announced, make()).release_status == ReleaseStatus.ANNOUNCED
    assert merge_two(released, announced).release_status == ReleaseStatus.RELEASED


def test_a_stated_value_keeps_its_place_against_a_default():
    merged = merge_releases(release(stream_mode=StreamMode.ON_DEMAND, match_confidence=0.0),
                            release(stream_mode=StreamMode.CONTINUOUS, match_confidence=0.9))
    assert (merged.stream_mode, merged.match_confidence) == (StreamMode.ON_DEMAND, 0.0)


def test_a_window_that_overlaps_is_left_out():
    first = release(availability_windows=[AvailabilityWindow(start="2020")])
    second = release(availability_windows=[AvailabilityWindow(start="2024")])
    assert merge_releases(first, second).availability_windows == first.availability_windows


def test_a_merge_marks_no_empty_list_as_set():
    assert "credits" not in merge(movie(), movie()).model_dump(exclude_unset=True)


def credit(name, role="", relation_role=None, **ids):
    entity = EntityRef(name=name, kind=EntityKind.PERSON, external_ids=ids)
    return Credit(entity=entity, role=role, relation_role=relation_role)


def titles(appearances):
    return [a.work.title for a in appearances]


@pytest.mark.parametrize("positions", [(0, 0, 0), (1, 1, 3, 1)])
def test_tracks_of_one_record_are_not_deduplicated_against_each_other(positions):
    tracks = [track(name, at) for name, at in zip(["Alpha", "Bravo", "Charlie", "Delta"], positions)]
    merged = merge(movie(), movie(tracklist=tracks))
    assert merged.tracklist == tracks
    assert merge(merged, movie(tracklist=tracks)).tracklist == tracks
    contents = merge_releases(release(), release(contents=tracks)).contents
    assert contents == tracks


@pytest.mark.parametrize("merge_two, make, field, item", [
    (merge, movie, "credits", director("David Lynch")),
    (merge, movie, "aka", "Arrakis"),
    (merge_releases, release, "subtitle_languages", "pt"),
])
def test_two_different_works_keep_the_lists_of_the_first(merge_two, make, field, item, caplog):
    def of(year, **kw):
        if merge_two is merge:
            return movie(year=year, **kw)
        return release(work=movie(year=year), **kw)

    with caplog.at_level(logging.WARNING, logger="mediavocab.text.compare"):
        merged = merge_two(of(1984), of(2021, **{field: [item]}))
    assert getattr(merged, field) == []
    assert "'Dune' and 'Dune'" in caplog.text


def test_one_role_of_one_person_is_one_credit():
    first = movie(credits=[credit("Moby", "Creator", RelationRole.CREATOR)])
    second = movie(credits=[credit("moby", "artist", RelationRole.CREATOR),
                            credit("Moby", "performer", RelationRole.PERFORMER),
                            credit("Moby", "Creator")])
    assert [c.role for c in merge(first, second).credits] == ["Creator", "performer"]


def test_external_ids_tell_persons_apart():
    first = movie(credits=[credit("Prince", "x", wikidata="Q1"), credit("Cher", "x")])
    second = movie(credits=[credit("The Artist", "x", wikidata="Q1"), credit("Prince", "x", wikidata="Q2"),
                            credit("Cher", "x", imdb="nm1")])
    merged = merge(first, second)
    assert [(c.entity.name, c.entity.external_ids) for c in merged.credits] == [
        ("Prince", {"wikidata": "Q1"}), ("Cher", {"imdb": "nm1"}), ("Prince", {"wikidata": "Q2"})]
    assert first.credits[1].entity.external_ids == {}


@pytest.mark.parametrize("kind", ["work", "release"])
def test_relations_to_one_work_are_one(kind):
    bare, dated = Work(title="Dune", media_type=MediaType.BOOK), Work(title="Dune", media_type=MediaType.BOOK, year=1965)
    if kind == "work":
        make = [WorkRelation(kind=WorkRelationKind.ADAPTED_FROM, target=w) for w in (bare, dated)]
        merged = merge(movie(relations=make[:1]), movie(relations=make[1:]))
    else:
        make = [ReleaseRelation(kind=ReleaseRelationKind.REMASTER_OF, target=Release(work=w)) for w in (bare, dated)]
        merged = merge_releases(release(relations=make[:1]), release(relations=make[1:]))
    assert merged.relations == make[:1]


@pytest.mark.parametrize("field, merge_two, make", [("tracklist", merge, movie), ("contents", merge_releases, release)])
def test_track_lists_that_disagree_in_a_slot_are_not_joined(field, merge_two, make, caplog):
    first = make(**{field: [track("Alpha", 1)]})
    with caplog.at_level(logging.WARNING, logger="mediavocab.text.compare"):
        merged = merge_two(first, make(**{field: [track("Bravo", 1), track("Charlie", 2)]}))
    assert titles(getattr(merged, field)) == ["Alpha"]
    assert field in caplog.text


def test_a_join_sorts_and_adds_each_work_one_time():
    first = movie(tracklist=[track("Charlie", 3), track("Alpha", 1)])
    assert titles(merge(first, movie()).tracklist) == ["Charlie", "Alpha"]
    second = movie(tracklist=[track("Bravo", 2), track("Alpha", 7)])
    assert titles(merge(first, second).tracklist) == ["Alpha", "Bravo", "Charlie"]


def test_joined_chapters_are_in_time_order():
    merged = merge_releases(release(chapters=[Chapter(offset=60, title="B")]),
                            release(chapters=[Chapter(offset=0, title="A")]))
    assert [c.title for c in merged.chapters] == ["A", "B"]


def test_releases_rank_two_stated_statuses():
    merged = merge_releases(release(release_status=ReleaseStatus.ANNOUNCED),
                            release(release_status=ReleaseStatus.RELEASED))
    assert merged.release_status == ReleaseStatus.RELEASED


@pytest.mark.parametrize("first, second", [
    (release(region_locked=False), release(regions_available=["PT"])),
    (release(regions_available=["PT"]), release(region_locked=False)),
])
def test_a_merged_release_loads_again(first, second):
    merged = merge_releases(first, second)
    assert Release.model_validate(merged.model_dump()) == merged
