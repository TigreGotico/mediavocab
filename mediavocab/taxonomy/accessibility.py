"""The kinds of accessibility file of a release."""
from enum import Enum


class AccessibilityKind(str, Enum):
    """The kind of an accessibility file.

    ``Signals.accessibility`` lists kinds to route a query. No hash or comparison
    reads them.
    """

    SUBTITLES = "subtitles"
    CAPTIONS = "captions"
    AUDIO_DESCRIPTION = "audio_description"
    SIGN_LANGUAGE = "sign_language"
    TRANSCRIPT = "transcript"
    LYRICS = "lyrics"
    DUBBED = "dubbed"
