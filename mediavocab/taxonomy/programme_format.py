"""ProgrammeFormat: the form of a programme, such as a documentary or a quiz.

A genre says what it is like. No hash reads this form or a genre.
"""
from enum import Enum


class ProgrammeFormat(str, Enum):
    """The form of a programme. No hash, ``compare`` or ``compare_signals`` reads it."""

    CONCERT = "concert"
    STAND_UP = "stand_up"
    TALK_SHOW = "talk_show"
    REALITY = "reality"
    NEWS = "news"
    SPORTS = "sports"
    QUIZ = "quiz"
    DOCUMENTARY = "documentary"
    OTHER = "other"
