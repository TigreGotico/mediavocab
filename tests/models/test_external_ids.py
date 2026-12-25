import logging

import pytest

from mediavocab import ExternalIds, MediaType, Release, Stream, Work
from mediavocab.models import external_ids as eid


# ---------------------------------------------------------------------------
# Well-known string constants
# ---------------------------------------------------------------------------

def test_known_keys_are_lowercase_strings():
    for k in eid.ALL_KNOWN_KEYS:
        assert isinstance(k, str)
        assert k == k.lower()
        assert " " not in k


def test_known_keys_unique():
    assert len(eid.ALL_KNOWN_KEYS) == len(set(eid.ALL_KNOWN_KEYS))


def test_a_few_well_known():
    assert eid.IMDB == "imdb"
    assert eid.MUSICBRAINZ_RECORDING == "musicbrainz_recording"
    assert eid.HOME_ASSISTANT == "home_assistant"


# ---------------------------------------------------------------------------
# ISBN auto-pairing on construction
# ---------------------------------------------------------------------------

def test_isbn10_backfills_isbn13():
    ids = ExternalIds(isbn_10="0261103288")
    assert ids.isbn_13 == "9780261103283"


def test_isbn13_backfills_isbn10():
    ids = ExternalIds(isbn_13="9780261103283")
    assert ids.isbn_10 == "0261103288"


def test_isbn_normalization_strips_formatting():
    ids = ExternalIds(isbn_10="0-261-10328-8", isbn_13="978-0-261-10328-3")
    assert ids.isbn_10 == "0261103288"
    assert ids.isbn_13 == "9780261103283"


def test_isbn13_no_pair_for_979():
    # 979 ISBNs cannot map to ISBN-10
    ids = ExternalIds(isbn_13="9791234567896")
    assert ids.isbn_10 is None


# ---------------------------------------------------------------------------
# is_empty
# ---------------------------------------------------------------------------

def test_is_empty_default_instance():
    assert ExternalIds().is_empty() is True


def test_is_empty_false_when_field_set():
    assert ExternalIds(imdb="tt0078748").is_empty() is False


def test_is_empty_false_when_extra_set():
    assert ExternalIds(extra={"custom": "x"}).is_empty() is False


# ---------------------------------------------------------------------------
# merge — first-writer-wins
# ---------------------------------------------------------------------------

def test_merge_fills_only_empty_fields():
    a = ExternalIds(imdb="tt0078748", tmdb_movie=348)
    b = ExternalIds(imdb="tt0000000", wikidata="Q103937")
    merged = a.merge(b)
    assert merged.imdb == "tt0078748"           # a wins
    assert merged.tmdb_movie == 348             # only on a
    assert merged.wikidata == "Q103937"         # only on b → filled


def test_merge_extra_first_writer_wins():
    a = ExternalIds(extra={"k": "from-a"})
    b = ExternalIds(extra={"k": "from-b", "other": "from-b"})
    merged = a.merge(b)
    assert merged.extra["k"] == "from-a"        # a wins
    assert merged.extra["other"] == "from-b"    # only on b


def test_merge_does_not_mutate_inputs():
    a = ExternalIds(imdb="tt1")
    b = ExternalIds(imdb="tt2")
    a.merge(b)
    assert a.imdb == "tt1"
    assert b.imdb == "tt2"


# ---------------------------------------------------------------------------
# to_dict / from_dict round-trip
# ---------------------------------------------------------------------------

def test_to_dict_omits_none():
    ids = ExternalIds(imdb="tt0078748", tmdb_movie=348)
    d = ids.to_dict()
    assert d == {"imdb": "tt0078748", "tmdb_movie": "348"}


def test_to_dict_includes_extra():
    ids = ExternalIds(imdb="tt1", extra={"custom": "x"})
    d = ids.to_dict()
    assert d == {"imdb": "tt1", "custom": "x"}


def test_from_dict_routes_unknown_to_extra():
    ids = ExternalIds.from_dict({
        "imdb": "tt1",
        "tmdb_movie": "348",
        "custom": "x",
    })
    assert ids.imdb == "tt1"
    assert ids.tmdb_movie == 348
    assert ids.extra == {"custom": "x"}


# ---------------------------------------------------------------------------
# streams extraction
# ---------------------------------------------------------------------------

def test_streams_youtube_video_id_expands_to_url():
    ids = ExternalIds(extra={"youtube_video_id": "dQw4w9WgXcQ"})
    streams = ids.streams
    assert len(streams) == 1
    s = streams[0]
    assert isinstance(s, Stream)
    assert s.platform == "youtube"
    assert s.kind == "video"
    assert s.url == "https://www.youtube.com/watch?v=dQw4w9WgXcQ"
    assert s.id == "dQw4w9WgXcQ"


def test_streams_passthrough_url_keys():
    ids = ExternalIds(extra={"bandcamp_track_url": "https://x.bandcamp.com/track/y"})
    streams = ids.streams
    assert len(streams) == 1
    assert streams[0].platform == "bandcamp"
    assert streams[0].url == "https://x.bandcamp.com/track/y"
    assert streams[0].id is None  # value WAS the URL, no template applied


def test_streams_empty_when_no_known_keys():
    ids = ExternalIds(imdb="tt1", extra={"unrelated": "value"})
    assert ids.streams == []


def test_streams_aggregates_multiple_platforms():
    ids = ExternalIds(extra={
        "youtube_video_id": "abc",
        "bandcamp_track_url": "https://x.bandcamp.com/track/y",
        "soundcloud_track_url": "https://soundcloud.com/x/y",
    })
    platforms = {s.platform for s in ids.streams}
    assert platforms == {"youtube", "bandcamp", "soundcloud"}


# ---------------------------------------------------------------------------
# Validation
# ---------------------------------------------------------------------------

def test_extra_forbid_on_unknown_top_level_key():
    """Unknown keys at the top level must be rejected — they belong in extra."""
    with pytest.raises(Exception):
        ExternalIds(unknown_provider_id="x")


# ---------------------------------------------------------------------------
# Work / Release `external_ids_model` typed accessor
# ---------------------------------------------------------------------------

def test_work_external_ids_model_roundtrip():
    from mediavocab import Work, MediaType
    w = Work(title="X", media_type=MediaType.MUSIC,
             external_ids={"tmdb": "1", "soundcloud_track_id": "7"})
    m = w.external_ids_model
    assert isinstance(m, ExternalIds)
    assert m.extra["soundcloud_track_id"] == "7"
    w.external_ids_model = ExternalIds(igdb_id=5)
    assert w.external_ids == {"igdb_id": "5"}


def test_release_external_ids_model_roundtrip():
    from mediavocab import Work, Release, MediaType
    r = Release(work=Work(title="X", media_type=MediaType.MUSIC))
    r.external_ids_model = ExternalIds(trakt_id=9)
    assert r.external_ids == {"trakt_id": "9"}
    assert isinstance(r.external_ids_model, ExternalIds)


# ---------------------------------------------------------------------------
# One vocabulary of known keys
# ---------------------------------------------------------------------------

def test_known_keys_hold_every_typed_field_once():
    typed = set(ExternalIds.model_fields) - {"extra"}
    assert typed <= set(eid.ALL_KNOWN_KEYS)
    assert eid.KNOWN_EXTERNAL_IDS == frozenset(eid.ALL_KNOWN_KEYS)
    assert len(eid.ALL_KNOWN_KEYS) == len(eid.KNOWN_EXTERNAL_IDS)


# ---------------------------------------------------------------------------
# A known key fills its typed field
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("key, value, field, expected", [
    ("anilist", "1", "anilist_id", 1),
    ("anidb", "2", "anidb_id", 2),
    ("myanimelist", "3", "mal_id", 3),
    ("igdb", "1942", "igdb_id", 1942),
    ("librivox", "4", "librivox_id", 4),
    ("podcast_index", "5", "podcast_index_id", 5),
    ("apple_podcasts", "6", "apple_podcast_id", 6),
    ("audible", "B002V0QUOC", "audible_asin", "B002V0QUOC"),
    ("openlibrary", "OL893415W", "olid", "OL893415W"),
    ("isbn", "978-0-261-10328-3", "isbn_13", "9780261103283"),
    ("isbn", "0-261-10328-8", "isbn_10", "0261103288"),
])
def test_a_known_key_fills_its_typed_field(key, value, field, expected):
    ids = ExternalIds.from_dict({key: value}, media_type=MediaType.BOOK)
    assert getattr(ids, field) == expected
    assert ids.to_dict()[key] == value
    assert ExternalIds.from_dict(ids.to_dict(), media_type=MediaType.BOOK) == ids


@pytest.mark.parametrize("media_type, movie, tv", [
    (MediaType.MOVIE, 603, None), (MediaType.SHORT_FILM, 603, None),
    (MediaType.EPISODIC_SERIES, None, 603), (MediaType.MUSIC, None, None),
    (None, None, None),
])
def test_the_media_type_selects_the_tmdb_field(media_type, movie, tv):
    ids = ExternalIds.from_dict({"tmdb": "603"}, media_type=media_type)
    assert (ids.tmdb_movie, ids.tmdb_tv, ids.extra) == (movie, tv, {"tmdb": "603"})


def test_a_work_and_a_release_pass_their_media_type():
    work = Work(title="Dune", media_type=MediaType.EPISODIC_SERIES, external_ids={"tmdb": "603"})
    assert work.external_ids_model.tmdb_tv == 603
    assert Release(work=work, external_ids={"tmdb": "603"}).external_ids_model.tmdb_tv == 603


def test_the_typed_name_wins_over_the_other_name():
    ids = ExternalIds.from_dict({"igdb": "1", "igdb_id": "2"})
    assert (ids.igdb_id, ids.extra) == (2, {"igdb": "1"})


# ---------------------------------------------------------------------------
# A bad value never raises
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("build", [
    lambda data: ExternalIds(**data), ExternalIds.model_validate, ExternalIds.from_dict,
])
def test_a_bad_value_stays_in_extra(build):
    ids = build({"tvdb": "abc", "tvmaze": "12.5", "imdb": "tt0087182"})
    assert (ids.tvdb, ids.tvmaze, ids.imdb) == (None, None, "tt0087182")
    assert ids.extra == {"tvdb": "abc", "tvmaze": "12.5"}
    assert ids.to_dict() == {"imdb": "tt0087182", "tvdb": "abc", "tvmaze": "12.5"}
    assert ExternalIds.from_dict(ids.to_dict()) == ids


def test_a_bad_value_under_the_other_name_stays_under_it():
    ids = ExternalIds.from_dict({"anilist": "abc", "igdb": "7"}, media_type=MediaType.MOVIE)
    assert (ids.anilist_id, ids.igdb_id, ids.extra) == (None, 7, {"anilist": "abc", "igdb": "7"})


def test_a_bad_value_logs_one_warning(caplog):
    with caplog.at_level(logging.WARNING):
        for _ in range(100):
            ExternalIds(rawg_id="not-a-number")
            ExternalIds.from_dict({"anidb": "not-a-number"})
    assert [r.getMessage() for r in caplog.records] == [
        "rawg_id: 'not-a-number' is not a valid value: kept in extra",
        "anidb: 'not-a-number' is not a valid value: kept in extra",
    ]


def test_a_merge_does_not_lose_a_good_value_to_a_bad_one():
    merged = ExternalIds(tvdb="abc").merge(ExternalIds(tvdb=5))
    assert (merged.tvdb, merged.to_dict()) == (5, {"tvdb": "5"})


@pytest.mark.parametrize("data", [
    {"isbn_10": "0261103288", "isbn": "9780141439518"},
    {"isbn_13": "9780141439518", "isbn": "0261103288"},
])
def test_isbn_does_not_pair_with_another_edition(data):
    ids = ExternalIds.from_dict(data)
    own = ExternalIds.from_dict({k: v for k, v in data.items() if k != "isbn"})
    assert (ids.isbn_10, ids.isbn_13) == (own.isbn_10, own.isbn_13)
    assert ids.extra == {"isbn": data["isbn"]}


@pytest.mark.parametrize("key, field", [
    ("anilist", "anilist_id"), ("myanimelist", "mal_id"), ("openlibrary", "olid"),
])
def test_a_key_of_a_person_fills_no_work_field(key, field):
    ids = ExternalIds.from_dict({key: "95269"})
    assert (getattr(ids, field), ids.extra) == (None, {key: "95269"})


@pytest.mark.parametrize("bad", ["abc", "", None])
def test_the_other_name_fills_an_empty_or_bad_typed_value(bad):
    ids = ExternalIds.from_dict({"anilist": "1", "anilist_id": bad}, media_type=MediaType.MOVIE)
    assert (ids.anilist_id, ids.to_dict()) == (1, {"anilist": "1", "anilist_id": "1"})


def test_a_replaced_bad_value_is_in_the_log(caplog):
    with caplog.at_level(logging.WARNING):
        ExternalIds.from_dict({"igdb": "1", "igdb_id": "seven"})
    assert [r.getMessage() for r in caplog.records] == [
        "igdb_id: 'seven' is not a valid value: replaced by igdb"]


def test_a_bad_value_does_not_overwrite_a_key_in_extra():
    ids = ExternalIds(tvdb="abc", extra={"tvdb": "5"})
    assert (ids.tvdb, ids.extra, ids.to_dict()) == (None, {"tvdb": "5"}, {"tvdb": "5"})


@pytest.mark.parametrize("value", ["5.0", " 5 ", "5", 5.0])
def test_the_other_name_takes_what_the_typed_name_takes(value):
    ids = ExternalIds.from_dict({"anilist": value}, media_type=MediaType.MOVIE)
    assert ids.anilist_id == ExternalIds(anilist_id=value).anilist_id == 5


def test_the_logged_value_is_short(caplog):
    with caplog.at_level(logging.WARNING):
        ExternalIds(trakt_id="x" * 10_000)
    assert len(caplog.records[0].getMessage()) < 150


def test_an_unknown_field_name_still_raises():
    with pytest.raises(ValueError):
        ExternalIds(tvbd="abc", tvdb="abc")
