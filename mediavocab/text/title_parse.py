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
from datetime import date
from functools import lru_cache
from typing import List, Optional

from mediavocab.locale import voc_regex
from mediavocab.taxonomy import VariantKind, ReleasePackaging


# ---------------------------------------------------------------------------
# Structural patterns (locale-independent)
# ---------------------------------------------------------------------------

# A mark that ends the name: the title is the text before the first one. After
# an episode mark the text is the episode title, so it gives no aka either.
_END = "\x00"
_EPISODE_END = "\x01"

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

# "#12" is an episode only before a subtitle.
_EPISODE_ONLY_RE = re.compile(
    r"(?:(?<=\w)\.\s+)?(?:\b(?:episode|ep\.?)\s+|(?<!\S)#(?=\d+\s*[-–—:]\s))(\d{1,3})\b",
    re.IGNORECASE,
)

_PIPE_SPLIT_RE = re.compile(r"\s*\|.*$")
_AKA_PARENS_RE = re.compile(r"\(([^()]{3,60})\)")
# "Name: The <cut>": the colon or dash and the article belong to the cut.
_BEFORE_CUT = r"\s*[:\-–—]\s*(?:the\s+)?"
# A final dash is part of the name when no space precedes it: "咲-Saki-".
_CLEANUP_RE = re.compile(r"(?:[\s,;:\[\(\{]|(?<=\s)[-–—])+$")
_LEADING_RE = re.compile(r"^[\s,;:\]\)\}\-–—]+")
_OTHER_SCRIPT_RE = re.compile(r"[\u0600-\u06ff\u3040-\u30ff\u3400-\u9fff]")
_LATIN_RE = re.compile(r"[A-Za-z]")

_RESOLUTION_RE = re.compile(
    r"\b(?:\d{3,4}p|1080i|4K|HD|UHD|HDR10?\+?|Dolby\s+Vision)\b",
    re.IGNORECASE,
)

_CODEC_RE = re.compile(
    r"\b(?:HEVC|x264|x265|H\.?264|H\.?265|XVID|DIVX|AVC|AAC|FLAC|DTS|ATMOS|ProRes|MP\s?4)\b",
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
]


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


def _clean(text: str) -> str:
    text = re.sub(r"\[\s*\]|\(\s*\)|\{\s*\}", "", text)
    text = _CLEANUP_RE.sub("", _LEADING_RE.sub("", text))
    return re.sub(r"\s{2,}", " ", text).strip()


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


def parse_title(raw: str, lang: Optional[str] = None) -> TitleParseResult:
    """Extract structured signals from a raw title string.

    Language of cut / edition / format keyword matching is controlled by
    ``lang`` (default: active language from ``mediavocab.locale``).
    """
    text = raw.strip()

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
        latest = date.today().year + 1
        for m in _YEAR_BARE_RE.finditer(text):
            y = int(m.group(1))
            if 1888 <= y <= latest:
                year = y
                text = text[:m.start()] + " " + text[m.end():]
                break

    # --- Season / Episode ---
    season: Optional[int] = None
    episode: Optional[int] = None
    m = _SEASON_EPISODE_RE.search(text)
    if m:
        g = m.groups()
        if g[0] is not None:
            season, episode = int(g[0]), int(g[1])
        elif g[2] is not None:
            season, episode = int(g[2]), int(g[3])
        else:
            season, episode = int(g[4]), int(g[5])
        text = text[:m.start()] + _EPISODE_END + text[m.end():]
    else:
        if rx := _re("season_keywords", lang):
            word = rf"(?:{rx.pattern})"
            m = re.search(
                rf"\b(\d{{1,2}})\s*(?:st|nd|rd|th|[ªº°])?\s*{word}|{word}\s+(\d{{1,2}})\b"
                r"|\bseries\s+(\d{1,2})$",
                text, re.IGNORECASE)
            if m:
                season = int(m.group(m.lastindex))
                text = text[:m.start()] + _END + text[m.end():]
        m = _EPISODE_ONLY_RE.search(text)
        if m:
            episode = int(m.group(1))
            text = text[:m.start()] + _EPISODE_END + text[m.end():]
    if rx := _re("episode_count", lang):
        text = re.sub(rf"\b\d+\s+{rx.pattern}", _END, text, flags=re.IGNORECASE)

    # --- Source format FIRST so "[DVD]" isn't mis-detected as a language code ---
    source_format: Optional[str] = None
    for voc_name, fmt_label in _FORMAT_LOCALE:
        rx = _re(voc_name, lang)
        if rx and rx.search(text):
            text = rx.sub("", text)
            source_format = fmt_label
            break

    # --- Upload marks ---
    if rx := _re("marker_video", lang):
        text = rx.sub("", text)
    if rx := _re("marker_tail", lang):
        text = rx.sub(_END, text)

    # --- Language detection BEFORE AKA collection ---
    language_hint: Optional[str] = None
    hints = []
    for voc_name, hint in _LANG_LOCALE:
        rx = _re(voc_name, lang)
        if rx and rx.search(text):
            text = rx.sub(_END, text)
            hints.append(hint)
    if "multi" in hints or len(hints) > 1:
        language_hint = "multi"
    elif hints:
        language_hint = hints[0]
    # "PT-BR" next to a dub or subtitle mark names the same track.
    if (rx := _re("language_pt", lang)) and rx.search(text):
        text = rx.sub(_END, text)
        language_hint = language_hint or "pt"
    bracket_marks = _re("marker_bracket", lang)
    m = _LANG_BRACKET_RE.search(text)
    if m:
        text = text[:m.start()] + _END + text[m.end():]
        code = m.group(0).strip("[]() ")
        if not (bracket_marks and bracket_marks.fullmatch(code)):
            language_hint = language_hint or code.lower()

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
        if _EPISODE_END in mo.string[:mo.start()]:
            return ""
        if re.fullmatch(r"\d{4}", content):
            return mo.group(0)
        if re.fullmatch(r"[\d\s\-–—]+", content):
            return ""
        if _END in content or _EPISODE_END in content:
            return _END
        if len(content) < 4:
            return mo.group(0)
        # Defer to the cut/edition detector — keep this parenthetical in text.
        if any(rx.search(content) for rx in _CUT_REGEXES):
            return mo.group(0)
        if _RESOLUTION_RE.search(content) or _CODEC_RE.search(content):
            return _END
        if bracket_marks and bracket_marks.fullmatch(content):
            return ""
        if (rx := _re("title_bracket", lang)) and rx.match(content):
            return mo.group(0)
        aka.extend(_split_scripts(content))
        return ""

    text = _AKA_PARENS_RE.sub(_collect_aka, text)
    text = _PIPE_SPLIT_RE.sub("", text)

    # --- Cut / edition ---
    _BRACKET_CONTENT_RE = re.compile(r"\[([^\[\]]{2,40})\]")

    def _strip_brackets_for_cut(txt: str) -> str:
        return _BRACKET_CONTENT_RE.sub(lambda mo: " " + mo.group(1) + " ", txt)

    text_for_cut = _strip_brackets_for_cut(text)

    variant_kind: Optional[VariantKind] = None
    packaging: Optional[ReleasePackaging] = None
    edition: Optional[str] = None
    for voc_name, vk, pkg, label_override in _CUT_LOCALE:
        rx = _re(voc_name, lang)
        if rx:
            if voc_name == "cut_final":
                rx = re.compile(_BEFORE_CUT + rx.pattern, re.IGNORECASE)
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

    # --- Resolution / codec noise ---
    text = _RESOLUTION_RE.sub(_END, text)
    text = _CODEC_RE.sub(_END, text)

    # --- Title: the text before the first mark that ends the name ---
    parts = (_clean(p) for p in re.split(f"[{_END}{_EPISODE_END}]", text))
    title = next((p for p in parts if re.search(r"\w", p)), "")
    title, *second = _split_scripts(title) if title else [""]
    aka.extend(second)

    if not title:
        title = _PIPE_SPLIT_RE.sub("", raw.strip()).strip() or raw.strip()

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
