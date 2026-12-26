"""schema.org JSON-LD serialisation for Work and Release.

Produces dicts compatible with ``json.dumps`` that conform to schema.org
markup. Consumers can embed the output in ``<script type="application/ld+json">``
tags for SEO, pass it to linked-data pipelines, or use it as a portable
interchange format with tools that understand schema.org.

Only a subset of schema.org properties is mapped — the ones that correspond
directly to mediavocab fields with high confidence. Extension properties go
in ``extra_props`` kwargs.

Reference: https://schema.org
"""
from __future__ import annotations

from datetime import datetime, timezone
from functools import cmp_to_key
from typing import TYPE_CHECKING, Any, Dict, Tuple

if TYPE_CHECKING:
    from mediavocab.models.work import Release, Work

from mediavocab._iso_date import iso_compare
from mediavocab.taxonomy.media_type import MediaType

# mediavocab MediaType → schema.org @type
_TYPE_MAP: Dict[MediaType, str] = {
    MediaType.MOVIE:              "Movie",
    MediaType.SHORT_FILM:         "Movie",
    MediaType.EPISODIC_SERIES:    "TVSeries",
    MediaType.TV:                 "BroadcastService",
    MediaType.MUSIC:              "MusicRecording",
    MediaType.MUSIC_VIDEO:        "MusicVideoObject",
    MediaType.PODCAST:            "PodcastSeries",
    MediaType.AUDIOBOOK:          "Audiobook",
    MediaType.AUDIO_DRAMA:        "RadioEpisode",
    MediaType.RADIO:              "RadioStation",
    MediaType.BOOK:               "Book",
    MediaType.COMIC:              "ComicStory",
    MediaType.GAME:               "VideoGame",
    MediaType.INTERACTIVE_FICTION: "SoftwareApplication",
    MediaType.SOUND_EFFECT:       "AudioObject",
    MediaType.PROCEDURAL_AMBIENT: "AudioObject",
    MediaType.PLAYLIST:           "MusicPlaylist",
}


# A record of a part has another type than the record of the whole.
_EPISODE_TYPES = {MediaType.EPISODIC_SERIES: "TVEpisode", MediaType.PODCAST: "PodcastEpisode",
                  MediaType.AUDIO_DRAMA: "RadioEpisode"}
_SEASON_TYPES = {MediaType.EPISODIC_SERIES: "TVSeason", MediaType.PODCAST: "PodcastSeason",
                 MediaType.AUDIO_DRAMA: "RadioSeason"}


def _end_moment(end: str) -> Tuple[datetime, int]:
    """Sort key of the end of a window. A year or a month lasts until the next one
    starts, in UTC; at that same moment a date or a time is the later one."""
    if len(end) < 10:
        year, month = int(end[:4]), int(end[5:] or 12)
        year, month = year + month // 12, month % 12 + 1
        moment = datetime(year, month, 1) if year <= datetime.max.year else datetime.max
        rank = -len(end)  # a year before a month that ends with it
    else:
        moment, rank = datetime.fromisoformat(end.replace("Z", "+00:00")), 0
    return (moment if moment.tzinfo else moment.replace(tzinfo=timezone.utc)), rank



def _iso_duration(seconds: float) -> str:
    """Convert seconds to ISO 8601 duration string (e.g. PT1H47M22S)."""
    total = int(seconds)
    h = total // 3600
    m = (total % 3600) // 60
    s = total % 60
    parts = "PT"
    if h:
        parts += f"{h}H"
    if m:
        parts += f"{m}M"
    if s or not (h or m):
        parts += f"{s}S"
    return parts


def work_to_schema_org(work: "Work", **extra_props) -> Dict[str, Any]:
    """Serialise a ``Work`` to a schema.org JSON-LD dict.

    Args:
        work: the Work to serialise.
        **extra_props: additional schema.org properties to merge in.

    Returns:
        A plain dict suitable for ``json.dumps``. The ``@context`` key is
        always ``"https://schema.org"``.
    """
    parts = _EPISODE_TYPES if work.episode is not None else _SEASON_TYPES if work.season is not None else {}
    schema_type = parts.get(work.media_type) or _TYPE_MAP.get(work.media_type, "CreativeWork")

    out: Dict[str, Any] = {
        "@context": "https://schema.org",
        "@type":    schema_type,
        "name":     work.title,
    }

    if work.year:
        out["datePublished"] = str(work.year)
    if work.language:
        out["inLanguage"] = work.language
    if work.runtime:
        out["duration"] = _iso_duration(work.runtime)
    if work.content_genres:
        out["genre"] = list(work.content_genres)

    country = work.country
    if country:
        out["countryOfOrigin"] = {"@type": "Country", "name": country}

    if work.series_title:
        out["partOfSeries"] = {"@type": "CreativeWorkSeries",
                               "name": work.series_title}
    if work.season is not None:
        out["seasonNumber"] = work.season
    if work.episode is not None:
        out["episodeNumber"] = work.episode
        if work.season is not None and work.media_type in _EPISODE_TYPES:
            out["partOfSeason"] = {"@type": "CreativeWorkSeason", "seasonNumber": work.season}

    if work.aka:
        out["alternateName"] = work.aka[0] if len(work.aka) == 1 else work.aka

    # External IDs → sameAs links for well-known authorities
    eids = work.external_ids or {}
    same_as, of_series = [], []
    part = work.media_type in parts
    if eids.get("imdb"):
        # IMDb gives a season no ID of its own, so that of a season record names the series.
        links = of_series if part and parts is _SEASON_TYPES else same_as
        links.append(f"https://www.imdb.com/title/{eids['imdb']}/")
    # The bare "tmdb" key takes the kind of the Work.
    series = work.media_type == MediaType.EPISODIC_SERIES
    tv = eids.get("tmdb_tv") or (eids.get("tmdb") if series else None)
    movie = eids.get("tmdb_movie") or (None if series else eids.get("tmdb"))
    if tv and (series or not movie):
        # The ID names the series, so for an episode or a season it is not the record's own page.
        (of_series if part else same_as).append(f"https://www.themoviedb.org/tv/{tv}")
    elif movie:
        same_as.append(f"https://www.themoviedb.org/movie/{movie}")
    if eids.get("musicbrainz_recording"):
        same_as.append(
            f"https://musicbrainz.org/recording/{eids['musicbrainz_recording']}"
        )
    if eids.get("wikidata"):
        same_as.append(f"https://www.wikidata.org/wiki/{eids['wikidata']}")
    if same_as:
        out["sameAs"] = same_as[0] if len(same_as) == 1 else same_as
    if of_series:
        series_of = out.setdefault("partOfSeries", {"@type": "CreativeWorkSeries"})
        series_of["sameAs"] = of_series[0] if len(of_series) == 1 else of_series

    out.update(extra_props)
    return out


def release_to_schema_org(release: "Release", **extra_props) -> Dict[str, Any]:
    """Serialise a ``Release`` to a schema.org JSON-LD dict.

    Starts from ``work_to_schema_org(release.work)`` and adds delivery /
    availability / rights properties from the Release.

    Args:
        release: the Release to serialise.
        **extra_props: additional schema.org properties to merge in.
    """
    out = work_to_schema_org(release.work)

    if release.uri:
        out["url"] = release.uri
        out["contentUrl"] = release.uri
    if release.container:
        out["encodingFormat"] = release.container
    if release.audio_language:
        out["inLanguage"] = release.audio_language  # override with dub language

    if release.license:
        lic = release.license_model            # typed read-only overlay (§7.2)
        if lic and lic.url:
            out["license"] = lic.url
        else:
            out["license"] = release.license   # canonical SPDX string

    if release.regions_available:
        out["availableInCountry"] = [
            {"@type": "Country", "name": r} for r in release.regions_available
        ]

    # The earliest start and the latest end. A window without one is open on that side.
    windows = release.availability_windows
    offer: Dict[str, Any] = {}
    if windows and all(w.start for w in windows):
        offer["availabilityStarts"] = min((w.start for w in windows), key=cmp_to_key(iso_compare))
    if windows and all(w.end for w in windows):
        offer["availabilityEnds"] = max((w.end for w in windows), key=_end_moment)
    out.update(offer)
    # schema.org reads availability and regions from an Offer.
    if release.regions_available:
        offer["eligibleRegion"] = list(release.regions_available)
    if offer:
        # A RadioStation is an organisation and a place, which make offers.
        out["makesOffer" if release.work.media_type == MediaType.RADIO else "offers"] = {"@type": "Offer", **offer}

    if release.image:
        out["image"] = release.image

    out.update(extra_props)
    return out
