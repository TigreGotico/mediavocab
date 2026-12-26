"""The variants of a work and the packaging of a release."""
from enum import Enum


class VariantKind(str, Enum):
    """The kind of a changed version of a work. ``None`` is the usual version.

    ``work_hash`` reads it: each cut is its own work.
    """

    # Cuts — official or fan, treated uniformly
    THEATRICAL = "theatrical"
    DIRECTORS = "directors"
    EXTENDED = "extended"
    FANEDIT = "fanedit"

    # Cross-MediaType structural transformations
    TV_TO_MOVIE = "tv_to_movie"
    MOVIE_TO_TV = "movie_to_tv"

    # Restoration / technical enhancement
    PRESERVATION = "preservation"
    COLORIZED = "colorized"
    REMASTERED = "remastered"
    UPSCALED = "upscaled"

    # Derived aggregations
    COMPILATION = "compilation"

    OTHER = "other"


class ReleasePackaging(str, Enum):
    """The packaging of a release, such as deluxe or box set. ``None`` is unmarked.
    ``release_hash`` does not read it.
    """

    DELUXE = "deluxe"
    REISSUE = "reissue"
    REGIONAL = "regional"
    BOOTLEG = "bootleg"
    BOX_SET = "box_set"
    PROMO = "promo"
    OTHER = "other"
