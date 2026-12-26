"""External identifiers: the key names and a typed model.

A record keeps them in ``external_ids: Dict[str, str]``. The constants here are
the key names. ``ExternalIds`` is a typed view of the same dict, with
validation, ISBN pairs and a merge where the first value wins.
"""
from __future__ import annotations

import logging
from functools import lru_cache
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, ConfigDict, Field, TypeAdapter, ValidationError, model_validator

from mediavocab.taxonomy import MediaType

_LOG = logging.getLogger(__name__)


def _isbn_digits(value: str) -> str:
    """Strip hyphens and spaces; uppercase a trailing 'x' check digit."""
    return "".join(ch for ch in value.upper() if ch.isdecimal() or ch == "X")


def normalize_isbn(value: str) -> Optional[str]:
    """Return a clean ISBN with no hyphens/spaces, or ``None`` if unrecognised.

    Accepts 10- or 13-digit ISBNs; preserves the trailing ``X`` check digit
    on ISBN-10. Does not verify the check digit — pass through any string
    of the right length so consumers can keep imperfectly-typed catalogue
    entries.
    """
    if not value:
        return None
    digits = _isbn_digits(value)
    if len(digits) in (10, 13):
        return digits
    return None


def isbn10_to_13(isbn10: str) -> Optional[str]:
    """Convert a 10-character ISBN to its 13-character form.

    Returns ``None`` on bad input.
    """
    digits = _isbn_digits(isbn10)
    if len(digits) != 10:
        return None
    body = "978" + digits[:9]
    try:
        total = sum((1 if i % 2 == 0 else 3) * int(c) for i, c in enumerate(body))
    except ValueError:
        return None
    check = (10 - total % 10) % 10
    return body + str(check)


def isbn13_to_10(isbn13: str) -> Optional[str]:
    """Convert a 978-prefixed 13-character ISBN to its 10-character form.

    Returns ``None`` for non-978 prefixes (979- ISBNs cannot be expressed
    as ISBN-10) or otherwise malformed input.
    """
    digits = _isbn_digits(isbn13)
    if len(digits) != 13 or not digits.startswith("978"):
        return None
    body = digits[3:12]
    if not body.isdecimal():
        return None
    total = sum((10 - i) * int(c) for i, c in enumerate(body))
    rem = (11 - total % 11) % 11
    check = "X" if rem == 10 else str(rem)
    return body + check


# ---------------------------------------------------------------------------
# Well-known key constants
# ---------------------------------------------------------------------------

# Film and TV
IMDB = "imdb"
TMDB = "tmdb"
TVMAZE = "tvmaze"
TVDB = "tvdb"

# Music
MUSICBRAINZ_ARTIST = "musicbrainz_artist"
MUSICBRAINZ_RECORDING = "musicbrainz_recording"
MUSICBRAINZ_RELEASE = "musicbrainz_release"
MUSICBRAINZ_RELEASE_GROUP = "musicbrainz_release_group"
MUSICBRAINZ_LABEL = "musicbrainz_label"
DISCOGS_ARTIST = "discogs_artist"
DISCOGS_RELEASE = "discogs_release"
SPOTIFY = "spotify"
ISRC = "isrc"
LASTFM = "lastfm"
AUDIODB_ARTIST = "audiodb_artist_id"
AUDIODB_ALBUM = "audiodb_album_id"
AUDIODB_TRACK = "audiodb_track_id"
BANDCAMP_ARTIST = "bandcamp_band_id"
SOUNDCLOUD_USER = "soundcloud_user_id"
YOUTUBE_MUSIC_ARTIST_BROWSE = "youtube_music_artist_browse_id"

# Books
ISBN = "isbn"
OPENLIBRARY = "openlibrary"
GOODREADS = "goodreads"

# Audio long-form
AUDIBLE = "audible"
LIBRIVOX = "librivox"
PODCAST_INDEX = "podcast_index"
APPLE_PODCASTS = "apple_podcasts"

# Radio
TUNEIN = "tunein"
RADIO_BROWSER = "radio_browser"
RDS_PI = "rds_pi"

# Audio drama
BIG_FINISH = "big_finish"

# Games
IGDB = "igdb"
MOBYGAMES = "mobygames"
STEAM = "steam"
GOG = "gog"

# Variants / fan edits
# Note: there are two databases historically called "IFDB":
#   - IFDB.org: the Interactive Fiction Database (Infocom, Inform, Twine)
#   - Internet Fanedit Database (the fanedit.org community DB)
# We reserve `ifdb` for interactive fiction (more widely cited externally)
# and use `fanedit_ifdb` for the fanedit one.
IFDB = "ifdb"                # Interactive Fiction Database — see also IF block below
FANEDIT_IFDB = "fanedit_ifdb"
FANEDIT_ORG = "fanedit_org"

# Interactive fiction
IFICTION = "ifiction"        # ifiction.org IFiction archive
ALEXA_SKILL = "alexa_skill"
GOOGLE_ACTION = "google_action"
MYCROFT_SKILL = "mycroft_skill"

# Adult
IAFD = "iafd"
ADULTFILMDATABASE = "adultfilmdatabase"

# Comics / anime / manga
COMIXOLOGY = "comixology"
ANILIST = "anilist"
MYANIMELIST = "myanimelist"
ANIDB = "anidb"

# Film discovery / social cataloguing
LETTERBOXD = "letterboxd"

# Music streaming / distribution
BANDCAMP = "bandcamp"
SOUNDCLOUD = "soundcloud"
YOUTUBE_CHANNEL = "youtube_channel"
YOUTUBE_CHANNEL_ID = "youtube_channel_id"
YOUTUBE_VIDEO = "youtube_video"
YOUTUBE_MUSIC_ARTIST = "youtube_music_artist"

# Books — additional backends
HARDCOVER = "hardcover"
READING_GLASSES = "reading_glasses"        # rreading-glasses API backend

# Podcasts — feed-level ID distinct from episode-level
PODCAST_INDEX_FEED = "podcast_index_feed"

# Radio — station-level browser UUID
RADIO_BROWSER_UUID = "radio_browser_uuid"

# iHeartRadio
IHEART_STATION = "iheart_station_id"
IHEART_PODCAST = "iheart_podcast_id"
IHEART_EPISODE = "iheart_episode_id"
IHEART_ARTIST = "iheart_artist_id"
IHEART_TRACK = "iheart_track_id"
IHEART_PLAYLIST = "iheart_playlist_id"

# Music streaming — asset-level IDs emitted by clients
# (nuvem_de_som, py_bandcamp, tutubo). URLs / logos stay in `extra`; these are
# identifiers, not delivery addresses (T6, A7).
SOUNDCLOUD_TRACK = "soundcloud_track_id"
SOUNDCLOUD_PLAYLIST = "soundcloud_playlist_id"
BANDCAMP_TRACK = "bandcamp_track_id"
BANDCAMP_ALBUM = "bandcamp_album_id"
YOUTUBE_PLAYLIST = "youtube_playlist"
YOUTUBE_BROWSE = "youtube_browse"
YOUTUBE_ALBUM_BROWSE = "youtube_album_browse"

# Radio — station-level IDs emitted by clients (tunein, radiosoma)
TUNEIN_STATION = "tunein_station_id"
SOMA_FM_CHANNEL = "soma_fm_channel_id"

# Audiobook / fan edit — client-emitted IDs (audiobooker, pyfanedit)
AUDIOBOOKER_ID = "audiobooker_id"
FANEDIT_SLUG = "fanedit_slug"

# Devices and routing
HOME_ASSISTANT = "home_assistant"
MQTT_TOPIC = "mqtt_topic"

# Anything else: free-form
WIKIDATA = "wikidata"
YOUTUBE = "youtube"

_NAMED_KEYS = (
    IMDB, TMDB, TVMAZE, TVDB,
    MUSICBRAINZ_ARTIST, MUSICBRAINZ_RECORDING, MUSICBRAINZ_RELEASE,
    MUSICBRAINZ_RELEASE_GROUP, MUSICBRAINZ_LABEL,
    DISCOGS_ARTIST, DISCOGS_RELEASE, SPOTIFY, ISRC, LASTFM,
    AUDIODB_ARTIST, AUDIODB_ALBUM, AUDIODB_TRACK,
    BANDCAMP_ARTIST, SOUNDCLOUD_USER, YOUTUBE_MUSIC_ARTIST_BROWSE,
    ISBN, OPENLIBRARY, GOODREADS,
    AUDIBLE, LIBRIVOX, PODCAST_INDEX, APPLE_PODCASTS,
    TUNEIN, RADIO_BROWSER, RDS_PI,
    BIG_FINISH,
    IGDB, MOBYGAMES, STEAM, GOG,
    IFDB, FANEDIT_IFDB, FANEDIT_ORG,
    IFICTION, ALEXA_SKILL, GOOGLE_ACTION, MYCROFT_SKILL,
    IAFD, ADULTFILMDATABASE,
    COMIXOLOGY, ANILIST, MYANIMELIST, ANIDB,
    LETTERBOXD,
    BANDCAMP, SOUNDCLOUD, YOUTUBE_CHANNEL, YOUTUBE_CHANNEL_ID,
    YOUTUBE_VIDEO, YOUTUBE_MUSIC_ARTIST,
    HARDCOVER, READING_GLASSES,
    PODCAST_INDEX_FEED, RADIO_BROWSER_UUID,
    IHEART_STATION, IHEART_PODCAST, IHEART_EPISODE,
    IHEART_ARTIST, IHEART_TRACK, IHEART_PLAYLIST,
    SOUNDCLOUD_TRACK, SOUNDCLOUD_PLAYLIST, BANDCAMP_TRACK, BANDCAMP_ALBUM,
    YOUTUBE_PLAYLIST, YOUTUBE_BROWSE, YOUTUBE_ALBUM_BROWSE,
    TUNEIN_STATION, SOMA_FM_CHANNEL,
    AUDIOBOOKER_ID, FANEDIT_SLUG,
    HOME_ASSISTANT, MQTT_TOPIC,
    WIKIDATA, YOUTUBE,
)

# A known key that names the same ID as a typed field. "tmdb" and "isbn" also
# need the media type or the length to select their field.
_SAME_ID = {
    ANILIST: "anilist_id",
    ANIDB: "anidb_id",
    MYANIMELIST: "mal_id",
    IGDB: "igdb_id",
    LIBRIVOX: "librivox_id",
    PODCAST_INDEX: "podcast_index_id",
    APPLE_PODCASTS: "apple_podcast_id",
    AUDIBLE: "audible_asin",
    OPENLIBRARY: "olid",
}
# These also name a person or a company, so they fill a field only for a work.
_WORK_ONLY = frozenset({ANILIST, MYANIMELIST, OPENLIBRARY})
_TMDB_FIELD = {
    MediaType.MOVIE: "tmdb_movie",
    MediaType.SHORT_FILM: "tmdb_movie",
    MediaType.EPISODIC_SERIES: "tmdb_tv",
}


_INT = TypeAdapter(int)


@lru_cache(maxsize=1024)
def _log_bad_value(key: str, shown: str, outcome: str) -> None:
    _LOG.warning("%s: %s is not a valid value: %s", key, shown, outcome)


def _warn_bad_value(key: str, value: Any, outcome: str = "kept in extra") -> None:
    _log_bad_value(key, repr(value)[:80], outcome)


def _fits(annotation: Any, value: Any) -> bool:
    """True when a field of this type takes the value."""
    if annotation != Optional[int]:
        return isinstance(value, str)
    # The usual ID. It needs no call into pydantic.
    if type(value) is str and value.isascii() and value.isdigit():
        return True
    try:
        _INT.validate_python(value)
    except ValidationError:
        return False
    return True


# ---------------------------------------------------------------------------
# Stream extraction — IDs in `extra` that resolve to playable URLs
# ---------------------------------------------------------------------------

# (extra_key, platform, media_type, url_template_or_None)
# url_template uses {id} as the placeholder; None means the value IS the URL.
_STREAM_MAP = (
    ("soundcloud_track_url",      "soundcloud",    "track",    None),
    ("bandcamp_track_url",        "bandcamp",      "track",    None),
    ("bandcamp_album_url",        "bandcamp",      "album",    None),
    ("music_video_url",           "youtube",       "video",    None),
    ("youtube_video_id",          "youtube",       "video",    "https://www.youtube.com/watch?v={id}"),
    ("youtube_music_video_id",    "youtube_music", "video",    "https://music.youtube.com/watch?v={id}"),
    ("youtube_music_playlist_id", "youtube_music", "playlist", "https://music.youtube.com/playlist?list={id}"),
    ("stream_url",                "radio",         "stream",   None),
)


class Stream(BaseModel):
    """A playable stream of a known platform, made by ``ExternalIds.streams``.

    It is a view of an ``external_ids`` key and is not stored. ``kind`` is what
    the platform calls the asset ("track", "video", "playlist"), not a
    ``MediaType``.
    """

    model_config = ConfigDict(extra="forbid")

    platform: str         # "bandcamp", "soundcloud", "youtube", "youtube_music", "radio", …
    url: str              # fully-formed playable URL
    kind: str             # "track", "album", "video", "playlist", "stream"
    id: Optional[str] = None  # raw ID when the URL was constructed from one


# ---------------------------------------------------------------------------
# Typed external-id model
# ---------------------------------------------------------------------------

class ExternalIds(BaseModel):
    """A typed view of an ``external_ids`` dict, with ``to_dict`` and ``from_dict``.

    An unknown key goes to ``extra``. A value that does not fit its field logs one
    warning and stays in ``extra`` under its name, if that key is free. An unknown
    field name raises.
    """

    model_config = ConfigDict(extra="forbid")

    # MusicBrainz
    musicbrainz_recording: Optional[str] = None
    musicbrainz_release: Optional[str] = None
    musicbrainz_release_group: Optional[str] = None
    musicbrainz_work: Optional[str] = None
    musicbrainz_artist: Optional[str] = None
    musicbrainz_label: Optional[str] = None

    # Video
    imdb: Optional[str] = None             # tt-id
    tmdb_movie: Optional[int] = None
    tmdb_tv: Optional[int] = None
    tvdb: Optional[int] = None
    tvmaze: Optional[int] = None
    trakt_id: Optional[int] = None

    # Books
    isbn_10: Optional[str] = None
    isbn_13: Optional[str] = None
    olid: Optional[str] = None
    goodreads: Optional[str] = None
    google_books_id: Optional[str] = None

    # Linked-data hub
    wikidata: Optional[str] = None         # Q-id

    # People
    tmdb_person: Optional[int] = None
    imdb_person: Optional[str] = None      # nm-id

    # Music platform IDs — artist / release / track
    discogs_artist: Optional[int] = None
    audiodb_artist_id: Optional[int] = None
    audiodb_album_id: Optional[int] = None
    audiodb_track_id: Optional[int] = None
    bandcamp_band_id: Optional[int] = None
    soundcloud_user_id: Optional[str] = None
    youtube_channel_id: Optional[str] = None
    youtube_music_artist_browse_id: Optional[str] = None

    # Encyclopaedia Metallum (metal-archives.com) ids
    metal_archives_band: Optional[int] = None
    metal_archives_release: Optional[int] = None
    metal_archives_song: Optional[int] = None
    metal_archives_label: Optional[int] = None
    metal_archives_artist: Optional[int] = None

    # Release variants
    fanedit_id: Optional[int] = None             # IFDB WordPress post ID
    derived_from_imdb: Optional[str] = None      # parent IMDb tt-id when this record IS a variant

    # Physical-disc catalogues
    discogs_release: Optional[int] = None
    bluray_com_id: Optional[int] = None
    dvdcompare_id: Optional[str] = None

    # Audiobook / podcast
    podcast_index_id: Optional[int] = None
    audible_asin: Optional[str] = None
    librivox_id: Optional[int] = None
    apple_podcast_id: Optional[int] = None
    listen_notes_id: Optional[str] = None

    # Anime / manga — work-level
    anilist_id: Optional[int] = None
    mal_id: Optional[int] = None
    anidb_id: Optional[int] = None

    # Anime / manga — entity-level
    anilist_staff_id: Optional[int] = None
    anilist_studio_id: Optional[int] = None
    anilist_character_id: Optional[int] = None
    mal_person_id: Optional[int] = None
    mal_studio_id: Optional[int] = None
    mal_character_id: Optional[int] = None

    # Games
    opencritic_id: Optional[int] = None
    rawg_id: Optional[int] = None
    igdb_id: Optional[int] = None

    # iHeartRadio
    iheart_station_id: Optional[str] = None
    iheart_podcast_id: Optional[str] = None
    iheart_episode_id: Optional[str] = None
    iheart_artist_id: Optional[str] = None
    iheart_track_id: Optional[str] = None
    iheart_playlist_id: Optional[str] = None

    # Anything else a provider produced that we don't have a slot for.
    # Values may be any JSON-serialisable type — str, int, float, bool, list,
    # or dict. Common keys: "cover_url", "feed_url", "image_url", "slug",
    # "soundcloud_track_url", "bandcamp_track_url", "youtube_video_id".
    extra: Dict[str, Any] = Field(default_factory=dict)

    @model_validator(mode="wrap")
    @classmethod
    def _keep_bad_values(cls, data, handler):
        """A bad value from another service does not raise."""
        try:
            return handler(data)
        except ValidationError as error:
            bad = {e["loc"][0] for e in error.errors() if e["loc"]}
            if not isinstance(data, dict) or not bad <= set(cls.model_fields) - {"extra"}:
                raise
            extra = dict(data.get("extra") or {})
            for name in bad:
                if name in extra:
                    _warn_bad_value(name, data[name], "dropped")
                else:
                    extra[name] = data[name]
                    _warn_bad_value(name, data[name])
            good = {k: v for k, v in data.items() if k not in bad}
            return handler({**good, "extra": extra})

    @model_validator(mode="after")
    def _normalize_and_pair_isbn(self) -> "ExternalIds":
        """Canonicalise ISBN forms and back-fill the sibling representation.

        ``ISBN-10`` and ``ISBN-13`` (for 978-prefixed editions) describe
        the same edition; without normalisation the catalogue would
        treat ``"0-261-10328-8"`` and ``"9780261103283"`` as different
        identifiers and fail to merge records that came from providers
        using different conventions.
        """
        if self.isbn_10:
            self.isbn_10 = normalize_isbn(self.isbn_10) or self.isbn_10
        if self.isbn_13:
            self.isbn_13 = normalize_isbn(self.isbn_13) or self.isbn_13
        if self.isbn_10 and not self.isbn_13:
            self.isbn_13 = isbn10_to_13(self.isbn_10) or None
        elif self.isbn_13 and not self.isbn_10:
            self.isbn_10 = isbn13_to_10(self.isbn_13) or None
        return self

    def merge(self, other: "ExternalIds") -> "ExternalIds":
        """Field-wise merge — first-writer-wins semantics.

        ``self`` is treated as the higher-precedence source: any value
        it already holds is preserved, and ``other`` only fills in
        fields that ``self`` left empty. The same rule applies to
        ``extra``, so an ``extra`` key set by the higher-precedence
        source is never silently overwritten by a later (weaker)
        provider.
        """
        out = self.model_copy(deep=True)
        for name in type(self).model_fields:
            if name == "extra":
                continue
            cur = getattr(out, name)
            new = getattr(other, name)
            if cur in (None, "") and new not in (None, ""):
                setattr(out, name, new)
        merged_extra = dict(other.extra)   # weak source as the base...
        merged_extra.update(out.extra)     # ...overridden by the strong source
        out.extra = merged_extra
        return out

    def is_empty(self) -> bool:
        """True iff no known field is set and ``extra`` is empty."""
        return self == ExternalIds()

    @property
    def streams(self) -> List[Stream]:
        """Return all playable stream URLs as typed :class:`Stream` objects.

        Aggregates known streaming keys from ``extra``, constructing
        full URLs from raw IDs where needed (e.g.
        ``youtube_video_id`` → ``https://www.youtube.com/watch?v=<id>``).
        Artist / album *page* URLs are intentionally excluded — only
        directly playable content is listed.
        """
        results: List[Stream] = []
        for key, platform, kind, tmpl in _STREAM_MAP:
            val = self.extra.get(key)
            if not val:
                continue
            url = tmpl.format(id=val) if tmpl else val
            results.append(Stream(
                platform=platform,
                url=url,
                kind=kind,
                id=val if tmpl else None,
            ))
        return results

    def to_dict(self) -> Dict[str, str]:
        """Serialise to a plain ``Dict[str, str]`` suitable for the
        free-form ``external_ids`` field on Work / Release / Entity.

        Keys with a typed integer value are stringified. Empty / ``None``
        fields are omitted. A set field wins over the same key in ``extra``.
        """
        out: Dict[str, str] = {}
        for name in type(self).model_fields:
            if name == "extra":
                continue
            val = getattr(self, name)
            if val in (None, ""):
                continue
            out[name] = str(val)
        for key, val in self.extra.items():
            out.setdefault(key, val)
        return out

    @classmethod
    def from_dict(cls, data: Dict[str, str],
                  media_type: Optional[MediaType] = None) -> "ExternalIds":
        """Build an ``ExternalIds`` from a plain dict, routing unknown
        keys into ``extra``.

        A known key that names the ID of a typed field fills that field, if
        the field has no good value. It stays in ``extra`` only when the field
        holds another ID or takes none, so each ID is there once. ``media_type`` is
        the type of the work that holds the dict. Without it, the keys that
        can also name a person or a company fill nothing.
        """
        known = set(cls.model_fields) - {"extra"}
        kwargs: dict = {}
        extras: Dict[str, str] = {}
        for k, v in (data or {}).items():
            if k in known:
                kwargs[k] = v
            else:
                extras[k] = v
        for key, value in list(extras.items()):
            if key == ISBN:
                # A second ISBN can be another edition: do not pair the two.
                given = [normalize_isbn(str(kwargs[n])) for n in ("isbn_10", "isbn_13") if kwargs.get(n)]
                if given:
                    text = normalize_isbn(str(value or ""))
                    if text and (text in given or isbn10_to_13(text) in given):
                        del extras[key]
                    continue
            elif key == TMDB:
                if media_type not in _TMDB_FIELD:
                    continue
            elif key not in _SAME_ID or (media_type is None and key in _WORK_ONLY):
                continue
            if value in (None, ""):
                continue
            text = str(value)
            if key == ISBN:
                text = normalize_isbn(text)
                if not text:
                    _warn_bad_value(key, value)
                    continue
                name = "isbn_13" if len(text) == 13 else "isbn_10"
            else:
                name = _TMDB_FIELD[media_type] if key == TMDB else _SAME_ID[key]
            annotation = cls.model_fields[name].annotation
            if not _fits(annotation, text):
                _warn_bad_value(key, value)
                continue
            current = kwargs.get(name)
            if current in (None, ""):
                kwargs[name] = text
            elif not _fits(annotation, current):
                _warn_bad_value(name, current, f"replaced by {key}")
                kwargs[name] = text
            if str(kwargs[name]) == text:
                del extras[key]
        return cls(**kwargs, extra=extras)


# The dict-key vocabulary: the named constants and every typed field of
# `ExternalIds`, so the two cannot drift apart.
ALL_KNOWN_KEYS = tuple(dict.fromkeys(
    (*_NAMED_KEYS, *(name for name in ExternalIds.model_fields if name != "extra"))))
KNOWN_EXTERNAL_IDS: frozenset = frozenset(ALL_KNOWN_KEYS)
