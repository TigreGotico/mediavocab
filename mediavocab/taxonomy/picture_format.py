"""PictureFormat: colour, dimensions and resolution of a release.

No hash or comparison reads it. ``source_format`` names the carrier, such as
"Blu-ray" or "35mm".
"""
from enum import Enum


class PictureFormat(str, Enum):
    """How the picture of a release looks. ``None`` means unknown."""

    BLACK_AND_WHITE = "black_and_white"  # monochrome image
    SILENT          = "silent"           # no synchronised audio track
    COLORIZED       = "colorized"        # colour added to an originally B&W work
    COLOR           = "color"            # native colour
    TWO_D           = "2d"               # flat image
    THREE_D         = "3d"               # stereoscopic
    SD              = "sd"               # standard definition
    HD              = "hd"               # high definition
    FOUR_K          = "4k"               # ultra high definition
    WIDESCREEN      = "widescreen"       # wide aspect ratio
    IMAX            = "imax"             # IMAX presentation
    OTHER           = "other"
