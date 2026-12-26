"""The export says what a record is: an episode, a season, and when and where a release is offered."""
import json
from pathlib import Path

import pytest

from mediavocab import AvailabilityWindow, MediaType, Release, Work
from mediavocab.taxonomy import PIPELINE_SENTINELS
from mediavocab.io import release_to_schema_org, work_to_schema_org


def series(**kwargs):
    return Work(title="Pilot", media_type=kwargs.pop("media_type", MediaType.EPISODIC_SERIES), **kwargs)


@pytest.mark.parametrize("work, kind", [
    (series(episode=1), "TVEpisode"),
    (series(season=1, episode=0), "TVEpisode"),
    (series(media_type=MediaType.PODCAST, episode=3), "PodcastEpisode"),
    (series(season=2), "TVSeason"),
    (series(media_type=MediaType.PODCAST, season=2), "PodcastSeason"),
    (series(), "TVSeries"),
    (series(media_type=MediaType.PODCAST), "PodcastSeries"),
    (series(media_type=MediaType.AUDIO_DRAMA, episode=1), "RadioEpisode"),
    (series(media_type=MediaType.AUDIO_DRAMA, season=1), "RadioSeason"),
    (series(media_type=MediaType.AUDIO_DRAMA), "RadioEpisode"),
], ids=["episode", "special", "podcast-episode", "season", "podcast-season", "series", "podcast", "drama-episode",
        "drama-season", "drama"])
def test_the_type_is_that_of_the_part(work, kind):
    assert work_to_schema_org(work)["@type"] == kind


def test_an_episode_names_its_season():
    out = work_to_schema_org(series(series_title="Lost", season=1, episode=2))
    assert out["partOfSeason"] == {"@type": "CreativeWorkSeason", "seasonNumber": 1}
    assert (out["seasonNumber"], out["episodeNumber"]) == (1, 2)
    assert "partOfSeason" not in work_to_schema_org(series(season=1))


def release(*windows, **kwargs):
    return Release(work=series(), availability_windows=[AvailabilityWindow(**w) for w in windows], **kwargs)


@pytest.mark.parametrize("windows, starts, ends", [
    ([{"start": "2020", "end": "2021"}, {"start": "2023"}], "2020", None),
    ([{"end": "2020"}, {"start": "2022", "end": "2023"}], None, "2023"),
    ([{"start": "2020", "end": "2021"}, {"start": "2021-03", "end": "2021-06-01"}], "2020", "2021"),
    ([{"start": "2020-05", "end": "2021"}], "2020-05", "2021"),
], ids=["no-end", "no-start", "a-year-outlasts-its-days", "one-window"])
def test_availability_covers_every_window(windows, starts, ends):
    out = release_to_schema_org(release(*windows))
    assert (out.get("availabilityStarts"), out.get("availabilityEnds")) == (starts, ends)
    offer = out["offers"]
    assert (offer.get("availabilityStarts"), offer.get("availabilityEnds")) == (starts, ends)


def test_the_offer_holds_the_regions():
    out = release_to_schema_org(release(region_locked=True, regions_available=["US", "PT"]))
    assert out["offers"] == {"@type": "Offer", "eligibleRegion": ["US", "PT"]}
    assert out["availableInCountry"] == [{"@type": "Country", "name": "US"}, {"@type": "Country", "name": "PT"}]


def test_no_offer_without_regions_or_windows():
    assert "offers" not in release_to_schema_org(release())


DOMAINS = json.loads((Path(__file__).parent / "data" / "schema_org_domains.json").read_text(encoding="utf-8"))
# The export writes these on some types that schema.org does not give them to, so that no reader loses a key.
OUTSIDE_THEIR_DOMAIN = {
    "availabilityEnds", "availabilityStarts", "contentUrl", "countryOfOrigin", "datePublished", "duration",
    "encodingFormat", "episodeNumber", "genre", "inLanguage", "license", "partOfSeries", "seasonNumber",
}
MEDIA = [m for m in MediaType if m not in PIPELINE_SENTINELS]


def full_release(media_type, season, episode):
    work = Work(title="Pilot", media_type=media_type, season=season, episode=episode, series_title="Lost",
                year=2004, language="en", runtime=2520, content_genres=["drama"], country="US", aka=["Part 1"],
                external_ids={"imdb": "tt0636289", "tmdb_tv": "4607", "musicbrainz_recording": "x", "wikidata": "Q1"})
    return Release(work=work, uri="file:///pilot", container="mp4", audio_language="en", license="CC-BY-4.0",
                   image="file:///pilot.jpg", region_locked=True, regions_available=["US"],
                   availability_windows=[AvailabilityWindow(start="2020", end="2021")])


def outside(node, top=True):
    """(type, property) of each property of ``node`` that its type does not take."""
    kind = node["@type"]
    for name, value in node.items():
        if name == "availableInCountry" and top:
            continue  # no schema.org property; `offers` holds the regions
        if name.startswith("@") or top and name in OUTSIDE_THEIR_DOMAIN:
            continue
        if not set(DOMAINS["types"][kind]) & set(DOMAINS["domains"][name]):
            yield kind, name
        for child in value if isinstance(value, list) else [value]:
            if isinstance(child, dict):
                yield from outside(child, top=False)


@pytest.mark.parametrize("episode", [None, 2])
@pytest.mark.parametrize("season", [None, 1])
@pytest.mark.parametrize("media_type", MEDIA, ids=lambda m: m.value)
def test_each_property_belongs_to_its_type(media_type, season, episode):
    release = full_release(media_type, season, episode)
    assert list(outside(work_to_schema_org(release.work))) == []
    assert list(outside(release_to_schema_org(release))) == []


@pytest.mark.parametrize("media_type, season, episode", [
    (MediaType.EPISODIC_SERIES, 1, 2), (MediaType.EPISODIC_SERIES, 1, None), (MediaType.PODCAST, None, 2),
    (MediaType.AUDIO_DRAMA, 1, None),
], ids=["episode", "season", "podcast-episode", "drama-season"])
def test_the_series_page_is_that_of_the_series(media_type, season, episode):
    out = work_to_schema_org(full_release(media_type, season, episode).work)
    page, imdb = "https://www.themoviedb.org/tv/4607", "https://www.imdb.com/title/tt0636289/"
    own = "https://musicbrainz.org/recording/x", "https://www.wikidata.org/wiki/Q1"
    # An episode has an IMDb ID of its own, a season has none.
    of_series, of_record = (page, [imdb, *own]) if episode else ([imdb, page], list(own))
    assert out["partOfSeries"] == {"@type": "CreativeWorkSeries", "name": "Lost", "sameAs": of_series}
    assert out["sameAs"] == of_record


def test_a_series_keeps_its_own_page_and_a_nameless_one_still_links():
    ids = {"tmdb": "4607"}
    assert work_to_schema_org(series(external_ids=ids))["sameAs"] == "https://www.themoviedb.org/tv/4607"
    out = work_to_schema_org(series(episode=1, external_ids=ids))
    assert out["partOfSeries"] == {"@type": "CreativeWorkSeries", "sameAs": "https://www.themoviedb.org/tv/4607"}
    assert "sameAs" not in out


def test_a_radio_station_makes_the_offer():
    out = release_to_schema_org(full_release(MediaType.RADIO, None, None))
    assert out["makesOffer"]["eligibleRegion"] == ["US"] and "offers" not in out


@pytest.mark.parametrize("first, second, latest", [
    ("2025-01-01T11:00:00+09:00", "2025-01-01T06:00:00Z", "2025-01-01T06:00:00Z"),
    ("2021", "2021-06-01", "2021"),
    ("2021-06", "2021-06-30", "2021-06"),
    ("2021-12-31", "2022", "2022"),
])
def test_the_latest_end_is_the_latest_moment(first, second, latest):
    # The second window starts where the first one ends.
    windows = [AvailabilityWindow(start="2000", end=first), AvailabilityWindow(start=first, end=second)]
    for order in (windows, windows[::-1]):
        rel = Release(work=series(), availability_windows=order)
        assert release_to_schema_org(rel)["availabilityEnds"] == latest


@pytest.mark.parametrize("first, start, second, latest", [
    ("2021", "2020-12-31T20:00:00-05:00", "2020-12-31T23:00:00-05:00", "2021"),
    ("2021", "2021-12-31", "2022-01-01T00:00:00Z", "2022-01-01T00:00:00Z"),
    ("2021-06", "2021-06-30", "2021-07-01", "2021-07-01"),
    ("2021-12", "2021-12", "9999", "9999"),
])
def test_a_coarse_end_is_compared_with_a_moment_of_any_offset(first, start, second, latest):
    windows = [AvailabilityWindow(start="2000", end=first), AvailabilityWindow(start=start, end=second)]
    out = release_to_schema_org(Release(work=series(), availability_windows=windows))
    assert out["availabilityEnds"] == latest
