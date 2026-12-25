"""Structured extraction from raw media title strings (spec: §3.4/§3.5).

Parses a single raw title into clean components — year, season/episode,
variant/edition/format markers, alternative titles, language hints.

The input is a title as a person writes it: a search result, a page or an
upload name. Names of files belong to guessit, for example
``guessit.guessit("Show.Name.S01E02.720p.WEB-DL.x264-GRP.mkv")``.

Locale-based keyword matching reuses ``mediavocab.locale`` so the cut /
edition / format vocabulary can be extended in `.voc` files without
touching Python.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path
from typing import List, Optional, Tuple

import mediavocab.locale
from mediavocab.locale import voc_regex, voc_set
from mediavocab.taxonomy import VariantKind, ReleasePackaging
from mediavocab.text.identity import is_version_mark, version_word


# ---------------------------------------------------------------------------
# Structural patterns (locale-independent)
# ---------------------------------------------------------------------------

# What replaces a mark that ends the name: the title is the text before the
# first one. After an episode mark the text is the episode title, so it gives
# no aka either.
_END = "\x00"
_EPISODE_END = "\x01"
# Most marks are also words of names ("HD Remix", "Dub Side of the Moon"). Such
# a mark counts only in a bracket, at the end, before a separator or before
# another mark that counts.
_SEPARATOR_RE = re.compile(r"[-–—:|,;/()\[\]{}【】\x00\x01]|\.(?!\S)")
_SPACE_RE = re.compile(r"\s*")
_BRACKET_RE = re.compile(r"\([^()]*\)|\[[^\[\]]*\]|【[^【】]*】")

_YEAR_RE = re.compile(r"[\(\[\{]\s*(\d{4})\s*[\)\]\}]")
# "(Deep Throat, EUA, 1972)": original title, country, year.
_NAMED_YEAR_RE = re.compile(r"\(([^(),]{3,60}),[^()]*?\b((?:18|19|20)\d\d)\s*\)")
# Not at the start: "1917" and "2001 A Space Odyssey" are names.
_YEAR_BARE_RE = re.compile(r"(?:(?<=\S)\.\s+|(?<=\s))(\d{4})(?:\.(?!\S)|(?!\S))")

_SEASON_EPISODE_RE = re.compile(
    r"\bS(\d{1,2})\s*E(\d{1,3})\b"
    r"|\bSeason\s+(\d{1,2})\s+Episode\s+(\d{1,3})\b"
    r"|\b(\d{1,2})x(\d{2,3})\b",
    re.IGNORECASE,
)

_PIPE_SPLIT_RE = re.compile(r"\s*\|.*$")
_AKA_PARENS_RE = re.compile(r"\(([^()]{3,60})\)")
# "Name: The <cut>": the colon or dash and the article belong to the cut.
_BEFORE_CUT = r"\s*[:\-–—]\s*(?:the\s+)?"
# A final dash is part of the name when no space precedes it: "咲-Saki-".
_CLEANUP_RE = re.compile(r"(?:[\s,;:\[\(\{【]|(?<=\s)[-–—])+$")
_LEADING_RE = re.compile(r"^[\s,;:\]\)\}】\-–—]+")
_OTHER_SCRIPT_RE = re.compile(r"[\u0600-\u06ff\u3040-\u30ff\u3400-\u9fff]")
_LATIN_RE = re.compile(r"[A-Za-z]")
_NON_LATIN_LETTER_RE = re.compile(r"[^\W\d_A-Za-z\u00aa\u00ba\u00c0-\u024f\u1e00-\u1eff]")
# What follows a bracket that starts a name: "(500) Days of Summer".
_WORD_AFTER_RE = re.compile(r"\s+[^\W\d_]")
# The last " - " tail of a name, which brackets may follow.
_LAST_TAIL_RE = re.compile(
    r"(?<=\s[-–—]\s)[^-–—()\[\]{}【】|]+(?=(?:(?:\([^()]*\)|\[[^\[\]]*\]|【[^【】]*】)\s*)*$)")
# The year of "(2015 Reissue)" or "(Reissue 2015)".
_TAG_YEAR_RE = re.compile(r"^(?:19|20)\d\d\s+|\s+(?:19|20)\d\d$")
# What may follow the name of a language: "(Spanish Sub)".
_LANGUAGE_TAIL_RE = re.compile(r"\s+(?:dub|dubbed|sub|subbed|subtitles|subtitled|version)$", re.IGNORECASE)
# A later number in a title is part of the name, as in "Blade Runner 2049". This
# is a constant: titles are hashed, so no answer may change with the clock.
_LATEST_YEAR = 2032     # "Metro 2033" is a name
_ANY_YEAR_RE = re.compile(r"(?<!\d)(?:18|19|20)\d\d(?!\d)")
_COMMA_YEAR_RE = re.compile(r",[^()]*?\b((?:18|19|20)\d\d)\b")
# A remix is another recording, so "[HD Remix]" is not a mark.
_REMIX_RE = re.compile(r"\bremix(?:es)?\b", re.IGNORECASE)

_RESOLUTION_RE = re.compile(
    r"\b(?:\d{3,4}p|1080i|4K|8K|Full\s?HD|HD(?:\s?(?:720|1080)p?)?|UHD|HDR10?\+?|Dolby\s+Vision)\b",
    re.IGNORECASE,
)

_CODEC_RE = re.compile(
    r"\b(?:HEVC|x264|x265|H\.?264|H\.?265|XVID|DIVX|AVC|AAC|FLAC|DTS|ATMOS|ProRes|MP\s?4|1[02][\s-]?bit)\b",
    re.IGNORECASE,
)

_LANG_BRACKET_RE = re.compile(
    r"\[([A-Z]{2,3}(?:\s+SUB)?)\]"
    r"|\b(VO(?:ST(?:FR)?)?)\b"
    r"|\(([A-Z]{2,3})\s+(?:dub|sub|version)\)",
    re.IGNORECASE,
)


# ---------------------------------------------------------------------------
# Locale-driven detection tables
# ---------------------------------------------------------------------------

# (voc_name, VariantKind | None, ReleasePackaging | None, edition_label)
# (spec: §3.4/§3.5): Work-level restructurings (cuts, remasters, fanedits)
# go into variant_kind; Release-level packaging (deluxe, reissue, anniversary,
# criterion box-set) goes into packaging. Both may fire from the same title
# label — a "Director's Cut Anniversary Edition" emits both.
_CUT_LOCALE = [
    ("cut_fanedit",         VariantKind.FANEDIT,     None,                       None),
    ("cut_directors",       VariantKind.DIRECTORS,   None,                       None),
    ("cut_theatrical",      VariantKind.THEATRICAL,  None,                       None),
    ("cut_extended",        VariantKind.EXTENDED,    None,                       None),
    ("cut_unrated",         None,                    None,                       None),  # edition label only
    ("cut_colorized",       VariantKind.COLORIZED,   None,                       None),
    ("cut_upscaled",        VariantKind.UPSCALED,    None,                       None),
    ("edition_presentation", None,                   None,                       None),
    ("cut_final",           None,                    None,                       None),
    ("edition_remastered",  VariantKind.REMASTERED,  None,                       None),
    ("edition_anniversary", None,                    ReleasePackaging.REISSUE,   "Anniversary"),
    ("edition_deluxe",      None,                    ReleasePackaging.DELUXE,    None),
    ("edition_criterion",   None,                    ReleasePackaging.REISSUE,   "Criterion"),
]

_FORMAT_LOCALE = [
    ("format_uhd",      "4K UHD"),
    ("format_bluray",   "Blu-ray"),
    ("format_dvd",      "DVD"),
    ("format_web",      "WEB"),
    ("format_hdtv",     "HDTV"),
    ("format_vhs",      "VHS"),
    ("format_vinyl",    "Vinyl"),
    ("format_cassette", "Cassette"),
]

_LANG_LOCALE = [
    ("language_multi",  "multi"),
    ("language_dubbed", "dubbed"),
    ("language_subbed", "subbed"),
    ("language_pt",     "pt"),
]

_LOCALES = sorted(p.name for p in Path(mediavocab.locale.__file__).parent.glob("*-*"))


@lru_cache(maxsize=None)
def _re(voc_name: str, lang: Optional[str]):
    try:
        return voc_regex(voc_name, lang=lang)
    except Exception:
        return None


@dataclass
class TitleParseResult:
    """Structured fields extracted from a raw title string.

    `title` is the cleaned version suitable for search queries. All other
    fields are `None` / empty when not detected.

    `variant_kind` is a Work-level hint (restructuring of the canonical
    artefact); `packaging` is a Release-level hint (how this edition ships).
    """
    title: str
    year: Optional[int] = None
    season: Optional[int] = None
    episode: Optional[int] = None
    variant_kind: Optional[VariantKind] = None
    packaging: Optional[ReleasePackaging] = None
    edition: Optional[str] = None
    source_format: Optional[str] = None
    language_hint: Optional[str] = None
    aka: List[str] = field(default_factory=list)


@lru_cache(maxsize=None)
def _words(voc_name: str, lang: Optional[str] = None) -> str:
    """The phrases of a vocabulary as one pattern. Without ``lang``: of all
    locales, because the language of a name is not that of the caller."""
    phrases = set()
    for locale in [lang] if lang else _LOCALES:
        phrases |= voc_set(voc_name, locale)
    # A picture size may stand inside a phrase: "Official 4K Music Video".
    return "|".join(r"\s+(?:(?:4K|HD)\s+)?".join(map(re.escape, p.split()))
                    for p in sorted(phrases, key=len, reverse=True))


@lru_cache(maxsize=None)
def _mark(voc_name: str, lang: Optional[str] = None) -> re.Pattern:
    return re.compile(rf"(?<!\w)(?:{_words(voc_name, lang)})(?!\w)", re.IGNORECASE)


@lru_cache(maxsize=None)
def _tag() -> re.Pattern:
    """A tag of an upload or of a release, for the whole text of a bracket."""
    lists = ("tag_bracket", "trailer_keywords", "marker_promo", "music_video_keywords")
    return re.compile("|".join(_mark(name).pattern for name in lists), re.IGNORECASE)


@lru_cache(maxsize=None)
def _season_re(lang: Optional[str]) -> re.Pattern:
    word = rf"(?:{_words('season_keywords', lang)})"
    return re.compile(
        rf"\b(?P<ordinal>\d{{1,2}})\s*(?:st|nd|rd|th|[ªº°])?\s*{word}\b"
        rf"|\b{word}\s+(?P<number>\d{{1,2}})\b|\bseries\s+(?P<series>\d{{1,2}})$",
        re.IGNORECASE)


@lru_cache(maxsize=None)
def _episode_re(lang: Optional[str]) -> re.Pattern:
    # "#12" is an episode only before a subtitle.
    return re.compile(
        rf"(?:(?<=\w)\.\s+)?(?:(?<!\w)(?:{_words('episode_keywords', lang)})\s+"
        r"|(?<!\S)#(?=\d+\s*[-–—:]\s))(\d{1,3})\b",
        re.IGNORECASE)


@lru_cache(maxsize=None)
def _promo_re() -> re.Pattern:
    """A promo mark at the end of a text, so that a "#" after it numbers the promo."""
    return re.compile(rf"(?<!\w)(?:{_words('marker_promo')})\s*$", re.IGNORECASE)


@lru_cache(maxsize=None)
def _trailer_mark(lang: Optional[str]) -> re.Pattern:
    """An upload mark of a trailer, with the number of the trailer.

    A number without "#" is that of the trailer only up to 5: "9" and "21" are names.
    An article before the mark belongs to it, and then "for" or "of" after it too.
    Without the article they can start a name: "Official Trailer De Palma".
    At the start of a title the article needs that word: "O" is also a work.
    """
    mark = (rf"{_mark('marker_trailer', lang).pattern}"
            rf"(?:\s*#\d+|\s+[1-5](?=\s*(?:$|[|(\[]|[-–—:](?!\S))))?")
    of = rf"\s+(?:{_words('marker_of')})(?=\s+\S)"
    return re.compile(
        rf"(?:(?:(?<=[-–—:|]\s)|^\s*(?=\S+\s+{mark}{of}))(?P<article>(?:{_words('marker_article')})\s+))?"
        rf"{mark}(?(article)(?:{of})?)",
        re.IGNORECASE)


def _names_the_work(text: str, year: re.Match, lang: Optional[str]) -> bool:
    """True for the number of "Official Trailer 1917", which may name a service after a pipe."""
    # The mark is read on the whole text: "for" belongs to it only before a word.
    mark = _trailer_mark(lang).match(text.lstrip())
    start = year.start() - (len(text) - len(text.lstrip()))
    if not mark or mark.end() > start or text.lstrip()[mark.end():start].strip():
        return False
    rest = text[year.end():].strip()
    return not rest or rest.startswith("|") and bool(_mark("marker_platform").fullmatch(rest[1:].strip()))


@dataclass
class _Mark:
    start: int
    end: int
    hint: Optional[str] = None      # the language that the mark names
    always: bool = False            # counts wherever it stands
    ends: str = _END                # "" for a cut: its own step removes it
    counts: bool = False


@lru_cache(maxsize=None)
def _any_format(lang: Optional[str]) -> re.Pattern:
    patterns = (rx.pattern for name, _ in _FORMAT_LOCALE if (rx := _re(name, lang)))
    return re.compile(r"\b(?=\w)(?:" + "|".join(patterns) + ")", re.IGNORECASE)


@lru_cache(maxsize=None)
def _any_mark(lang: Optional[str]) -> re.Pattern:
    """Matches a text that holds a mark. Most names hold none."""
    patterns = [rx.pattern for name, *_ in _CUT_LOCALE if (rx := _re(name, lang))]
    patterns += [_trailer_mark(lang).pattern, _mark("marker_tail", lang).pattern]
    patterns += [_mark(name).pattern for name, _ in _LANG_LOCALE]
    patterns += [_RESOLUTION_RE.pattern, _CODEC_RE.pattern, _LANG_BRACKET_RE.pattern,
                 rf"\b\d+\s+(?:{_words('episode_count', lang)})"]
    # Every mark starts a word or a bracket: the look-ahead halves the time.
    return re.compile(r"(?:\b(?=\w)|(?=[\[(]))(?:" + "|".join(f"(?:{p})" for p in patterns) + ")",
                      re.IGNORECASE)


def _find_marks(text: str, lang: Optional[str]) -> List[_Mark]:
    """The marks of ``text`` in order, each with whether it counts where it stands."""
    if not _any_mark(lang).search(text):
        return []
    marks = []
    for voc_name, *_ in _CUT_LOCALE:
        if rx := _re(voc_name, lang):
            marks += [_Mark(*m.span(), ends="") for m in rx.finditer(text)]
    for m in _trailer_mark(lang).finditer(text):
        # "Trailer Dublado": the mark of the trailer also names the language.
        hint = next((hint for name, hint in _LANG_LOCALE if _mark(name).search(m.group(0))), None)
        marks.append(_Mark(*m.span(), hint=hint, always=True))
    for voc_name, hint in _LANG_LOCALE:
        marks += [_Mark(*m.span(), hint=hint) for m in _mark(voc_name).finditer(text)]
    for rx in (_mark("marker_tail", lang), _RESOLUTION_RE, _CODEC_RE):
        marks += [_Mark(*m.span()) for m in rx.finditer(text)]
    count = rf"\b\d+\s+(?:{_words('episode_count', lang)})\b"
    marks += [_Mark(*m.span()) for m in re.finditer(count, text, re.IGNORECASE)]
    for m in _LANG_BRACKET_RE.finditer(text):
        code = m.group(0).strip("[]() ")
        if code.lower() == "rec":  # no language: "[REC]" is a name
            continue
        known = not _mark("marker_bracket", lang).fullmatch(code)
        marks.append(_Mark(*m.span(), hint=code.lower() if known else None, always=m.group(2) is None))

    # Where two marks overlap, the one that starts first and is longest stays.
    kept: List[_Mark] = []
    for mark in sorted(marks, key=lambda m: (m.start, -m.end, m.ends != "")):
        if not kept or mark.start >= kept[-1].end:
            kept.append(mark)

    brackets = [m.span() for m in _BRACKET_RE.finditer(text) if not _REMIX_RE.search(m.group(0))]
    connector = _mark("marker_connector", lang)
    starts = {}
    for mark in reversed(kept):
        at = _SPACE_RE.match(text, mark.end).end()
        if joined := connector.match(text, at):
            at = _SPACE_RE.match(text, joined.end()).end()
        mark.counts = (
            mark.always
            or at == len(text)
            or bool(_SEPARATOR_RE.match(text, at))
            or (at in starts and starts[at].counts)
            or any(a < mark.start and mark.end < b for a, b in brackets))
        starts[mark.start] = mark
    return kept


def _clean(text: str) -> str:
    text = re.sub(r"\[\s*\]|\(\s*\)|\{\s*\}|【\s*】", "", text)
    text = _CLEANUP_RE.sub("", _LEADING_RE.sub("", text))
    return re.sub(r"\s{2,}", " ", text).strip()


def _counts(text: str, found: re.Match, marks: List[_Mark], lang: Optional[str]) -> bool:
    """True when the found words stand where a mark counts."""
    if any(a < found.start() and found.end() < b for a, b in (m.span() for m in _BRACKET_RE.finditer(text))):
        return True
    at = _SPACE_RE.match(text, found.end()).end()
    if joined := _mark("marker_connector", lang).match(text, at):
        at = _SPACE_RE.match(text, joined.end()).end()
    if at == len(text) or _SEPARATOR_RE.match(text, at):
        return True
    if any(m.start == at and (m.counts or not m.ends) for m in marks):
        return True
    for rx in (_season_re(lang), _episode_re(lang)):
        if (other := rx.match(text, at)) and _counts(text, other, marks, lang):
            return True
    return False


def _split_scripts(name: str) -> List[str]:
    """Two names when one in Latin script is next to one in another script."""
    if not _OTHER_SCRIPT_RE.search(name):
        return [name]
    words = name.split()
    other = [bool(_OTHER_SCRIPT_RE.search(w)) for w in words]
    if any(o and _LATIN_RE.search(w) for w, o in zip(words, other)):
        return [name]
    cut = next((i for i in range(1, len(words)) if other[i] != other[0]), 0)
    if not cut or len(set(other[cut:])) != 1:
        return [name]
    parts = [words[:cut], words[cut:]]
    for part, is_other in zip(parts, (other[0], other[cut])):
        if is_other:
            if len(part) < 2 and len(part[0]) < 4:
                return [name]
        # Capitals after a name are a subtitle: "ガンダム THE ORIGIN".
        elif len(part) < 2 or " ".join(part).isupper() or not all(_LATIN_RE.search(w) for w in part):
            return [name]
    return [" ".join(part) for part in parts]


def _reads_in(tail: str, lang: Optional[str]) -> bool:
    """True when the parser reads something in ``tail`` besides a version mark."""
    return bool(
        _ANY_YEAR_RE.search(tail) or _SEASON_EPISODE_RE.search(tail)
        or _season_re(lang).search(tail) or _episode_re(lang).search(tail)
        or _mark("marker_video", lang).search(tail) or _any_format(lang).search(tail)
        # A cut counts wherever it stands.
        or any(mark.counts or not mark.ends for mark in _find_marks(tail, lang)))


def _set_apart(text: str, lang: Optional[str]) -> Tuple[str, List[Tuple[str, str]]]:
    """``text`` with each live or remix mark behind a placeholder, so that no step
    cuts it, and each placeholder with what it stands for."""
    marks: List[Tuple[str, str]] = []

    def hold(content: str) -> str:
        if not is_version_mark(content.strip("()[]【】 ")):
            return content
        # Braces separate as a bracket does, and no step reads a private-use character.
        marks.append(("{%s}" % chr(0xE000 + len(marks)), content))
        return marks[-1][0]

    def hold_tail(found: re.Match) -> str:
        tail = found.group(0)
        if _reads_in(tail, lang):
            return tail
        mark = tail.rstrip()
        return hold(mark) + tail[len(mark):]

    text = _BRACKET_RE.sub(lambda m: hold(m.group(0)), text)
    return _LAST_TAIL_RE.sub(hold_tail, text), marks


def parse_title(raw: str, lang: Optional[str] = None) -> TitleParseResult:
    """Extract structured signals from a raw title string.

    Language of cut / edition / format keyword matching is controlled by
    ``lang`` (default: active language from ``mediavocab.locale``).
    """
    text = raw.strip()
    versions: List[Tuple[str, str]] = []
    if version_word().search(text):
        text, versions = _set_apart(text, lang)

    # --- Year ---
    year: Optional[int] = None
    aka: List[str] = []
    m = _YEAR_RE.search(text)
    if m:
        year = int(m.group(1))
        text = text[:m.start()] + text[m.end():]
    elif m := _NAMED_YEAR_RE.search(text):
        year = int(m.group(2))
        aka.append(m.group(1).strip())
        text = text[:m.start()] + text[m.end():]
    else:
        for m in _YEAR_BARE_RE.finditer(text):
            y = int(m.group(1))
            if 1888 <= y <= _LATEST_YEAR and not _names_the_work(text, m, lang):
                year = y
                text = text[:m.start()] + " " + text[m.end():]
                break
    # "(Live at Paris, 1972)" still names its year.
    if year is None and (m := next(filter(None, (_COMMA_YEAR_RE.search(v) for _, v in versions)), None)):
        year = int(m.group(1))

    unyeared = text

    # --- Source format FIRST so "[DVD]" isn't mis-detected as a language code ---
    source_format: Optional[str] = None
    for voc_name, fmt_label in _FORMAT_LOCALE if _any_format(lang).search(text) else ():
        rx = _re(voc_name, lang)
        if rx and rx.search(text):
            text = rx.sub("", text)
            source_format = fmt_label
            break

    # --- Upload marks ---
    video = _mark("marker_video", lang)
    if video.search(text):
        marks = _find_marks(text, lang)
        text = video.sub(lambda m: "" if _counts(text, m, marks, lang) else m.group(0), text)

    # --- Season / Episode ---
    season: Optional[int] = None
    episode: Optional[int] = None
    if m := _SEASON_EPISODE_RE.search(text):
        g = [int(x) for x in m.groups() if x is not None]
        season, episode = g
        text = text[:m.start()] + _EPISODE_END + text[m.end():]
    marks = _find_marks(text, lang)
    if episode is None and (m := _episode_re(lang).search(text)) and not (
            "#" in m.group(0) and _promo_re().search(text[:m.start()])):
        episode = int(m.group(1))
        if _counts(text, m, marks, lang):
            text = text[:m.start()] + _EPISODE_END + text[m.end():]
            marks = _find_marks(text, lang)
    if season is None:
        for m in _season_re(lang).finditer(text):
            # "Open Season 2" can be a name: one word and no separator before it.
            head = _clean(text[:m.start()].split(_EPISODE_END)[0])
            clear = (m.lastgroup == "ordinal" or episode is not None or len(head.split()) != 1
                     or text[:m.start()].rstrip().endswith(tuple("-–—:|,.([")))
            if clear and _counts(text, m, marks, lang):
                season = int(m.group(m.lastgroup))
                text = text[:m.start()] + _END + text[m.end():]
                marks = _find_marks(text, lang)
                break

    # --- Language and the other marks that end the name ---
    hints = {mark.hint for mark in marks if mark.counts and mark.hint}
    spoken = hints & {"multi", "dubbed", "subbed"}
    language_hint: Optional[str] = None
    if "multi" in spoken or len(spoken) > 1:
        language_hint = "multi"
    elif spoken:
        language_hint = spoken.pop()
    elif hints:
        # "PT-BR" next to a dub or subtitle mark names the same track.
        language_hint = "pt" if "pt" in hints else min(hints)
    for mark in reversed(marks):
        if mark.counts and mark.ends:
            text = text[:mark.start] + mark.ends + text[mark.end:]
    bracket_marks = _mark("marker_bracket", lang)

    # --- AKA / parenthetical alternative titles ---
    # Pre-compile cut/edition regexes once so the AKA collector can defer to
    # them: parenthetical content matching a known cut/edition keyword
    # (Director's Cut, Deluxe Edition, Criterion, Anniversary, …) stays in the
    # title so the cut detector below can extract it as a typed signal rather
    # than burying it in aka.
    _CUT_REGEXES = [_re(name, lang) for name, *_ in _CUT_LOCALE if name != "cut_final"]
    _CUT_REGEXES = [rx for rx in _CUT_REGEXES if rx is not None]

    def _collect_aka(mo):
        content = mo.group(1).strip()
        leads = not mo.string[:mo.start()].strip() and _WORD_AFTER_RE.match(mo.string, mo.end())
        if _EPISODE_END in mo.string[:mo.start()]:
            return ""
        if re.fullmatch(r"\d{4}", content):
            return mo.group(0)
        if re.fullmatch(r"[\d\s\-–—]+", content):
            return mo.group(0) if leads else ""
        if _END in content or _EPISODE_END in content:
            return _END
        if len(content) < 4:
            return mo.group(0)
        # Defer to the cut/edition detector — keep this parenthetical in text.
        if any(rx.search(content) for rx in _CUT_REGEXES):
            return mo.group(0)
        if bracket_marks.fullmatch(content):
            return ""
        if (rx := _re("title_bracket", lang)) and rx.match(content):
            return mo.group(0)
        aka.extend(_split_scripts(content))
        # Words that no list knows are a part of the name too, unless they stand
        # in another script or in a line that carries tags of a release.
        rest = mo.string[:mo.start()] + mo.string[mo.end():]
        tagged = year is not None or source_format or language_hint
        words = _TAG_YEAR_RE.sub("", content)
        tag = (_tag().fullmatch(words) and not _mark("tag_except").fullmatch(words)
               or _mark("tag_language").fullmatch(_LANGUAGE_TAIL_RE.sub("", content)))
        if (not tag and (leads or not tagged)
                and bool(_NON_LATIN_LETTER_RE.search(content)) == bool(_NON_LATIN_LETTER_RE.search(rest))):
            return mo.group(0)
        return ""

    text = _AKA_PARENS_RE.sub(_collect_aka, text)
    # The first piece between pipes that holds more than marks.
    if "|" in text:
        segments = text.split("|")
        platform = _mark("marker_platform")
        text = next((p for p in segments if (held := _clean(p.replace(_END, " ")))
                     and not platform.fullmatch(held)), segments[0]).rstrip()

    piece = text

    # --- Cut / edition ---
    _BRACKET_CONTENT_RE = re.compile(r"\[([^\[\]]{2,40})\]")

    def _strip_brackets_for_cut(txt: str) -> str:
        return _BRACKET_CONTENT_RE.sub(lambda mo: " " + mo.group(1) + " ", txt)

    text_for_cut = _strip_brackets_for_cut(text)

    variant_kind: Optional[VariantKind] = None
    packaging: Optional[ReleasePackaging] = None
    edition: Optional[str] = None
    # Every cut phrase is a mark, so a text with no mark holds none.
    cuts = _CUT_LOCALE if _any_mark(lang).search(text_for_cut) else ()
    for voc_name, vk, pkg, label_override in cuts:
        rx = _re(voc_name, lang)
        if rx:
            if voc_name == "cut_final":
                rx = re.compile(_BEFORE_CUT + rx.pattern, re.IGNORECASE)
            # "IMAX Under the Sea", "Final Cut Pro": these count where marks do.
            if voc_name in ("cut_final", "edition_presentation") and not any(
                    _counts(text, found, [], lang) for found in rx.finditer(text)):
                continue
            m = rx.search(text_for_cut)
            if m:
                matched_text = re.sub(f"^{_BEFORE_CUT}", "", m.group(0), flags=re.IGNORECASE).strip()
                text_for_cut = text_for_cut[:m.start()] + text_for_cut[m.end():]
                bracket_re = re.compile(
                    r"\[" + re.escape(matched_text) + r"\]", re.IGNORECASE
                )
                text_new = bracket_re.sub("", text)
                if text_new == text:
                    text = re.sub(f"(?:{_BEFORE_CUT})?(?:{rx.pattern})", "", text, flags=re.IGNORECASE)
                else:
                    text = text_new
                if vk is not None and variant_kind is None:
                    variant_kind = vk
                if pkg is not None and packaging is None:
                    packaging = pkg
                if edition is None:
                    edition = label_override or matched_text

    # --- Title: the text before the first mark that ends the name ---
    pieces = re.split(f"[{_END}{_EPISODE_END}]", text)
    parts = (_clean(p) for p in pieces)
    title = next((p for p in parts if re.search(r"\w", p)), "")
    if len(pieces) > 1:
        # "Name - O Filme Completo": the words before the mark leave with it.
        words = _words("marker_descriptor", lang)
        title = _clean(re.sub(rf"\s[-–—:]\s*(?:(?:{words})(?!\w)\s*)+$", "", title,
                              flags=re.IGNORECASE))
    title, *second = _split_scripts(title) if title else [""]
    aka.extend(second)

    if not title:
        title = _clean(_PIPE_SPLIT_RE.sub("", unyeared)) or raw.strip()

    for held, mark in versions:
        # A mark that left with an upload mark goes back; one of an episode title or of
        # another piece between pipes does not.
        if held not in title and held in piece.partition(_EPISODE_END)[0]:
            title += f" {mark}" if mark[0] in "([【" else f" - {mark}"
        title = title.replace(held, mark)
        aka = [name.replace(held, mark) for name in aka]

    return TitleParseResult(
        title=title,
        year=year,
        season=season,
        episode=episode,
        variant_kind=variant_kind,
        packaging=packaging,
        edition=edition,
        source_format=source_format,
        language_hint=language_hint,
        aka=aka,
    )
