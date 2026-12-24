"""The identity fields of ``Work`` and ``Signals`` (spec: §6).

``FIELDS`` says when two values of a field agree (``agree``) and which form of
a value ``work_hash`` and ``signal_hash`` read (``key``).
"""
from __future__ import annotations

import operator
import re
import unicodedata
from typing import Any, Callable, Dict, List, NamedTuple, Optional, Tuple

from mediavocab.taxonomy import PIPELINE_SENTINELS, MediaType
from mediavocab.text._iso_data import COUNTRY_KEYS
from mediavocab.text.normalize import (
    fuzzy_ratio, normalise_language, normalize, token_sort_ratio,
)

TITLE_MIN = 0.92
ARTIST_MIN = 0.90
YEAR_WINDOW = 1

# Runtime quantum (spec: §6.2, A1(c)):
#   0            — include runtime at second precision
#   N > 0        — round to nearest multiple of N seconds before hashing
#   QUANTUM_SKIP — exclude runtime from the hash for this MediaType
QUANTUM_SKIP = -1

RUNTIME_HASH_QUANTUM_S: Dict[MediaType, int] = {
    MediaType.MOVIE:               120,
    MediaType.SHORT_FILM:            5,
    MediaType.EPISODIC_SERIES:      30,
    MediaType.TV:                    0,
    MediaType.MUSIC:                 3,
    MediaType.MUSIC_VIDEO:          30,
    MediaType.PODCAST:              60,
    MediaType.AUDIOBOOK:            60,
    MediaType.AUDIO_DRAMA:          60,
    MediaType.RADIO:                 0,
    MediaType.BOOK:                  0,
    MediaType.COMIC:                 0,
    MediaType.GAME:                  0,
    MediaType.INTERACTIVE_FICTION:   0,
    MediaType.SOUND_EFFECT:          0,
    MediaType.PROCEDURAL_AMBIENT:    0,
    MediaType.PLAYLIST:              QUANTUM_SKIP,
}

# No comparison reads these two. They go in the next major version.
RUNTIME_TOLERANCE_S = RUNTIME_HASH_QUANTUM_S
SIGNAL_RUNTIME_TOLERANCE_S = 5.0

# Catalogues disagree on the length of a film and of a series (spec: §6.5).
FILM_RUNTIME_SHARE = 10   # two films agree within 1/10 of the longer one
_FILMS = {MediaType.MOVIE, MediaType.SHORT_FILM}
_NO_RUNTIME_COMPARISON = {MediaType.EPISODIC_SERIES, MediaType.PLAYLIST}


def title_ratio(a: str, b: str) -> float:
    return max(fuzzy_ratio(a, b), token_sort_ratio(a, b))


# A sequel number ends a title: 1 to 999, or Roman up to XXXIX, or "C". A year
# has four digits, and "007" starts with a zero, so neither is one.
_ROMAN = {ten + unit: 10 * t + u
          for t, ten in enumerate(("", "x", "xx", "xxx"))
          for u, unit in enumerate(("", "i", "ii", "iii", "iv", "v", "vi", "vii", "viii", "ix"))}
del _ROMAN[""]
_ROMAN["c"] = 100
_ARABIC = re.compile(r"[1-9][0-9]{0,2}")
_YEAR_AT_END = re.compile(r"(.+) ((?:18|19|20)[0-9]{2})")


# An ASCII title with no digit and no free Roman letter ends in no number. The
# search costs far less than normalize().
_MAY_NUMBER = re.compile(r"[0-9]|(?<![a-z])[ivxc]+(?![a-z])", re.IGNORECASE)


def _may_number(a: str, b: str) -> bool:
    return not (a.isascii() and b.isascii()) or bool(_MAY_NUMBER.search(a) or _MAY_NUMBER.search(b))


def _sequel(title: str) -> Tuple[str, Optional[int], bool]:
    """(the title before the number, the number, whether it is one letter)."""
    words = normalize(title).split()
    if len(words) > 1:
        last = words[-1]
        number = int(last) if _ARABIC.fullmatch(last) else _ROMAN.get(last)
        if number:
            return " ".join(words[:-1]), number, len(last) == 1 and last.isalpha()
    return " ".join(words), None, False


def _other_number(a: str, b: str) -> bool:
    """True when two titles end in different sequel numbers, or are equal apart
    from the year at their end. No sequel number is the same as 1. "V" or "X" is
    also a word, so one letter counts only when the rest of the titles is equal."""
    if not _may_number(a, b):
        return False
    rest_a, number_a, letter_a = _sequel(a)
    rest_b, number_b, letter_b = _sequel(b)
    if (letter_a or letter_b) and rest_a != rest_b:
        return False
    if number_a or number_b:
        return (number_a or 1) != (number_b or 1)
    # "Annual 2009" and "Annual 2010"; the rest of each title is all of it here.
    year_a, year_b = _YEAR_AT_END.fullmatch(rest_a), _YEAR_AT_END.fullmatch(rest_b)
    return bool(year_a and year_b and year_a[1] == year_b[1] and year_a[2] != year_b[2])


# A title that ends in a numbered part: what stands before, the word, the number.
_NUMBERED = re.compile(
    r"(.*?[^\s,:;\u2013\u2014-])[\s,:;\u2013\u2014-]*(?<![^\W_])"
    r"(?:(volume|vol\.?|v\.|tome|band|n[º°]\.?|#)|(part|pt\.?))\s*([0-9]{1,3}|[ivxl]+)$",
    re.IGNORECASE)


def _numbered(title: str) -> Optional[Tuple[str, bool, int]]:
    """(what stands before, whether it counts parts and not volumes, number)."""
    found = _NUMBERED.match(title.rstrip())
    if not found:
        return None
    before, _, part, last = found.groups()
    number = int(last) if last.isdigit() else _ROMAN.get(last.lower())
    return None if number is None else (before, bool(part), number)


def _one_form(a: str, b: str) -> Tuple[str, str]:
    """When both titles end in one number of one kind, what stands before it:
    "Vol. 3" and "Volume 3" are one, "Part 3" and "Volume 3" are not."""
    x, y = _numbered(a), _numbered(b)
    return (x[0], y[0]) if x and y and x[1:] == y[1:] else (a, b)


def title_score(a: str, b: str) -> float:
    """title_ratio, and 0 for the title of another sequel or year."""
    return 0.0 if _other_number(a, b) else title_ratio(*_one_form(a, b))


_SUBTITLE_MARK = re.compile(r":\s| [-\u2013\u2014]\s")


# For a film or a series a subtitle more often names another work, and the
# creator does not tell the two apart.
_SUBTITLE_MEDIA = {MediaType.BOOK, MediaType.MUSIC}


def one_sided_subtitle(a: str, b: str, medium: Optional[MediaType]) -> bool:
    """True when one title of a book or a piece of music is the other with a
    subtitle: "Dune" and "Dune: Part One"."""
    if medium not in _SUBTITLE_MEDIA:
        return False
    heads_a, heads_b = _heads(a), _heads(b)
    return bool(heads_b and normalize(a) in heads_b or heads_a and normalize(b) in heads_a)


def _heads(title: str) -> set:
    """What stands before each subtitle mark of a title."""
    heads = {normalize(title[:mark.start()]) for mark in _SUBTITLE_MARK.finditer(title)}
    if heads:
        heads.discard(normalize(title))
    return heads


def _same_title(a: str, b: str, medium: Optional[MediaType] = None) -> bool:
    if _other_number(a, b) or one_sided_subtitle(a, b, medium):
        return False
    if title_ratio(a, b) >= TITLE_MIN:
        return True
    # "Taxi" is "Taxi 1", and "Rocky II" is "Rocky 2".
    if not _may_number(a, b):
        return False
    before = _one_form(a, b)
    if before != (a, b) and title_ratio(*before) >= TITLE_MIN:
        return True
    rest_a, number_a, letter_a = _sequel(a)
    rest_b, number_b, letter_b = _sequel(b)
    if (letter_a or letter_b) and rest_a != rest_b:
        return False
    return bool(number_a or number_b) and title_ratio(rest_a, rest_b) >= TITLE_MIN


def _stem(title: str) -> str:
    """The title without its sequel number or the year at its end."""
    rest, number, _ = _sequel(title)
    year = None if number else _YEAR_AT_END.fullmatch(rest)
    return year[1] if year else rest


def _characters(text: str, places: dict) -> int:
    """One bit for each character of a text and its count so far, so two texts
    share as many characters as their numbers share bits."""
    out = 0
    for char in set(text):
        # 128 bits for one character: no title repeats one more often.
        out |= ((1 << min(text.count(char), 128)) - 1) << places.setdefault(char, 128 * len(places))
    return out


def _may_reach(a: int, b: int) -> bool:
    # title_ratio is never above twice the shared characters over both lengths.
    return 2 * (a & b).bit_count() >= TITLE_MIN * (a.bit_count() + b.bit_count())


class _Known(NamedTuple):
    title: str
    text: str             # normalize(title)
    whole: int
    rest: int             # without a sequel number
    heads: set
    numbered: bool        # ends in a numbered volume or part


def _known(titles: List[str], medium: Optional[MediaType], places: dict) -> List[_Known]:
    out = []
    for title in titles:
        text = normalize(title)
        if text:
            whole = _characters(text, places)
            rest = _characters(_sequel(title)[0], places) if _MAY_NUMBER.search(text) else whole
            heads = _heads(title) if medium in _SUBTITLE_MEDIA else set()
            out.append(_Known(title, text, whole, rest, heads, bool(_numbered(title))))
    return out


def any_title_agrees(ours: List[str], theirs: List[str], medium: Optional[MediaType],
                     vouched: bool) -> bool:
    """True when a known title of one side agrees with one of the other. The
    first title of each list is the main one: when those two are two numbers of
    one title, no other title joins them. With ``vouched`` (year and creator
    agree) a subtitle on one side is no difference."""
    a, b = ours[0], theirs[0]
    if _other_number(a, b) and title_ratio(_stem(a), _stem(b)) >= TITLE_MIN:
        return False
    places: dict = {}
    others = _known(theirs, medium, places)
    for x in _known(ours, medium, places):
        for y in others:
            # The shared characters rule out most pairs before the costly ratio.
            if ((x.numbered and y.numbered
                 or _may_reach(x.whole, y.whole)
                 or (x.rest, y.rest) != (x.whole, y.whole) and _may_reach(x.rest, y.rest))
                    and _same_title(x.title, y.title, medium)):
                return True
            if vouched and (x.text in y.heads or y.text in x.heads):
                return True
    return False


def _text(value: Any) -> str:
    return "" if value is None else str(value)


def _enum_value(value: Any) -> str:
    return value.value if value else ""


def _language_key(value: Optional[str]) -> str:
    """ISO 639-1 for a known code or name, and the lower-case text for all other
    values (a regional tag such as "pt-BR")."""
    try:
        return normalise_language(value)
    except ValueError:
        return value.lower()


def _country_key(value: Optional[str]) -> str:
    """ISO 3166-1 alpha-2 for a known code or name, and the upper-case text for
    all other values (a former country)."""
    value = value or ""
    key = unicodedata.normalize("NFC", value.strip().lower())
    return COUNTRY_KEYS.get(key) or value.upper()


def _runtime_key(runtime: Optional[float], media_type: MediaType) -> str:
    quantum = RUNTIME_HASH_QUANTUM_S.get(media_type, 0)
    if runtime is None or quantum == QUANTUM_SKIP:
        return ""
    if quantum == 0:
        return f"{float(runtime):.3f}"
    return str(int(round(float(runtime) / quantum) * quantum))


def _runtime_agrees(a: float, b: float, medium: Optional[MediaType]) -> bool:
    a, b = float(a), float(b)
    if medium in _NO_RUNTIME_COMPARISON:
        return True
    if medium is None or medium in PIPELINE_SENTINELS or medium in _FILMS:
        tolerance = max(a, b) / FILM_RUNTIME_SHARE
    else:
        tolerance = RUNTIME_HASH_QUANTUM_S[medium]
    # "not >": a NaN runtime is no conflict.
    return not abs(a - b) > tolerance


# What stands between two names of one artist field: "A & B", "A feat. B".
_BETWEEN_NAMES = re.compile(r"[,;&+]|\b(?:and|feat|featuring|ft)\b\.?", re.IGNORECASE)


def _names(artist: str) -> set:
    return {name.removeprefix("the ") for name in map(normalize, _BETWEEN_NAMES.split(artist)) if name}


def _same_artist(a: str, b: str) -> bool:
    """One side can name fewer of the artists than the other, each name whole.
    A name that is only a part of a name ("Prince" in "Prince Royce") differs."""
    names_a, names_b = _names(a), _names(b)
    if names_a and names_b and (names_a <= names_b or names_b <= names_a):
        return True
    whole_a, whole_b = normalize(a), normalize(b)
    if whole_a != whole_b and (f" {whole_a} " in f" {whole_b} " or f" {whole_b} " in f" {whole_a} "):
        return False
    return fuzzy_ratio(a, b) >= ARTIST_MIN


def _same_year(a: int, b: int, medium: Optional[MediaType] = None) -> bool:
    # A book has one year for each edition, so the year does not tell two works apart.
    return medium == MediaType.BOOK or abs(int(a) - int(b)) <= YEAR_WINDOW


def _same_ignoring_case(a: str, b: str) -> bool:
    return a.lower() == b.lower()


class Rule(NamedTuple):
    key: Callable
    agree: Callable


# runtime_signals has another hash form than runtime.
FIELDS: Dict[str, Rule] = {
    "title":                 Rule(normalize, _same_title),
    "artist":                Rule(normalize, _same_artist),
    "year":                  Rule(_text, _same_year),
    "media_type":            Rule(_enum_value, operator.eq),
    "content_form":          Rule(_enum_value, operator.eq),
    "variant_kind":          Rule(_enum_value, operator.eq),
    "country":               Rule(_country_key, lambda a, b: _country_key(a) == _country_key(b)),
    "language":              Rule(_language_key, lambda a, b: _language_key(a) == _language_key(b)),
    "runtime":               Rule(_runtime_key, _runtime_agrees),
    "runtime_signals":       Rule(lambda v: "" if v is None else f"{round(v):d}", _runtime_agrees),
    "season":                Rule(_text, operator.eq),
    "episode":               Rule(_text, operator.eq),
    "series_title":          Rule(normalize, _same_title),
    "edition":               Rule(normalize, _same_ignoring_case),
    "source_format":         Rule(normalize, _same_ignoring_case),
    "fanedit_subtype":       Rule(lambda v: (v or "").lower(), _same_ignoring_case),
}


def disagree(rule: str, a: Any, b: Any, *medium: Optional[MediaType]) -> bool:
    """True when both values are set and ``FIELDS[rule]`` does not let them agree.
    Absence is never a conflict (A2). The title, year and runtime rules take the medium."""
    if a is None or b is None or a == "" or b == "":
        return False
    if a == b:
        return False
    return not FIELDS[rule].agree(a, b, *medium)
