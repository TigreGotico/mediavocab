"""Structure: the shape of a work in time.

One unit, a series of instalments, a stream without an end, or an ordered
collection. ``infer_structure`` derives it from the ``MediaType``. No ``Work`` or
``Release`` stores it.
"""
from __future__ import annotations

from enum import Enum
from typing import Dict

from mediavocab.taxonomy.media_type import MediaType


class Structure(str, Enum):
    """The shape of a work in time."""

    SINGLE     = "single"      # one self-contained work: a movie, a track, a book
    EPISODIC   = "episodic"    # a series of discrete instalments: tv series, podcast
    CONTINUOUS = "continuous"  # an unbounded live/looping stream: radio, live tv, ambient
    COLLECTION = "collection"  # an ordered set of works: a playlist
    UNKNOWN    = "unknown"


MEDIA_TYPE_TO_STRUCTURE: Dict[MediaType, Structure] = {
    MediaType.MOVIE:               Structure.SINGLE,
    MediaType.SHORT_FILM:          Structure.SINGLE,
    MediaType.MUSIC:               Structure.SINGLE,
    MediaType.MUSIC_VIDEO:         Structure.SINGLE,
    MediaType.AUDIOBOOK:           Structure.SINGLE,
    MediaType.BOOK:                Structure.SINGLE,
    MediaType.COMIC:               Structure.SINGLE,
    MediaType.GAME:                Structure.SINGLE,
    MediaType.INTERACTIVE_FICTION: Structure.SINGLE,
    MediaType.SOUND_EFFECT:        Structure.SINGLE,
    MediaType.EPISODIC_SERIES:     Structure.EPISODIC,
    MediaType.PODCAST:             Structure.EPISODIC,
    MediaType.AUDIO_DRAMA:         Structure.EPISODIC,
    MediaType.TV:                  Structure.CONTINUOUS,   # live channel
    MediaType.RADIO:               Structure.CONTINUOUS,
    MediaType.PROCEDURAL_AMBIENT:  Structure.CONTINUOUS,
    MediaType.PLAYLIST:            Structure.COLLECTION,
    # Pipeline sentinels never persist on a Work.
    MediaType.GENERIC:             Structure.UNKNOWN,
    MediaType.NOT_MEDIA:           Structure.UNKNOWN,
    MediaType.CONTROL:             Structure.UNKNOWN,
}


def infer_structure(media_type: MediaType) -> Structure:
    """The default structure of a ``MediaType``."""
    return MEDIA_TYPE_TO_STRUCTURE.get(media_type, Structure.UNKNOWN)
