"""ContentForm: is a work primary, or does it go with another work?

A trailer of a film is ``MediaType.MOVIE`` with ``ContentForm.TRAILER``. A
reaction to an episode is ``EPISODIC_SERIES`` with ``REACTION``.
"""
from enum import Enum


class ContentForm(str, Enum):
    """What a work is beside its medium, such as a trailer.

    ``work_hash`` reads it, because a trailer has the title, year and medium of its
    film.
    """

    PRIMARY       = "primary"        # the canonical work itself (default)
    TRAILER       = "trailer"        # promotional excerpt of a primary work
    TEASER        = "teaser"         # shorter / earlier promotional cut
    EXCERPT       = "excerpt"        # short clip extracted from a primary work
    BEHIND_SCENES = "behind_scenes"  # making-of, featurette, gag reel
    REACTION      = "reaction"       # commentary on another work
    SOCIAL_CLIP   = "social_clip"    # short-form, vertical, platform-native
    SUPPLEMENT    = "supplement"     # commentary tracks, audio descriptions, lyric videos
    OTHER         = "other"
