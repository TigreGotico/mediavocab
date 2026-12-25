"""``ExternalIds`` holds each ID once (spec: §7.1)."""
import pytest

from mediavocab import ExternalIds, MediaType


@pytest.mark.parametrize("data, media_type, expected", [
    ({"anilist": "1"}, MediaType.MOVIE, {"anilist_id": "1"}),
    ({"anilist": "1", "anilist_id": "1"}, MediaType.MOVIE, {"anilist_id": "1"}),
    ({"anilist": "2", "anilist_id": "1"}, MediaType.MOVIE, {"anilist_id": "1", "anilist": "2"}),
    ({"anilist": "1"}, None, {"anilist": "1"}),
    ({"tmdb": "603"}, MediaType.MOVIE, {"tmdb_movie": "603"}),
    ({"isbn": "0-261-10328-8", "isbn_13": "9780261103283"}, None,
     {"isbn_10": "0261103288", "isbn_13": "9780261103283"}),
    ({"isbn": "9780306406157", "isbn_13": "9780261103283"}, None,
     {"isbn_10": "0261103288", "isbn_13": "9780261103283", "isbn": "9780306406157"}),
])
def test_one_key_for_each_id(data, media_type, expected):
    ids = ExternalIds.from_dict(data, media_type)
    assert ids.to_dict() == expected
    assert ExternalIds.from_dict(ids.to_dict(), media_type) == ids
