"""merge() and merge_releases(): conflicts, stated values and joined lists."""
import logging
from importlib import import_module

import pytest

from mediavocab import (
    AccessibilityKind, Appearance, ContentForm, Credit, EntityKind, EntityRef, IdentityConflict,
    MediaType, PictureFormat, PlaybackType, ProgrammeFormat, RelationRole, Release, ReleasePackaging,
    ReleaseRelation, ReleaseRelationKind, ReleaseStatus, Signals, SignalsRole, StreamMode,
    VariantKind, Work, WorkRelation, WorkRelationKind,
)
from mediavocab.models.signals import merge_signals
from mediavocab.models.work import AccessibilityTrack, AvailabilityWindow, Chapter, LocalizedTitle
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


DUNE = EntityRef(name="Frank Herbert", kind=EntityKind.PERSON)

# One value for each field of a model, so that a field that a merge drops, or
# a new field with no entry here, fails.
SIGNALS = {
    "title": "Dune", "aka": ["Arrakis"], "artist": "Frank Herbert", "year": 1984, "country": "US",
    "runtime": 8220.0, "medium": MediaType.MOVIE, "language": "en", "season": 1, "episode": 2,
    "content_genres": ["science fiction"], "variant_kind": list(VariantKind)[0], "edition": "Extended",
    "region": "PT", "source_format": "BluRay", "fanedit_subtype": "FanFix", "include_variants": True,
    "content_form": ContentForm.TRAILER, "playback_type": PlaybackType.VIDEO,
    "picture_format": list(PictureFormat)[0], "programme_format": list(ProgrammeFormat)[0],
    "accessibility": [list(AccessibilityKind)[0]], "role": SignalsRole.RESULT,
}

WORK = {
    "title": "Dune", "media_type": MediaType.MOVIE, "content_form": ContentForm.PRIMARY, "year": 1984,
    "runtime": 8220.0, "language": "en", "original_languages": ["en"], "production_country": "US",
    "publication_country": "US", "broadcaster_country": "US", "season": 1, "episode": 2,
    "series_title": "Dune", "episode_orderings": {"dvd": 3}, "variant_kind": list(VariantKind)[0],
    "edition": "Extended", "source_format": "BluRay", "content_genres": ["science fiction"],
    "programme_format": list(ProgrammeFormat)[0], "picture_format": list(PictureFormat)[0],
    "release_status": ReleaseStatus.ANNOUNCED, "aka": ["Arrakis"],
    "localized_titles": [LocalizedTitle(title="Duna", language="pt")],
    "credits": [director("David Lynch")], "tracklist": [track("Intro", 1)],
    "relations": [WorkRelation(kind=WorkRelationKind.ADAPTED_FROM,
                               target=Work(title="Dune", media_type=MediaType.BOOK))],
    "external_ids": {"imdb": "tt0087182"}, "extra": {"note": "x"},
}

RELEASE = {
    "work": movie(), "packaging": list(ReleasePackaging)[0], "edition": "Extended", "region": "PT",
    "container": "mkv", "codec": "hevc", "bitrate": "8000k", "platform": "web", "resolution": "1080p",
    "hdr": "HDR10", "audio_channels": "5.1", "sample_rate": 48000, "frame_rate": 24.0,
    "aspect_ratio": "2.39:1", "color": False, "audio_present": False,
    "picture_format": list(PictureFormat)[0], "stream_mode": StreamMode.CONTINUOUS,
    "audio_language": "en", "subtitle_languages": ["pt"], "release_status": ReleaseStatus.ANNOUNCED,
    "release_date": "1984-12-14", "license": "CC0-1.0", "region_locked": True,
    "regions_available": ["PT"], "availability_windows": [AvailabilityWindow(start="2020")],
    "uri": "https://example.com/dune.mkv", "image": "https://example.com/dune.jpg",
    "chapters": [Chapter(offset=0, title="A")],
    "accessibility": [AccessibilityTrack(kind=list(AccessibilityKind)[0])],
    "contents": [track("Intro", 1)], "label": DUNE, "distributor": DUNE,
    "relations": [ReleaseRelation(kind=ReleaseRelationKind.REMASTER_OF, target=Release(work=movie()))],
    "match_confidence": 0.5, "external_ids": {"imdb": "tt0087182"}, "extra": {"note": "x"},
}


@pytest.mark.parametrize("model, values", [(Signals, SIGNALS), (Work, WORK), (Release, RELEASE)])
def test_each_field_of_a_model_has_a_value_here(model, values):
    assert values.keys() == model.model_fields.keys()


@pytest.mark.parametrize("field", SIGNALS.keys() - {"role"})
def test_merge_signals_keeps_each_field(field):
    given = Signals(**{field: SIGNALS[field]})
    assert getattr(merge_signals(Signals(), given), field) == getattr(given, field)


@pytest.mark.parametrize("field", WORK)
def test_merge_keeps_each_field(field):
    # movie() itself gives the title and the media type.
    given = movie(**{field: WORK[field]} if field not in ("title", "media_type") else {})
    assert getattr(merge(movie(), given), field) == getattr(given, field)


@pytest.mark.parametrize("field", RELEASE)
def test_merge_releases_keeps_each_field(field):
    given = release(**{field: RELEASE[field]})
    assert getattr(merge_releases(release(), given), field) == getattr(given, field)


@pytest.mark.parametrize("merge_two", ["loose", "strict"])
def test_a_translated_title_that_one_record_knows_is_one_work(merge_two, caplog):
    first = movie(year=1984)
    second = Work(title="Duna", aka=["Dune"], media_type=MediaType.MOVIE, year=1984,
                  credits=[director("David Lynch")])
    with caplog.at_level(logging.WARNING, logger="mediavocab.text.compare"):
        merged = merge(first, second, strict=merge_two == "strict")
    assert (merged.title, merged.aka) == ("Dune", ["Duna"])
    assert [c.entity.name for c in merged.credits] == ["David Lynch"]
    assert "differs" not in caplog.text
    assert merge(merged, second) == merged
    other = merge(second, first)
    assert (other.title, other.aka, other.credits) == ("Duna", ["Dune"], second.credits)


def test_releases_of_a_translated_work_join_their_lists():
    second = release(work=Work(title="Duna", aka=["Dune"], media_type=MediaType.MOVIE),
                     subtitle_languages=["pt"])
    assert merge_releases(release(), second, strict=True).subtitle_languages == ["pt"]


@pytest.mark.parametrize("first, second", [
    (dict(), dict(title="Dune Messiah")),
    (dict(year=1984), dict(year=2021)),
    (dict(runtime=8000), dict(runtime=9999)),
    (dict(), dict(media_type=MediaType.BOOK)),
    (dict(language="en"), dict(language="pt")),
    (dict(season=1), dict(season=2)),
    (dict(episode=1), dict(episode=2)),
    (dict(series_title="Dune"), dict(series_title="Emma")),
    (dict(production_country="US"), dict(production_country="FR")),
    (dict(production_country="US"), dict(publication_country="FR")),
    (dict(variant_kind=list(VariantKind)[0]), dict(variant_kind=list(VariantKind)[1])),
    (dict(edition="Theatrical"), dict(edition="Extended Director's Cut")),
    (dict(source_format="BluRay"), dict(source_format="VHS")),
    (dict(), dict(content_form=ContentForm.TRAILER)),
])
def test_a_conflict_keeps_the_first_title_and_edition_and_merges_one_time(first, second):
    given = {"title": "Dune", "media_type": MediaType.MOVIE, **first}
    a, b = Work(**given), Work(**{"title": "Dune", "media_type": MediaType.MOVIE, **second}, aka=["Arrakis"])
    with pytest.raises(IdentityConflict):
        merge(a, b, strict=True)
    merged = merge(a, b)
    assert (merged.title, merged.edition or None) == (a.title, a.edition or b.edition or None)
    assert merge(merged, b) == merged


@pytest.mark.parametrize("field", SIGNALS.keys() - {"role"})
def test_merge_signals_keeps_each_field_of_the_first_bag(field):
    given = Signals(**{field: SIGNALS[field]})
    assert getattr(merge_signals(given, Signals()), field) == getattr(given, field)


@pytest.mark.parametrize("field", WORK)
def test_merge_keeps_each_field_of_the_first_work(field):
    given = movie(**{field: WORK[field]} if field not in ("title", "media_type") else {})
    assert getattr(merge(given, movie()), field) == getattr(given, field)


@pytest.mark.parametrize("field", RELEASE)
def test_merge_releases_keeps_each_field_of_the_first_release(field):
    given = release(**{field: RELEASE[field]})
    assert getattr(merge_releases(given, release()), field) == getattr(given, field)


@pytest.mark.parametrize("field", [
    "region", "container", "codec", "bitrate", "platform", "resolution", "audio_language",
])
def test_a_release_merge_with_a_conflict_happens_one_time(field):
    a = release(**{field: "aa"})
    b = release(**{field: "bb"}, subtitle_languages=["pt"])
    merged = merge_releases(a, b)
    assert (getattr(merged, field), merged.subtitle_languages) == ("aa", [])
    assert merge_releases(merged, b) == merged
