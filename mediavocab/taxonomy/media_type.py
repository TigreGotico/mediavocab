"""MediaType: the medium of a work."""
from enum import Enum


class MediaType(str, Enum):
    """The medium of a work. It decides the fields, the catalogues and the tolerances
    of a comparison, and ``work_hash`` reads it. A genre is not a medium.

    ``GENERIC``, ``NOT_MEDIA`` and ``CONTROL`` are for queries. A ``Work`` rejects
    them.
    """

    MOVIE = "movie"
    SHORT_FILM = "short_film"
    EPISODIC_SERIES = "episodic_series"
    TV = "tv"
    MUSIC = "music"
    MUSIC_VIDEO = "music_video"
    PODCAST = "podcast"
    AUDIOBOOK = "audiobook"
    AUDIO_DRAMA = "audio_drama"
    RADIO = "radio"
    BOOK = "book"
    COMIC = "comic"
    GAME = "game"
    INTERACTIVE_FICTION = "interactive_fiction"
    SOUND_EFFECT = "sound_effect"
    PROCEDURAL_AMBIENT = "procedural_ambient"
    PLAYLIST = "playlist"

    # Pipeline sentinels — rejected at Work construction (T8)
    GENERIC = "generic"
    NOT_MEDIA = "not_media"
    CONTROL = "control"


PIPELINE_SENTINELS = frozenset({MediaType.GENERIC, MediaType.NOT_MEDIA, MediaType.CONTROL})
