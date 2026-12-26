"""The export says what a record is: an episode, a season, and when and where a release is offered."""
import pytest

from mediavocab import AvailabilityWindow, MediaType, Release, Work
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
], ids=["episode", "special", "podcast-episode", "season", "podcast-season", "series", "podcast", "drama"])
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
