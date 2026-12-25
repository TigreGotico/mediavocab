"""Normalisation primitives and fuzzy matching (spec: §6.1). Stdlib only.

These pure, deterministic primitives collapse provider spelling differences so
the identity inputs agree before they reach the digest (§6.1). ``work_hash`` /
``release_hash`` consume them (§6.3/§6.4).

``NORMALISE_TITLE_VERSION`` pins the behaviour of :func:`normalise_title`.
The ``work_hash`` / ``release_hash`` stability contract (§6.3) depends on this
function being frozen: any semantic change to ``normalise_title`` MUST increment
this constant and constitutes a breaking change requiring a major version bump.
"""
from __future__ import annotations

import re
import unicodedata
from difflib import SequenceMatcher
from functools import lru_cache
from typing import List, Tuple


#: Version pin for normalise_title() behaviour.
#: Increment when the normalisation pipeline changes in a way that would
#: alter existing work_hash values.
NORMALISE_TITLE_VERSION: int = 3

_CREDIT_WORD_RE = re.compile(r"(?:feat\.?|ft\.?|featuring)\s+")
_CREDIT_REST_RE = re.compile(r"[^\)\]]*[\)\]]?")
# Outside brackets, the word after one of these names a place or a thing.
# This holds for "ft", "ft." and "feat" only: "feat." and "featuring" are
# never a place or a noun.
# Not \b: in decomposed text an accent would end "María" in the word "a".
_NO_CREDIT_AFTER_RE = re.compile(
    r"(?<![\w\u0300-\u036f])(?:at|from|of|near|the|a|little)\Z")
# "Ft." before one of these is Fort where a place can stand: at the start of a
# title or after a comma, a preposition or an article.
_BEFORE_A_PLACE = frozenset("an around for in into on outside to via".split())
_FORTS = frozenset(
    "benning bragg knox laramie lauderdale mchenry sumter ticonderoga worth".split())
_NEXT_WORD_RE = re.compile(r"\s*([^\W\d_]*)")
# After "<number> ft", these words make a length: "6 ft deep".
_LENGTH_WORDS = frozenset(
    "above apart away below deep down from high in into long man of off on over tall under up wide woman".split())
# Before "<number> ft", these words make a length: "the 50 ft Woman".
_NOT_A_TITLE_WORD = frozenset("a an at ft from little near of the".split())
# A bracket that holds only these says nothing about which work it is.
_QUALITY = (r"(?:2160p|1080[pi]|720p|576p|480p|4k|8k|uhd|fhd|hd|sd|hq|hdtv|"
            r"blu-?ray|bdrip|brrip|dvd(?:rip)?|web-?(?:dl|rip)|remastered|"
            r"[xh]\.?26[45]|hevc|"
            r"ps[1-5x]|psp|ps ?vita|xbox(?: ?360| one| series [xs])?|wii(?: ?u)?|s?nes|n64|gamecube|"
            r"gb[ac]?|3?ds|nds|switch|pc|ms-?dos)")
_QUALITY_TAG_RE = re.compile(
    rf"[\(\[\{{]\s*{_QUALITY}(?:[\s,_-]+{_QUALITY})*\s*[\)\]\}}]")
_BRACKETED_RE = re.compile(r"[\(\[\{][^\)\]\}]*[\)\]\}]")
_NON_WORD_RE = re.compile(r"[^\w\s]+", flags=re.UNICODE)
_WS_RE = re.compile(r"\s+")
_VARIATION_SELECTORS = dict.fromkeys([*range(0xFE00, 0xFE10), *range(0xE0100, 0xE01F0)])

# Scripts whose combining marks are accents or optional points. In all other
# scripts a mark is part of the spelling (Hindi vowels, Japanese voicing).
_OPTIONAL_MARK_SCRIPTS = ("LATIN", "GREEK", "CYRILLIC", "ARABIC", "HEBREW")

# Common articles/stopwords across major European languages.
_STOPWORDS = frozenset({
    "the", "a", "an",
    "der", "die", "das", "den", "dem", "des",
    "le", "la", "les", "l",
    "el", "los", "las",
    "un", "una", "uno", "unas", "unos",
    "il", "lo", "i", "gli",
    "o", "os", "as",  # pt
})


def strip_diacritics(text: str) -> str:
    """NFKD decomposition, drop combining marks. 'café' → 'cafe'."""
    if not text:
        return ""
    decomposed = unicodedata.normalize("NFKD", text)
    return "".join(c for c in decomposed if not unicodedata.combining(c))


def _is_credit(text: str, word: re.Match) -> bool:
    """True if a credit word with no bracket before it opens a credit."""
    start = word.start()
    before = start - 1
    while before >= 0 and unicodedata.category(text[before])[0] == "M":
        before -= 1
    if before < 0:  # the title starts with the word: "Ft. Worth Blues"
        return False
    char = text[before]
    if char.isdigit() or (char.isalpha()
                          and unicodedata.name(char, "").startswith("LATIN")):
        return False  # the end of a Latin word: "Left", "Gesch\u00e4ft"
    # Walk back over the spaces only, so that many words cost linear time.
    last = start - 1
    while last >= 0 and text[last].isspace():
        last -= 1
    name = word[0].rstrip()
    if name in ("ft", "ft.", "feat") and _NO_CREDIT_AFTER_RE.search(
            text[max(0, last - 7):last + 1]):
        return False
    if not name.startswith("ft"):
        return True
    next_word = _NEXT_WORD_RE.match(text, word.end())[1]
    if next_word in _FORTS and (text[last] == "," or text[max(0, last - 20):last + 1].split()[-1] in _BEFORE_A_PLACE):
        return False
    if not text[last].isdigit():
        return True
    # After a number, "ft" is a length. "ft." is a credit after a number that
    # ends a title, one digit or a year: "Levels 2 ft. X".
    number = last
    while number >= 0 and text[number].isdigit():
        number -= 1
    digits = text[number + 1:last + 1]
    previous = text[max(0, number - 20):number].split()
    return (name == "ft." and (len(digits) == 1 or len(digits) == 4 and digits[:2] in ("19", "20"))
            and number >= 0 and text[number].isspace() and bool(previous) and previous[-1].rstrip(".").isalpha()
            and previous[-1] not in _NOT_A_TITLE_WORD and next_word not in _LENGTH_WORDS)


def _drop_credits(text: str) -> str:
    """Remove each featured-artist credit from lower-case `text`."""
    if "ft" not in text and "feat" not in text:
        return text
    kept, end = [], 0
    for word in _CREDIT_WORD_RE.finditer(text):
        start = word.start()
        if start < end:
            continue
        bracket = start - 1
        while bracket >= 0 and text[bracket].isspace():
            bracket -= 1
        if bracket >= 0 and text[bracket] in "([":
            start = bracket
        elif not _is_credit(text, word):
            continue
        kept.append(text[end:start])
        end = _CREDIT_REST_RE.match(text, word.end()).end()
    kept.append(text[end:])
    return " ".join(kept)


@lru_cache(maxsize=4096)
def _owns_marks(char: str) -> bool:
    """True for a letter whose combining marks are part of the spelling."""
    return (unicodedata.category(char)[0] == "L"
            and not unicodedata.name(char, "").startswith(_OPTIONAL_MARK_SCRIPTS))


@lru_cache(maxsize=4096)
def _mark_kind(char: str) -> Tuple[bool, str, str]:
    """(is a combining mark, its replacement after a letter that owns marks,
    its replacement in other places)."""
    dropped = "" if unicodedata.combining(char) else " "
    selector = ord(char) in _VARIATION_SELECTORS
    return (unicodedata.category(char)[0] == "M",
            dropped if selector else char, dropped)


def _fold_non_word(match: re.Match) -> str:
    """The replacement for a run of characters that are not letters, digits or
    spaces. A run is read once, so the time grows with its length only."""
    text, start = match.string, match.start()
    owned = start > 0 and _owns_marks(text[start - 1])
    out = []
    for char in match[0]:
        mark, kept, dropped = _mark_kind(char)
        if not mark:
            owned = False
            out.append(" ")
        else:
            out.append(kept if owned else dropped)
    return "".join(out)


def _fold_marks_and_punctuation(text: str) -> str:
    """Drop optional marks, blank non-word characters, collapse whitespace.
    `text` is NFKD-decomposed."""
    # ASCII holds no marks, and a plain replacement is faster.
    replacement = " " if text.isascii() else _fold_non_word
    return " ".join(_NON_WORD_RE.sub(replacement, text).split())


def normalize(text: str) -> str:
    """Full normalisation pipeline. Output is suitable for fuzzy comparison.

    A text with visible characters never gives an empty output."""
    if not text:
        return ""
    s = text if text.isascii() else unicodedata.normalize("NFKD", text)
    s = s.lower().strip()
    credited = _drop_credits(s)
    stripped = credited
    if "(" in stripped or "[" in stripped or "{" in stripped:
        # No bracket opens a pair after the last one that closes. Without this
        # bound, many open brackets cost quadratic time.
        end = max(stripped.rfind(")"), stripped.rfind("]"), stripped.rfind("}")) + 1
        stripped = _BRACKETED_RE.sub(" ", stripped[:end]) + stripped[end:]
    result = _fold_marks_and_punctuation(stripped)
    if not result:
        return (_fold_marks_and_punctuation(credited)
                or _fold_marks_and_punctuation(s)
                or " ".join(s.translate(_VARIATION_SELECTORS).split()))
    # "[REC] 2" must not become "2", but "[1080p] 1917" is "1917".
    brackets = ("(", "[", "{")
    if s.startswith(brackets) and result.replace(" ", "").isdigit():
        tagless = _QUALITY_TAG_RE.sub(" ", credited).strip()
        if tagless.startswith(brackets):
            return _fold_marks_and_punctuation(tagless)
    return result


def fuzzy_ratio(a: str, b: str) -> float:
    """SequenceMatcher ratio on normalize(a) vs normalize(b). [0.0, 1.0]."""
    na, nb = normalize(a), normalize(b)
    if not na and not nb:
        return 1.0
    if not na or not nb:
        return 0.0
    return SequenceMatcher(None, na, nb).ratio()


def token_sort_ratio(a: str, b: str) -> float:
    """Sort tokens alphabetically before comparing. [0.0, 1.0].

    Handles leading articles and word-order variants:
    ``token_sort_ratio("The Dark Knight", "Dark Knight, The")`` → ≥ 0.95

    Normalises both strings first (diacritics, punctuation, lowercasing),
    splits on whitespace, sorts the token lists, rejoins, then runs
    SequenceMatcher. More robust than ``fuzzy_ratio`` for media titles
    where articles, subtitles, and word-order differ across providers.
    """
    na, nb = normalize(a), normalize(b)
    if not na and not nb:
        return 1.0
    if not na or not nb:
        return 0.0
    sa = " ".join(sorted(na.split()))
    sb = " ".join(sorted(nb.split()))
    return SequenceMatcher(None, sa, sb).ratio()


def best_match(query: str, candidates: List[str]) -> Tuple[str, float]:
    """Return (best_candidate, score). Empty candidates → ("", 0.0)."""
    best, score = "", 0.0
    for c in candidates:
        r = fuzzy_ratio(query, c)
        if r > score:
            best, score = c, r
    return best, score


def title_words(text: str) -> List[str]:
    """Tokenise into meaningful words; strip stopwords/articles."""
    return [w for w in normalize(text).split() if w and w not in _STOPWORDS]


# ---------------------------------------------------------------------------
# Identity-input primitives (spec §6.1)
# ---------------------------------------------------------------------------

def normalise_title(s: str) -> str:
    """Full `normalize` pipeline (§6.1). Empty input → empty output.
    Used as a `work_hash` / `release_hash` input."""
    return normalize(s or "")


# The signs that are a part of a number: "v1.1" is not "v11", "HDR10+" not "HDR10".
_NUMBER_SIGN_RE = re.compile(r"((?<=\d)\+|(?<=\d)\.(?=\d))")


def normalise_edition(text: str) -> str:
    """One form of an edition or a source format: no case, marks, spaces or
    punctuation, so "Director's Cut" is "Directors Cut" and "Blu-ray" is
    "BluRay". The text in brackets and the signs of a number stay."""
    if not text:
        return ""
    s = text.lower() if text.isascii() else unicodedata.normalize("NFKD", text).lower()
    if "." not in s and "+" not in s:
        return _fold_marks_and_punctuation(s).replace(" ", "") or s.strip()
    # split() puts the signs that it keeps at the odd places.
    parts = _NUMBER_SIGN_RE.split(s)
    return "".join(part if i % 2 else _fold_marks_and_punctuation(part).replace(" ", "")
                   for i, part in enumerate(parts)) or s.strip()


def normalise_format(s: str) -> str:
    """Lowercase, ASCII-stripped, whitespace-collapsed, no punctuation.
    `"Blu-ray"` → `"bluray"`; `"320 kbps"` → `"320kbps"`;
    `"H.265"` → `"h265"` (§6.1)."""
    return "".join(ch for ch in (s or "").lower() if ch.isalnum())


# Canonical short-forms for the free-text Release.codec / Release.container
# fields (T6). These stay strings — there is no controlled enum — but
# providers emit the same codec under many spellings ("mp3", "audio/mpeg",
# "MPEG-1 Layer III") and bare `normalise_format` does not collide them, so
# release-level dedup is unreliable without an alias map.
_CODEC_ALIASES = {
    "audiompeg": "mp3", "mpeg": "mp3", "mpeg1layeriii": "mp3", "mp3": "mp3",
    "audioaac": "aac", "mp4a": "aac", "aac": "aac", "aaclc": "aac",
    "heaac": "heaac", "heaacv2": "heaac",
    "audioopus": "opus", "opus": "opus",
    "audioogg": "vorbis", "oggvorbis": "vorbis", "vorbis": "vorbis",
    "audioflac": "flac", "flac": "flac",
    "alac": "alac",
    "audiowav": "pcm", "wav": "pcm", "pcm": "pcm", "lpcm": "pcm",
    "ac3": "ac3", "eac3": "eac3",
    "avc": "h264", "h264": "h264", "x264": "h264",
    "hevc": "h265", "h265": "h265", "x265": "h265",
    "vp9": "vp9", "av1": "av1",
}

_CONTAINER_ALIASES = {
    "mp3": "mp3",
    "m4a": "m4a", "mp4a": "m4a",
    "mp4": "mp4", "videomp4": "mp4",
    "mkv": "mkv", "matroska": "mkv",
    "webm": "webm",
    "ogg": "ogg", "oga": "ogg",
    "flac": "flac",
    "wav": "wav",
    "avi": "avi",
    "ts": "mpegts", "mpegts": "mpegts", "m2ts": "mpegts",
    "m3u8": "hls", "hls": "hls",
    "applicationxmpegurl": "hls", "applicationvndapplempegurl": "hls",
    "audiompegurl": "hls", "vndapplempegurl": "hls",
}


def normalise_codec(s: str) -> str:
    """Canonicalise a free-text codec string for release-level dedup.

    Maps MIME types and common synonyms to a stable short-form
    (`"audio/mpeg"`, `"MPEG-1 Layer III"`, `"mp3"` → `"mp3"`). Unknown
    codecs fall through to bare `normalise_format`. Empty → empty."""
    key = normalise_format(s)
    return _CODEC_ALIASES.get(key, key)


def normalise_container(s: str) -> str:
    """Canonicalise a free-text container/format string for release-level
    dedup. (`"M4A"`, `"mp4a"` → `"m4a"`; `"application/x-mpegURL"`,
    `".m3u8"` → `"hls"`). Unknown containers fall through to bare
    `normalise_format`. Empty → empty."""
    key = normalise_format(s)
    return _CONTAINER_ALIASES.get(key, key)


def normalise_country(s: str) -> str:
    """ISO 3166-1 alpha-2 uppercase via `text.iso.normalize_country` (§6.1).
    Empty / None → empty; unrecognised input raises `ValueError`."""
    if not s:
        return ""
    from mediavocab.text.iso import normalize_country
    return normalize_country(s)


def normalise_language(s: str) -> str:
    """ISO 639-1 lowercase via `text.iso.normalize_language` (§6.1).
    Empty / None → empty; unrecognised input raises `ValueError`."""
    if not s:
        return ""
    from mediavocab.text.iso import normalize_language
    return normalize_language(s)
