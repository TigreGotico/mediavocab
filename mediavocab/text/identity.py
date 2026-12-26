"""The identity fields of ``Work`` and ``Signals``.

``FIELDS`` says when two values of a field agree (``agree``) and which form of
a value ``work_hash`` and ``signal_hash`` read (``key``).
"""
from __future__ import annotations

import operator
import re
import unicodedata
from functools import lru_cache
from itertools import islice
from typing import Any, Callable, Dict, List, NamedTuple, Optional, Tuple

from mediavocab.locale import voc_all
from mediavocab.taxonomy import MEDIA_TYPE_TO_STRUCTURE, PIPELINE_SENTINELS, MediaType, Structure
from mediavocab.text._iso_data import COUNTRY_KEYS
from mediavocab.text.iso import _MORE_COUNTRIES
from mediavocab.text.normalize import (
    _drop_credits, fuzzy_ratio, normalise_edition, normalise_language, normalize, ordered_matcher, token_sort_ratio,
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
_YEAR_AT_END = re.compile(r"(.+) ((?:18|19|20)[0-9]{2})")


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
_ORDINALS = {word: number for words in (
    "first second third fourth fifth sixth seventh eighth ninth tenth",
    "premier deuxieme troisieme quatrieme cinquieme",
    "premiere seconde",
    "primera segunda tercera cuarta quinta",
    "primero segundo tercero cuarto quinto",
    "primeira segunda terceira quarta quinta",
    "prima seconda terza quarta quinta",
    "primo secondo terzo quarto quinto",
    "erster zweiter dritter vierter",
    "erste zweite dritte vierte",
    "første anden tredje fjerde",
) for number, word in enumerate(words.split(), 1)}
_ORDINALS["second"] = 2
# "13th" says a number wherever it stands; "2e" and "2a" only beside "part".
_ENGLISH_ORDINAL = re.compile(r"([0-9]{1,3})(?:st|nd|rd|th)")
# "2eme", "2nd" and "2a" (from "2\u00aa").
_DIGIT_ORDINAL = re.compile(r"([0-9]{1,2})(?:st|nd|rd|th|e|er|ere|eme|de|a|o)")
# Tags of the picture at the end of a title; "5 1" and "7 1" are tags of the sound.
_TAGS = frozenset("hd uhd 4k 3d 720p 1080p 2160p".split())
_COUNTED = frozenset(
    "part parts parte partie teil volume volumen vol band bind tome book livro libro "
    "livre buch bog chapter chapitre capitulo capitolo kapitel season temporada "
    "saison staffel stagione episode episodio act acto atto".split())

# An ASCII title with no digit, no free Roman letter and no number word at its
# end has no number that matters. These checks cost far less than normalize().
_MAY_NUMBER = re.compile(r"[0-9]|(?<![a-z])[ivxc]+(?![a-z])", re.IGNORECASE)
def _ends_in_word(title: str) -> bool:
    """True when a number word or an ordinal is one of the last two words."""
    words = title.rstrip(" .,:;!?)]'\"").replace("-", " ").rsplit(None, 2)
    return any(word.lower() in _NUMBER_WORDS or word.lower() in _ORDINALS for word in words[-2:])


def _may_number(a: str, b: str) -> bool:
    return (not (a.isascii() and b.isascii())
            or bool(_MAY_NUMBER.search(a) or _MAY_NUMBER.search(b))
            or _ends_in_word(a) or _ends_in_word(b))


def _ordinal(word: str) -> Optional[int]:
    found = _DIGIT_ORDINAL.fullmatch(word)
    return int(found[1]) if found else _ORDINALS.get(word)


def _number_at(words: List[str], i: int) -> Optional[int]:
    word = words[i]
    if _ARABIC.fullmatch(word):
        return int(word)
    found = _ENGLISH_ORDINAL.fullmatch(word)
    if found:
        return int(found[1])
    if i and words[i - 1] in _COUNTED:
        if word == "0":
            return 0
        return _NUMBER_WORDS.get(word) or _ROMAN.get(word) or _ordinal(word)
    # One letter is a word: "I", "C".
    return _ROMAN.get(word) if len(word) > 1 else None


def _untagged(normalized: str) -> List[str]:
    words = normalized.split()
    while words:
        if words[-1] in _TAGS:
            del words[-1]
        elif words[-1] == "1" and words[-2:-1] in (["5"], ["7"]):
            del words[-2:]
        else:
            break
    return words


def _other_inner_number(na: str, nb: str) -> bool:
    """True when two normalized titles are equal apart from one number at the
    same place: "Iron Man 2 HD" and "Iron Man 3 HD"."""
    if na == nb:
        return False
    x, y = _untagged(na), _untagged(nb)
    if len(x) != len(y):
        return False
    differ = [i for i, (p, q) in enumerate(zip(x, y)) if p != q]
    if len(differ) != 1:
        return False
    first, second = _number_at(x, differ[0]), _number_at(y, differ[0])
    return first is not None and second is not None and first != second


def _same_inner_number(na: str, nb: str) -> bool:
    """True when two normalized titles differ in one word only, not the first,
    which is a number in digits on one side and the same Roman number, up to
    XXXIX, on the other. "C" is a word, as in "Plan C"."""
    x, y = na.split(), nb.split()
    if len(x) != len(y) or x[:1] != y[:1]:
        return False
    differ = [(p, q) for p, q in zip(x, y) if p != q]
    if len(differ) != 1:
        return False
    digits, roman = sorted(differ[0])
    return roman != "c" and bool(_ARABIC.fullmatch(digits)) and _ROMAN.get(roman) == int(digits)


def _sequel(normalized: str) -> Tuple[str, Optional[int], bool]:
    """(the title before the number, the number, whether it is one letter)."""
    words = normalized.split()
    if len(words) > 1:
        last = words[-1]
        # "Segunda Parte" is "Parte 2".
        if last in _COUNTED:
            number = _ordinal(words[-2])
            if number:
                return " ".join(words[:-2] + [last]), number, False
        number = int(last) if _ARABIC.fullmatch(last) else _ROMAN.get(last)
        counted = words[-2] in _COUNTED
        if number is None and counted:
            number = 0 if last == "0" else _NUMBER_WORDS.get(last) or _ordinal(last)
        if number is not None:
            # After "part" a single letter is no word.
            return " ".join(words[:-1]), number, len(last) == 1 and last.isalpha() and not counted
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


def _other_number(x: tuple, y: tuple) -> bool:
    """True when two titles end in different sequel numbers, or are equal apart
    from the year at their end. A number on one side only differs when it is not
    1 and the other title is the rest of the numbered one."""
    (rest_a, number_a, _), (rest_b, number_b, _) = x, y
    if number_a is not None and number_b is not None:
        return number_a != number_b
    if number_a is not None or number_b is not None:
        only = number_b if number_a is None else number_a
        return only != 1 and rest_a.replace(" ", "") == rest_b.replace(" ", "")
    # "Annual 2009" and "Annual 2010"; the rest of each title is all of it here.
    year_a, year_b = _YEAR_AT_END.fullmatch(rest_a), _YEAR_AT_END.fullmatch(rest_b)
    return bool(year_a and year_b and year_a[1] == year_b[1] and year_a[2] != year_b[2])


_VOLUME_MARK = r"volume|volumen|vol\.?|v\.|tome|band|n[º°]\.?|#"
_PART_MARK = r"part|parte|partie|teil|pt\.?"
# A title that ends in a numbered part: what stands before, the word, the number.
_NUMBERED = re.compile(
    r"(.*?[^\s,:;\u2013\u2014-])[\s,:;\u2013\u2014-]*(?<![^\W_])"
    rf"(?:({_VOLUME_MARK})|({_PART_MARK}))"
    r"\s*([0-9]{1,3}|[^\W\d_]+)$",
    re.IGNORECASE)
# The same mark and number in brackets, with no number in a later bracket.
_BRACKETED_NUMBER = re.compile(
    rf"(?<!\s)\s*[(\[]\s*((?:{_VOLUME_MARK}|{_PART_MARK})\s*(?:[0-9]{{1,3}}|[^\W\d_]+))\s*[)\]]"
    r"(?:\s*[(\[][^()\[\]0-9]*[)\]])*$",
    re.IGNORECASE)


def _numbered(title: str) -> Optional[Tuple[str, bool, int]]:
    """(what stands before, whether it counts parts and not volumes, number)."""
    end = title.rstrip()
    if not end:
        return None
    if end[-1] in ")]":
        end = _BRACKETED_NUMBER.sub(r" \1", end)
    # The expression is costly, so ask first whether the title can end in a number.
    word = end.rsplit(None, 1)[-1].rsplit(".", 1)[-1].lower()
    if not (end[-1].isdecimal() or word in _ROMAN or word in _NUMBER_WORDS or word in _ORDINALS or word == "zero"
            or not word.isascii()):
        return None
    found = _NUMBERED.match(end)
    if not found:
        return None
    before, _, part, last = found.groups()
    if last.isdecimal():
        return before, bool(part), int(last)
    word = normalize(last)
    number = 0 if word == "zero" else _ROMAN.get(word) or _NUMBER_WORDS.get(word) or _ORDINALS.get(word)
    return None if number is None else (before, bool(part), number)


def _one_form(a: str, b: str) -> Tuple[str, str]:
    """When both titles end in a number of one kind, one form of each: what
    stands before an equal number, so "Vol. 3" and "(Volume 03)" are one, else
    the title with a plain mark and number. "Part 3" and "Volume 3" are not one."""
    x = _numbered(a)
    y = _numbered(b) if x else None
    if not y or x[1] != y[1]:
        return a, b
    if x[2] == y[2]:
        return x[0], y[0]
    mark = "Part" if x[1] else "Vol"
    return f"{x[0]} {mark} {x[2]}", f"{y[0]} {mark} {y[2]}"


def _numbers_differ(a: str, b: str, na: str, nb: str) -> Tuple[bool, Optional[tuple]]:
    """(the numbers of two titles tell them apart, their ``_sequels``)."""
    pair = _sequels(a, b, na, nb)
    return bool(pair and _other_number(*pair)) or _other_inner_number(na, nb), pair


def title_score(a: str, b: str) -> float:
    """title_ratio, and 0 for the title of another sequel or year."""
    if a == b:
        return 1.0
    a, b = _one_form(a, b)
    return 0.0 if _numbers_differ(a, b, normalize(a), normalize(b))[0] else title_ratio(a, b)


_FIRST = operator.itemgetter(0)
# The other titles of each side whose ratio best_ratio reads.
_RATIO_OTHERS = 5
_MARKS_READ = 8
_SUBTITLE_MARK = re.compile(r":\s| [-\u2013\u2014]\s")
# What follows a mark and names no other work: a kind of release or of binding.
_FORMAT_TAIL = re.compile(
    r"a novel|a memoir|ep|single|tb|(?:(?:19|20)\d\d )?remaster(?:ed)?(?: (?:19|20)\d\d)?")


def shared_medium(a: Optional[MediaType], b: Optional[MediaType]) -> Optional[MediaType]:
    """The medium that a pair of records is compared by. None when the two name
    different media, so that the order of the records does not matter."""
    a = None if a in PIPELINE_SENTINELS else a
    b = None if b in PIPELINE_SENTINELS else b
    return None if a and b and a != b else a or b


def one_sided_subtitle(a: str, b: str, medium: Optional[MediaType]) -> bool:
    """True when one title of a book is the other with a subtitle: "Dune" and
    "Dune: Part One". In other media the tail more often names a version, a
    movement or another work, which the creator does not tell apart."""
    if medium != MediaType.BOOK:
        return False
    heads_a, heads_b = _heads(a), _heads(b)
    return bool(heads_b and normalize(a) in heads_b or heads_a and normalize(b) in heads_a)


def _heads(title: str) -> set:
    """What stands before each subtitle mark of a title."""
    # Each mark costs a pass over the title, so only the first ones count.
    heads = {normalize(title[:mark.start()]) for mark in islice(_SUBTITLE_MARK.finditer(title), _MARKS_READ)
             if not _FORMAT_TAIL.fullmatch(normalize(title[mark.end():]))}
    if heads:
        heads.discard(normalize(title))
    return heads


# The expressions for the end of a title start at the start of a run of spaces
# only. A try from each place in a run takes a time that grows as the cube of
# the length of the run.
_TAIL = re.compile(r"(?<!\s)\s*(?:[(\[]([^()\[\]]*)[)\]]|\s[-\u2013\u2014]\s([^()\[\]]*?))\s*$")


def _alternation(name: str) -> str:
    return "|".join(map(re.escape, sorted(voc_all(name), key=len, reverse=True)))


_MONTH = (r"(?:january|february|march|april|may|june|july|august|september|october|november|december"
          r"|jan|feb|mar|apr|jun|jul|aug|sept?|oct|nov|dec)\b\.?")
_DAY = r"\d{1,2}(?:st|nd|rd|th)?"
# A month, a date or a year, and nothing after it.
_DATE = (rf"(?:(?:{_DAY}\s+)?{_MONTH}(?:\s+{_DAY}\b,?)?(?:\s*(?:18|19|20)\d\d)?"
         r"|(?:18|19|20)\d\d|\d{1,4}[./-]\d{1,2}[./-]\d{1,4})")


@lru_cache(maxsize=None)
def _version_patterns() -> Tuple[Tuple[re.Pattern, re.Pattern], ...]:
    """(the mark in a bracket or tail, the word in an edition) for live and remix."""
    live, start = _alternation("version_live"), _alternation("version_live_start")
    remix = _alternation("version_remix")
    patterns = (
        # A year or a place after "live" at the start; "live" alone or at the end.
        (rf"^(?:{start})\s+\S|^(?:{live})(?:$|\s+\d|,\s*{_DATE}$)|\b(?:{live})$", live),
        (rf"^(?:{remix})\b|\b(?:{remix})$", remix))
    return tuple((re.compile(mark, re.IGNORECASE), re.compile(rf"\b(?:{word})\b", re.IGNORECASE))
                 for mark, word in patterns)


def is_version_mark(text: str) -> bool:
    """True when the text of a bracket or tail marks a live or remix version."""
    return any(mark.search(text) for mark, _ in _version_patterns())


@lru_cache(maxsize=None)
def version_word() -> re.Pattern:
    """A word that a version mark can hold. Most titles hold none."""
    words = "|".join(map(_alternation, ("version_live", "version_live_start", "version_remix")))
    # The look-ahead at the first letters makes the search several times faster.
    first = "".join(sorted({word[0] for word in words.split("|")}))
    return re.compile(rf"\b(?=[{first}])(?:{words})\b", re.IGNORECASE)


# "Where We Live" and "Long Live" are phrases: the last word marks nothing.
_PHRASE_LIVE = re.compile(r"\b(?:i|we|they|to|long) live$", re.IGNORECASE)


@lru_cache(maxsize=None)
def _numbered_one_live() -> re.Pattern:
    """"Part I Live", where "I" is a number. In "The Part I Live" it is not."""
    words = "|".join(sorted(_COUNTED | {"pt", "disc", "disk", "cd", "set", "side", "show", "day", "night"}))
    return re.compile(rf"(?<!\bthe )(?<!\bevery )(?<!\bthis )\b(?:{words})\.? i live$", re.IGNORECASE)


def _is_phrase(tail: str) -> bool:
    return bool(_PHRASE_LIVE.search(tail)) and not _numbered_one_live().search(tail)


def _tails(title: str) -> List[str]:
    """The brackets and " - " tails at the end of a title, the last one first."""
    tails = []
    # The expression is costly, so ask first whether the title can have a tail.
    if title.rstrip()[-1:] not in (")", "]") and not ("-" in title or "–" in title or "—" in title):
        return tails
    # Each tail costs a pass over the title, so only the last ones count.
    while len(tails) < _MARKS_READ and (found := _TAIL.search(title)):
        tails.append((found[1] if found[1] is not None else found[2]).strip())
        title = title[:found.start()]
    return tails


_BRACKET = re.compile(r"[(\[]\s*([^()\[\]]*?)\s*[)\]]")
_BRACKET_YEAR = re.compile(r"(?:18|19|20)[0-9]{2}")
# The codes under which one show title is really used twice; "(DE)" often names a dub and "(NO)" or "(PM)" a word.
# "(U.S.)", "(U.S.A.)" and "(U.K.)" are read too, as country names.
_BRACKET_CODES = {"US": "US", "USA": "US", "UK": "GB", "GB": "GB", "AU": "AU", "NZ": "NZ", "CA": "CA"}


_SERIES = frozenset(m for m, s in MEDIA_TYPE_TO_STRUCTURE.items() if s is Structure.EPISODIC)


def _bracketed(name: str) -> Tuple[set, set]:
    """The years and the country codes that stand alone in the brackets of a name."""
    years, countries = set(), set()
    for text in _BRACKET.findall(name):
        if _BRACKET_YEAR.fullmatch(text):
            years.add(int(text))
            continue
        code = _BRACKET_CODES.get(text)
        key = text.lower()
        # Any other country is read by its name in full. "(Reunion)" is an episode word far more often than the island.
        if not code and (len(text) > 3 or not text.isascii()) and key not in ("reunion", "réunion"):
            code = COUNTRY_KEYS.get(key) or _MORE_COUNTRIES.get(key)
        if code:
            countries.add(code)
    return years, countries


def _near(ours: set, theirs: set) -> bool:
    return any(abs(x - y) <= YEAR_WINDOW for x in ours for y in theirs)


def _two_brackets(a: str, b: str, countries: bool, year_a: Optional[int] = None,
                  year_b: Optional[int] = None, years: bool = True) -> bool:
    """True when the brackets of two names hold different years or, where
    ``countries`` count, different countries. Years within ``YEAR_WINDOW`` are one,
    also against the year of the other record, and records whose years agree are one."""
    if not ("(" in a or "[" in a) or not ("(" in b or "[" in b):
        return False
    (years_a, countries_a), (years_b, countries_b) = _bracketed(a), _bracketed(b)
    if countries and countries_a and countries_b and not countries_a & countries_b:
        return True
    if not (years and years_a and years_b) or _near(years_a, years_b):
        return False
    if year_a and year_b and abs(year_a - year_b) <= YEAR_WINDOW:
        return False
    return not (year_a and _near({year_a}, years_b) or year_b and _near({year_b}, years_a))


def _same_series(a: str, b: str) -> bool:
    return not _two_brackets(a, b, True) and _same_title(a, b)


def _credited_part(title: str) -> Optional[Tuple[str, bool, int]]:
    """``_numbered`` of a title, past the brackets and tails that follow the number."""
    for _ in range(_MARKS_READ):
        number = _numbered(title)
        if number or not (found := _TAIL.search(title)):
            return number
        title = title[:found.start()]
    return None


def _two_credited_parts(a: str, b: str) -> bool:
    """True when two titles with a guest credit end in two numbers of a part or a
    volume. ``normalize`` drops a number that stands behind the credit."""
    if all(_drop_credits(low) == low for low in (a.lower(), b.lower())):
        return False
    x, y = _credited_part(a), _credited_part(b)
    return bool(x and y) and x[1] == y[1] and x[2] != y[2]


def other_version(a: Any, b: Any, medium_a: Optional[MediaType], medium_b: Optional[MediaType]) -> bool:
    """True when two titles name two things that the title rule alone joins: two
    parts behind a guest credit, brackets with two years, or with two countries for two series, or, for a piece
    of music, a live or remix mark on one side that the edition of the other does
    not say. A country in the title of another medium is the region of a release."""
    if not a.title or not b.title:
        return False
    if _two_credited_parts(a.title, b.title):
        return True
    medium = shared_medium(medium_a, medium_b)
    # The editions of one book each have their own year.
    if _two_brackets(a.title, b.title, medium_a in _SERIES and medium_b in _SERIES, a.year, b.year,
                     years=medium is not MediaType.BOOK):
        return True
    if medium is not MediaType.MUSIC:
        return False
    tails_a, tails_b = _tails(a.title), _tails(b.title)
    if not (tails_a or tails_b):
        return False
    for place, (mark, word) in enumerate(_version_patterns()):
        # The first mark is "live", which a phrase does not say.
        in_a, in_b = (any(mark.search(t) and (place or not _is_phrase(t)) for t in tails)
                      for tails in (tails_a, tails_b))
        if in_a != in_b and not word.search((b if in_a else a).edition or ""):
            return True
    return False


# "(1)", ", Part II" or "(Part Two)" at the end of an episode title.
_PART_AT_END = re.compile(
    r"(?:(?<!\s)\s*[(\[]\s*([1-9])\s*[)\]]"
    r"|(?<![\s,:\u2013\u2014-])[\s,:\u2013\u2014-]*(?:[(\[]\s*)?\b(?:part|pt|parte|partie|teil)\b\.?\s*([^\W_]+)"
    r"(?:\s*[)\]])?)\s*$",
    re.IGNORECASE)


@lru_cache(maxsize=None)
def _wrapper() -> re.Pattern:
    """A number before the title of an episode: 'Chapter 3 "X"', "Episode 5: X"."""
    words = f'{_alternation("episode_keywords")}|{_alternation("episode_chapter")}'
    return re.compile(rf"^(?:{words})\s*([^\W_]+)(?:\s*[:.\u2013\u2014-]\s*|\s+(?=[\"\u201c\u00ab]))(\S.*)$",
                      re.IGNORECASE)


def _number(word: str) -> Optional[int]:
    word = word.lower()
    return int(word) if _ARABIC.fullmatch(word) else _ROMAN.get(word) or _NUMBER_WORDS.get(word)


def _unwrapped(title: str, episode: Optional[int]) -> str:
    """The title without a number in front of it that is the number of the episode."""
    found = _wrapper().match(title) if episode is not None else None
    if found and _number(found[1]) == episode:
        return found[2].strip("\"'\u201c\u201d\u00ab\u00bb")
    return title


def _part(title: str) -> Optional[Tuple[str, int]]:
    """(what stands before, the number of the part)."""
    # The expression is costly, so ask first whether the title can name a part.
    low = title.lower()
    if low.rstrip()[-1:] not in (")", "]") and not ("art" in low or "pt" in low or "teil" in low):
        return None
    found = _PART_AT_END.search(title)
    if not found or not found.start():
        return None
    number = _number(found[1] or found[2])
    return (title[:found.start()], number) if number else None


_ENGLISH_NUMBERS = {word: number for number, word in enumerate(
    "one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen "
    "seventeen eighteen nineteen".split(), 1)}
_ENGLISH_TENS = {word: 10 * number for number, word in enumerate(
    "twenty thirty forty fifty sixty seventy eighty ninety".split(), 2)}
_DIGIT = re.compile(r"[0-9]")
_A_NOVEL = re.compile(r"(?<!\s)\s*[:,]\s*a novel\s*$", re.IGNORECASE)


@lru_cache(maxsize=None)
def _conjunction() -> re.Pattern:
    return re.compile(rf"\b(?:{_alternation('conjunction')})\b", re.IGNORECASE)


def _episode_forms(x: str, y: str, a: Any, b: Any) -> Tuple[str, str]:
    """Without the number of the episode in front, and with one spelling of the
    number of a part."""
    x, y = _unwrapped(x, a.episode), _unwrapped(y, b.episode)
    part_x, part_y = _part(x), _part(y)
    if not (part_x and part_y):
        return x, y
    if part_x[1] == part_y[1]:
        return part_x[0], part_y[0]
    return f"{part_x[0]} Part {part_x[1]}", f"{part_y[0]} Part {part_y[1]}"


def _in_digits(title: str) -> List[str]:
    """The words of the title, each English number word as digits."""
    words, tens = [], False
    for word in normalize(title).split():
        number = _ENGLISH_NUMBERS.get(word)
        if tens and number and number < 10:
            words[-1] = str(int(words[-1]) + number)
        else:
            words.append(str(_ENGLISH_TENS.get(word) or number or word))
        tens = word in _ENGLISH_TENS
    return words


def _same_numbers(x: str, y: str) -> bool:
    """True when two titles of two words or more differ only in how they write
    numbers: "Three Kings" and "3 Kings", but not "Seven" and "7"."""
    # First, because normalize() drops a bracket that holds a volume number.
    x, y = _one_form(x, y)
    a = _in_digits(x)
    return len(a) >= 2 and a == _in_digits(y)


def compared_titles(a: Any, b: Any, medium: Optional[MediaType]) -> Tuple[str, str]:
    """The titles of two records as they are compared. Only comparisons read
    this form; no hash does."""
    x, y = a.title, b.title
    if not x or not y or x == y:
        return x, y
    if medium is MediaType.EPISODIC_SERIES or a.episode is not None or b.episode is not None:
        x, y = _episode_forms(x, y, a, b)
    if medium is MediaType.BOOK:
        x, y = _A_NOVEL.sub("", x) or x, _A_NOVEL.sub("", y) or y
    # "&" is "and" when the other title writes the word.
    if "&" in x and "&" not in y and _conjunction().search(y):
        x = x.replace("&", f" {_conjunction().search(y)[0]} ")
    elif "&" in y and "&" not in x and _conjunction().search(x):
        y = y.replace("&", f" {_conjunction().search(x)[0]} ")
    if x != y and (_DIGIT.search(x) or _DIGIT.search(y)) and _same_numbers(x, y):
        return x, x
    return x, y


def _reaches(a: str, b: str, floor: float = TITLE_MIN) -> bool:
    """True when the SequenceMatcher ratio of two normalized texts is ``floor``
    or more. The two upper bounds cost far less than the ratio."""
    matcher = ordered_matcher(a, b)
    return (matcher.real_quick_ratio() >= floor and matcher.quick_ratio() >= floor
            and matcher.ratio() >= floor)


def _same_title(a: str, b: str, medium: Optional[MediaType] = None) -> bool:
    a, b = _one_form(a, b)
    na, nb = normalize(a), normalize(b)
    if na == nb or _same_inner_number(na, nb):
        return True
    differ, pair = _numbers_differ(a, b, na, nb)
    if differ or one_sided_subtitle(a, b, medium):
        return False
    # The fuzzy ratio, then the token-sort ratio of title_ratio. Sorted words
    # hold the same characters, so one upper bound serves both.
    matcher = ordered_matcher(na, nb)
    if (matcher.real_quick_ratio() >= TITLE_MIN and matcher.quick_ratio() >= TITLE_MIN
            and (matcher.ratio() >= TITLE_MIN
                 or _reaches(" ".join(sorted(na.split())), " ".join(sorted(nb.split()))))):
        return True
    # "Area 51" is "Area51": equal without spaces and signs.
    if na.replace(" ", "") == nb.replace(" ", ""):
        return True
    # "Rocky II" is "Rocky 2".
    if not pair:
        return False
    (rest_a, number_a, _), (rest_b, number_b, _) = pair
    if number_a is not None and number_b is not None:
        return number_a == number_b and _reaches(rest_a, rest_b)
    # "Dune: Part One" is "Dune": no number is 1 only after a word such as "part".
    numbered, other = (rest_a, rest_b) if number_a else (rest_b, rest_a)
    before, _, word = numbered.rpartition(" ")
    return (number_a or number_b) == 1 and word in _COUNTED and _reaches(before, other)


def _stem(title: str) -> str:
    """The title without its sequel number or the year at its end."""
    rest, number, _ = _sequel(normalize(title))
    year = None if number is not None else _YEAR_AT_END.fullmatch(rest)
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
    glued: str            # ``text`` without its spaces
    shape: tuple          # (first word, number of words)


def _known(titles: List[str], medium: Optional[MediaType], places: dict) -> List[_Known]:
    out = []
    for title in titles:
        text = normalize(title)
        if text:
            whole = _characters(text, places)
            rest = whole
            if _may_number(text, text):
                before = _sequel(text)[0]
                # "Dune: Part One" is "Dune": the word goes with its number.
                head, _, word = before.rpartition(" ")
                rest = _characters(head if before != text and word in _COUNTED else before, places)
            heads = _heads(title) if medium == MediaType.BOOK else set()
            words = text.split()
            out.append(_Known(title, text, whole, rest, heads, bool(_numbered(title)),
                              "".join(words), (words[0] if words else "", len(words))))
    return out


def two_numbers(a: str, b: str) -> bool:
    """True when two main titles are two numbers of one title: no other title
    of the two records joins them."""
    a, b = _one_form(a, b)
    na, nb = normalize(a), normalize(b)
    pair = _sequels(a, b, na, nb)
    if pair and _other_number(*pair):
        return title_ratio(_stem(a), _stem(b)) >= TITLE_MIN
    return _other_inner_number(na, nb)


def both_numbered(a: str, b: str) -> bool:
    """``two_numbers``, and neither title is the one without a number."""
    if not two_numbers(a, b):
        return False
    x, y = (_sequel(normalize(title))[1] for title in _one_form(a, b))
    return (x is None) == (y is None)


def best_ratio(ours: List[str], theirs: List[str], others: Optional[int] = None) -> float:
    """The highest title_score of a title of one side and one of the other. With
    ``others``, the ratio reads the first title and that many more of each side;
    an equal title counts wherever it is."""
    if len(ours) == len(theirs) == 1:
        return title_score(ours[0], theirs[0])
    left, right = ([(t, normalize(t)) for t in titles] for titles in (ours, theirs))
    # Titles that normalize() writes alike score 1.0, the most there is, unless
    # it dropped a bracket with another volume number.
    alike = {text for _, text in left if text} & {text for _, text in right}
    if alike and any(title_score(a, b) == 1.0 for a, x in left if x in alike for b, y in right if x == y):
        return 1.0
    # The ratio of every pair costs too much for records with many other titles.
    if others is not None:
        left, right = left[:1 + others], right[:1 + others]
    places: dict = {}
    left, right = ([(t, _characters(text, places), bool(_numbered(t))) for t, text in side]
                   for side in (left, right))
    # No score is above twice the shared characters over both lengths, so the
    # pairs are tried from the highest such bound until none can do better. A
    # pair of two volumes loses words first, and a title of signs has no bits.
    bounds = sorted(((1.0 if not (x and y) or (vol_a and vol_b)
                      else 2 * (x & y).bit_count() / (x.bit_count() + y.bit_count()), a, b)
                     for a, x, vol_a in left for b, y, vol_b in right), key=_FIRST, reverse=True)
    best = 0.0
    for bound, a, b in bounds:
        if bound <= best:
            break
        best = max(best, title_score(a, b))
    return best


def says_a_title(title: str) -> bool:
    """False for an other title that says too little to join two records: no
    letter or digit, or one Latin letter."""
    text = normalize(title).replace(" ", "")
    if len(text) == 1:
        return text.isalnum() and not unicodedata.name(text, "").startswith("LATIN")
    return any(map(str.isalnum, text))


def best_title_score(ours: List[str], theirs: List[str]) -> float:
    """The best title_score of a main title and a known title of the other side.
    The first title of each list is the main one."""
    if two_numbers(ours[0], theirs[0]):
        return 0.0
    ours = ours[:1] + list(filter(says_a_title, ours[1:]))
    theirs = theirs[:1] + list(filter(says_a_title, theirs[1:]))
    return max(best_ratio(ours[:1], theirs, _RATIO_OTHERS), best_ratio(ours, theirs[:1], _RATIO_OTHERS))


def _may_be_one_title(x: _Known, y: _Known) -> bool:
    """False when ``_same_title`` is sure to refuse two titles. The shared
    characters rule out most pairs before the costly ratio."""
    return (x.numbered and y.numbered
            or _may_reach(x.whole, y.whole)
            or x.glued == y.glued
            # An inner number keeps the first word and the number of words.
            or x.shape == y.shape and _same_inner_number(x.text, y.text)
            or (x.rest, y.rest) != (x.whole, y.whole) and _may_reach(x.rest, y.rest))


class Outline(NamedTuple):
    """What ``may_be_one_work`` reads of a work, computed once for a list."""
    media_type: Optional[MediaType]
    season: Optional[int]
    episode: Optional[int]
    title: Optional[_Known]     # None when the title is compared in another form
    stem: int                   # before the sequel number, the word before it kept
    sequel: tuple               # ``_sequel`` of the normalized title
    may_number: bool            # ``_may_number`` of the title as written
    part: Optional[tuple]       # (parts and not volumes, number) of ``_numbered``
    numbers: set


def outline(work: Any, places: dict) -> Outline:
    """``places`` is one dict for all the works that are compared with each other."""
    medium, title = work.media_type, work.title
    known, stem, sequel, may, part, numbers = None, 0, ("", None, False), False, None, set()
    if not (medium is MediaType.BOOK or medium is MediaType.EPISODIC_SERIES or work.episode is not None
            or "&" in title):
        known = next(iter(_known([title], None, places)), None)
        if known:
            stem = known.whole
            may = _may_number(title, title)
            if _may_number(known.text, known.text):
                sequel = _sequel(known.text)
                stem = _characters(sequel[0], places)
        # ``compared_titles`` makes one title of two that write a number in two ways.
        numbers.add(tuple(_in_digits(title)))
        volume = _numbered(title)
        if volume:
            before, parts, number = volume
            numbers.add((parts, number, *_in_digits(before)))
            # ``normalize`` drops a number that stands behind a guest credit.
            if _sequel(normalize(f"{before} {'Part' if parts else 'Vol'} {number}"))[1] == number:
                part = parts, number
    return Outline(medium, work.season, work.episode, known, stem, sequel, may, part, numbers)


def may_be_one_work(a: Outline, b: Outline) -> bool:
    """False when ``compare`` is sure to report a conflict for two works."""
    if a.media_type is not b.media_type:
        return False
    if a.season != b.season and a.season is not None and b.season is not None:
        return False
    if a.episode != b.episode and a.episode is not None and b.episode is not None:
        return False
    if a.title is None or b.title is None:
        return True
    # "Vol. 2" and "Vol. 3" are two, whatever stands before them.
    if a.part and b.part and a.part[0] == b.part[0]:
        return a.part[1] == b.part[1]
    (rest_a, number_a, letter_a), (rest_b, number_b, letter_b) = a.sequel, b.sequel
    if (number_a is not None and number_b is not None and number_a != number_b
            and (a.may_number or b.may_number)
            and (rest_a == rest_b or not (letter_a or letter_b))
            and a.title.text != b.title.text
            and not (a.title.shape == b.title.shape and _same_inner_number(a.title.text, b.title.text))
            and a.numbers.isdisjoint(b.numbers)):
        return False
    return (_may_be_one_title(a.title, b.title)
            or (a.stem, b.stem) != (a.title.whole, b.title.whole) and _may_reach(a.stem, b.stem)
            or not a.numbers.isdisjoint(b.numbers))


def any_title_agrees(ours: List[str], theirs: List[str], medium: Optional[MediaType],
                     vouched: bool) -> bool:
    """True when a main title agrees with a known title of the other side. The
    first title of each list is the main one. With ``vouched`` (year and creator
    agree) a subtitle on one side is no difference."""
    if two_numbers(ours[0], theirs[0]):
        return False
    main, other_main = ours[0], theirs[0]
    ours = ours[:1] + list(filter(says_a_title, ours[1:]))
    theirs = theirs[:1] + list(filter(says_a_title, theirs[1:]))
    places: dict = {}
    others = _known(theirs, medium, places)
    for x in _known(ours, medium, places):
        for y in others:
            if x.title != main and y.title != other_main:
                continue
            if _may_be_one_title(x, y) and _same_title(x.title, y.title, medium):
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
    if medium in _FILMS:
        tolerance = max(a, b) / FILM_RUNTIME_SHARE
    elif medium is None or medium in PIPELINE_SENTINELS:
        tolerance = SIGNAL_RUNTIME_TOLERANCE_S
    else:
        tolerance = RUNTIME_HASH_QUANTUM_S[medium]
    # "not >": a NaN runtime is no conflict.
    return not abs(a - b) > tolerance


def vouches_for_name(ours: Any, theirs: Any, medium: Optional[MediaType]) -> bool:
    """True when the year or the runtime of two records is on both sides and
    agrees. A runtime that the medium does not compare says nothing."""
    if ours.year and theirs.year and abs(ours.year - theirs.year) <= YEAR_WINDOW:
        return True
    return (ours.runtime is not None and theirs.runtime is not None
            and medium not in _NO_RUNTIME_COMPARISON
            and _runtime_agrees(ours.runtime, theirs.runtime, medium))


# What stands between two names of one artist field: "A & B", "A feat. B".
_BETWEEN_NAMES = re.compile(r"[,;&+]|\b(?:and|feat|featuring|ft)\b\.?", re.IGNORECASE)


# A title of a person, or letters after the name, as normalize() writes them.
_HONORIFICS = re.compile(r"^(?:(?:the|dr|prof|sir|dame) )+|(?: (?:cbe|obe|mbe))+$")


def _person(artist: str) -> str:
    return _HONORIFICS.sub("", normalize(artist))


def _names(artist: str) -> set:
    return {name for name in map(_person, _BETWEEN_NAMES.split(artist)) if name}


# What a record writes where no one artist can be named, as normalize() writes it.
_NO_ARTIST = frozenset({"various artists", "various artist", "various", "va", "v a"})
# "P!nk": the sign is a letter only between two letters.
_BANG_IN_WORD = re.compile(r"(?<=[^\W\d_])!(?=[^\W\d_])")


def _name_words(artist: str) -> List[str]:
    """The words of one name. "Bach, Johann" is "Johann Bach". Empty for a list
    of names."""
    family, comma, given = artist.partition(",")
    if comma:
        artist = f"{given} {family}"
    if _BETWEEN_NAMES.search(artist):
        return []
    return _person(_BANG_IN_WORD.sub("i", artist)).split()


def same_name_form(a: str, b: str) -> bool:
    """True when two texts are usual forms of one artist name: "P!nk" and
    "Pink", "AC/DC" and "ACDC", "Bach, Johann" and "Johann Bach". "Various
    Artists" names no one."""
    x, y = normalize(a), normalize(b)
    # "V & A" is a name; normalize() drops its sign.
    no_x, no_y = (x in _NO_ARTIST and "&" not in a), (y in _NO_ARTIST and "&" not in b)
    if no_x or no_y:
        return no_x and no_y
    # Without these signs only the spaces can differ, and most pairs end here.
    if not ("," in a or "," in b or "!" in a or "!" in b) and x.replace(" ", "") != y.replace(" ", ""):
        return False
    p, q = _name_words(a), _name_words(b)
    if not (p and q):
        return False
    if p == q:
        return True
    # A word of one letter is an initial or a part of a short name: "May-a" is
    # not "Maya". A turned name is compared word for word: "I, Robot".
    return ("," not in a and "," not in b and "".join(p) == "".join(q)
            and all(len(word) > 1 for word in p + q))


# A word of one letter.
_LONE_LETTER = re.compile(r"\b[^\W\d_]\b")


def _initial_of(x: str, y: str) -> bool:
    """True when ``x`` is one letter with a capital form and ``y`` starts with it."""
    return len(x) == 1 and x != x.upper() and y.startswith(x)


def same_by_initials(a: str, b: str) -> bool:
    """True when one name writes given names of the other as initials: "J. R. R. Tolkien" and "John Ronald
    Reuel Tolkien". Only ``compare_signals`` reads it: initials reach too many people to join credits or IDs."""
    # Most names have no initial, and this costs a fraction of their words.
    if not (_LONE_LETTER.search(a) or _LONE_LETTER.search(b)):
        return False
    p, q = _name_words(a), _name_words(b)
    if not (len(p) == len(q) > 1 and p != q and p[-1] == q[-1] and len(p[-1]) > 1):
        return False
    if not all(x == y or _initial_of(x, y) or _initial_of(y, x) for x, y in zip(p[:-1], q[:-1])):
        return False
    # Both give the same first name in full, or one gives two or more initials and no name.
    return (p[0] == q[0] and len(p[0]) > 1
            or len(p) > 2 and any(all(len(word) == 1 for word in name[:-1]) for name in (p, q)))


_ASCII_LETTER = re.compile("[A-Za-z]")


def _scripts(text: str) -> set:
    return {unicodedata.name(c, "").partition(" ")[0] for c in text if c.isalpha()}


def in_other_scripts(a: str, b: str) -> bool:
    """True when two names have letters and no script in common, such as "Katya
    Lel" and "Катя Лель": their characters say nothing about who they name."""
    if a.isascii() and b.isascii():
        return False
    # An ASCII letter on each side is one script in common.
    if _ASCII_LETTER.search(a) and _ASCII_LETTER.search(b):
        return False
    x, y = _scripts(normalize(a)), _scripts(normalize(b))
    return bool(x and y) and not x & y


def same_written_artist(a: str, b: str) -> bool:
    """``_same_artist`` without the forms of ``same_name_form``.

    Names in other scripts cannot be compared and agree here;
    ``compare_signals`` asks for one more fact. One side can name fewer of the artists than the other, each name whole.
    A name that is only a part of a name ("Prince" in "Prince Royce") differs."""
    x, y = normalize(a), normalize(b)
    if x == y or in_other_scripts(a, b):
        return True
    whole_a, whole_b = _HONORIFICS.sub("", x), _HONORIFICS.sub("", y)
    if whole_a == whole_b:
        return True
    # With one name on each side, the names are the two whole texts.
    if _BETWEEN_NAMES.search(a) or _BETWEEN_NAMES.search(b):
        names_a, names_b = _names(a), _names(b)
        if names_a and names_b and (names_a <= names_b or names_b <= names_a):
            return True
    if f" {whole_a} " in f" {whole_b} " or f" {whole_b} " in f" {whole_a} ":
        return False
    return _reaches(x, y, ARTIST_MIN)


def _same_artist(a: str, b: str) -> bool:
    return same_written_artist(a, b) or same_name_form(a, b)


def _same_year(a: int, b: int, medium: Optional[MediaType] = None) -> bool:
    # A book has one year for each edition, so the year does not tell two works apart.
    return medium == MediaType.BOOK or abs(int(a) - int(b)) <= YEAR_WINDOW


def _same_ignoring_case(a: str, b: str) -> bool:
    return a.lower() == b.lower()


def _same_edition(a: str, b: str) -> bool:
    return normalise_edition(a) == normalise_edition(b)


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
    "series_title":          Rule(normalize, _same_series),
    "edition":               Rule(normalise_edition, _same_edition),
    "source_format":         Rule(normalise_edition, _same_edition),
    "fanedit_subtype":       Rule(lambda v: (v or "").lower(), _same_ignoring_case),
}


def disagree(rule: str, a: Any, b: Any, *medium: Optional[MediaType]) -> bool:
    """True when both values are set and ``FIELDS[rule]`` does not let them agree. The
    title, year and runtime rules take the medium.
    """
    if a is None or b is None or a == "" or b == "":
        return False
    if a == b:
        return False
    return not FIELDS[rule].agree(a, b, *medium)
