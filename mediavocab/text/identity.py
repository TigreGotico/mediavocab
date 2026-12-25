"""The identity fields of ``Work`` and ``Signals`` (spec: §6).

``FIELDS`` says when two values of a field agree (``agree``) and which form of
a value ``work_hash`` and ``signal_hash`` read (``key``).
"""
from __future__ import annotations

import operator
import re
import unicodedata
from difflib import SequenceMatcher
from typing import Any, Callable, Dict, NamedTuple, Optional, Tuple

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

# No comparison reads this one. It goes in the next major version.
RUNTIME_TOLERANCE_S = RUNTIME_HASH_QUANTUM_S
# Without a medium on either side.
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


# One to ten count as numbers after a word such as "part": en, da, pt, es, fr,
# de, it, each as normalize() writes it.
_NUMBER_WORDS = {word: number for words in (
    "one two three four five six seven eight nine ten",
    "en to tre fire fem seks syv otte ni ti",
    "um dois tres quatro cinco seis sete oito nove dez",
    "uno dos tres cuatro cinco seis siete ocho nueve diez",
    "un deux trois quatre cinq six sept huit neuf dix",
    "eins zwei drei vier funf sechs sieben acht neun zehn",
    "uno due tre quattro cinque sei sette otto nove dieci",
) for number, word in enumerate(words.split(), 1)}
_NUMBER_WORDS.update({"uma": 1, "duas": 2, "una": 1, "une": 1, "ein": 1, "et": 1})
_COUNTED = frozenset(
    "part parts parte partie teil volume volumen vol band bind tome book livro libro "
    "livre buch bog chapter chapitre capitulo capitolo kapitel season temporada "
    "saison staffel stagione episode episodio act acto".split())

# An ASCII title with no digit, no free Roman letter and no number word at its
# end has no number that matters. These checks cost far less than normalize().
_MAY_NUMBER = re.compile(r"[0-9]|(?<![a-z])[ivxc]+(?![a-z])", re.IGNORECASE)
def _ends_in_word(title: str) -> bool:
    end = title.rstrip(" .,:;!?)]'\"")
    return end[max(end.rfind(" "), end.rfind("-")) + 1:].lower() in _NUMBER_WORDS


def _may_number(a: str, b: str) -> bool:
    return (not (a.isascii() and b.isascii())
            or bool(_MAY_NUMBER.search(a) or _MAY_NUMBER.search(b))
            or _ends_in_word(a) or _ends_in_word(b))


def _sequel(normalized: str) -> Tuple[str, Optional[int], bool]:
    """(the title before the number, the number, whether it is one letter)."""
    words = normalized.split()
    if len(words) > 1:
        last = words[-1]
        number = int(last) if _ARABIC.fullmatch(last) else _ROMAN.get(last)
        if not number and words[-2] in _COUNTED:
            number = _NUMBER_WORDS.get(last)
        if number:
            return " ".join(words[:-1]), number, len(last) == 1 and last.isalpha()
    return " ".join(words), None, False


def _sequels(a: str, b: str, na: str, nb: str) -> Optional[tuple]:
    """``_sequel`` of both normalized titles, or None when no number can tell the
    titles apart. "V" or "X" is also a word, so one letter counts only when the
    rest of the two titles is equal."""
    if not _may_number(a, b):
        return None
    x, y = _sequel(na), _sequel(nb)
    if (x[2] or y[2]) and x[0] != y[0]:
        return None
    return x, y


def _other_sequel(x: tuple, y: tuple) -> bool:
    """True when two titles end in different sequel numbers. A number on one
    side only differs when it is not 1 and the other title is the rest of the
    numbered one."""
    (rest_a, number_a, _), (rest_b, number_b, _) = x, y
    if number_a and number_b:
        return number_a != number_b
    if (number_a or number_b or 1) == 1:
        return False
    return rest_a.replace(" ", "") == rest_b.replace(" ", "")


def title_score(a: str, b: str) -> float:
    """title_ratio, and 0 for the title of another sequel."""
    if a == b:
        return 1.0
    pair = _sequels(a, b, normalize(a), normalize(b))
    return 0.0 if pair and _other_sequel(*pair) else title_ratio(a, b)


def _reaches(a: str, b: str) -> bool:
    """True when the SequenceMatcher ratio of two normalized titles is TITLE_MIN
    or more. The two upper bounds cost far less than the ratio."""
    matcher = SequenceMatcher(None, a, b)
    return (matcher.real_quick_ratio() >= TITLE_MIN and matcher.quick_ratio() >= TITLE_MIN
            and matcher.ratio() >= TITLE_MIN)


def _same_title(a: str, b: str) -> bool:
    na, nb = normalize(a), normalize(b)
    pair = _sequels(a, b, na, nb)
    if pair and _other_sequel(*pair):
        return False
    # The fuzzy ratio, then the token-sort ratio of title_ratio.
    if _reaches(na, nb) or _reaches(" ".join(sorted(na.split())), " ".join(sorted(nb.split()))):
        return True
    # "Area 51" is "Area51": equal without spaces and signs.
    if na.replace(" ", "") == nb.replace(" ", ""):
        return True
    # "Rocky II" is "Rocky 2".
    if not pair:
        return False
    (rest_a, number_a, _), (rest_b, number_b, _) = pair
    if number_a and number_b:
        return number_a == number_b and _reaches(rest_a, rest_b)
    # "Dune: Part One" is "Dune": no number is 1 only after a word such as "part".
    numbered, other = (rest_a, rest_b) if number_a else (rest_b, rest_a)
    before, _, word = numbered.rpartition(" ")
    return (number_a or number_b) == 1 and word in _COUNTED and _reaches(before, other)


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
    if medium in _FILMS:
        tolerance = max(a, b) / FILM_RUNTIME_SHARE
    elif medium is None or medium in PIPELINE_SENTINELS:
        tolerance = SIGNAL_RUNTIME_TOLERANCE_S
    else:
        tolerance = RUNTIME_HASH_QUANTUM_S[medium]
    # "not >": a NaN runtime is no conflict.
    return not abs(a - b) > tolerance


def _same_ignoring_case(a: str, b: str) -> bool:
    return a.lower() == b.lower()


class Rule(NamedTuple):
    key: Callable
    agree: Callable


# runtime_signals has another hash form than runtime.
FIELDS: Dict[str, Rule] = {
    "title":                 Rule(normalize, _same_title),
    "artist":                Rule(normalize, lambda a, b: fuzzy_ratio(a, b) >= ARTIST_MIN),
    "year":                  Rule(_text, lambda a, b: abs(int(a) - int(b)) <= YEAR_WINDOW),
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
    Absence is never a conflict (A2). The runtime rules also take the medium."""
    if a is None or b is None or a == "" or b == "":
        return False
    if a == b:
        return False
    return not FIELDS[rule].agree(a, b, *medium)
