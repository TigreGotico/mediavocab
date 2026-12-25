"""Content classification from text signals.

``classify_video`` maps a raw title + description + provider flags to typed
mediavocab fields. It is a *reference implementation* using locale-backed
keyword lists — not a mandate. Consumers may ignore it, replace it, or layer
a machine-learning classifier on top.

The locale files (``mediavocab/locale/<lang>/``) follow the ovos-spec-tools
OVOS-INTENT-2 format — one phrase per line, blank lines and ``#``-comments
ignored. New languages are added by dropping ``<lang>/`` directories with the
same filenames; no Python changes required.

**Output contract**: ``ClassificationResult`` contains only standard
mediavocab types. Nothing domain-specific leaks out.

**Priority order** (first matching rule wins):
  1. Live stream → RADIO or TV (is_live=True); TV with no TV word in the title
     and no other evidence has a confidence of 0.5
  2. Podcast flag → PODCAST
  3. News keywords → TV + ProgrammeFormat.NEWS
  4. Sport keywords → TV + ProgrammeFormat.SPORTS
  5. Season mark, S01E01 or keyword → EPISODIC_SERIES
  6. Behind-the-scenes / reaction → content_form=BEHIND_SCENES / REACTION
  7. Trailer → content_form=TRAILER, movie clip → content_form=EXCERPT
     (both keep the media_type of step 5)
  8. Music video keywords, "(Lyrics)" or OAC badge → MUSIC_VIDEO
  9. Anime keywords → SHORT_FILM or MOVIE + genre=anime
 10. Concert keywords → MOVIE + ProgrammeFormat.CONCERT
 11. Stand-up keywords → MOVIE + ProgrammeFormat.STAND_UP
 12. Documentary keywords → MOVIE + ProgrammeFormat.DOCUMENTARY
 13. Gaming keywords → GAME
 14. Audiobook keywords → AUDIOBOOK
 15. A marked "Full Album" with no kind from the steps above → MUSIC; then
     short film keywords or short duration → SHORT_FILM
 16. Full-movie keywords or long duration → MOVIE
 17. Station name ("FM" with a frequency, "Rádio" with a station word, an AM
      station) → RADIO
 18. No evidence → media_type None, confidence 0.0
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path
from typing import List, Optional

from mediavocab.taxonomy import (
    ContentForm,
    MediaType,
    ProgrammeFormat,
)


# ---------------------------------------------------------------------------
# Duration thresholds (seconds)
# ---------------------------------------------------------------------------
_TRAILER_MAX      =  600     # ≤ 10 min
_SHORT_FILM_MAX   = 3_600    # ≤ 60 min
_MOVIE_MIN        = 3_600    # ≥ 60 min


# ---------------------------------------------------------------------------
# Structural patterns (locale-independent)
# ---------------------------------------------------------------------------
_TV_EPISODE_RE = re.compile(
    r'\bS\d{1,2}\s*E\d{1,3}\b'
    r'|\bSeason\s+\d{1,2}\b.*?\bEpisode\s+\d{1,3}\b'
    r'|\b\d{1,2}x\d{2,3}\b',
    re.IGNORECASE,
)


# "Radio" and "Rádio" are also words of song and film titles, so without a live
# stream a station needs a frequency, or "Rádio" and a station word.
_FM_FREQUENCY = r"(?:8[7-9]|9\d|10[0-8])(?:[.,]\d{1,2})?"
_FM_STATION_RE = re.compile(
    rf"\b{_FM_FREQUENCY}\s?FM\b|\bFM\s?{_FM_FREQUENCY}\b", re.IGNORECASE)
# "a era do rádio" is about the radio itself.
_RADIO_NAME_RE = re.compile(r"(?<!\b[dn][oa] )(?<!\b[oa] )\brádio\b", re.IGNORECASE)
_STATION_WORD_RE = re.compile(
    r"\b(?:fm|web|online|digital|ao vivo|emissora|(?:8[7-9]|9\d|10[0-8])[.,]\d)\b",
    re.IGNORECASE)
# Beside these words "ao vivo" is a live record.
_RECORD_WORD_RE = re.compile(r"\b(?:álbum|show|dvd)\b", re.IGNORECASE)
_AO_VIVO_RE = re.compile(r"\bao vivo\b", re.IGNORECASE)

# A live stream is a TV channel when its name says so. "channel" needs a number,
# or a capitalised name before it.
_TV_NAME_RE = re.compile(
    r"(?<!\w)(?:tv ?\d{0,2}|television|televisión|televisão|télévision|fernsehen"
    r"|channel ?\d{1,3}"
    r"|(?!(?:my|our|your|the|this|his|her|their|an?|new)\b)(?-i:[^\W_a-zà-ÿ])[\w&.+'’-]* (?-i:Channel)"
    r"|canal\+|(?:canal|chaîne|kanal) ?\d{1,3})(?!\w)",
    re.IGNORECASE,
)

# "My Gaming Channel" is a page of a video site, and the English Channel is a sea.
_NO_CHANNEL_RE = re.compile(
    r"\b(?:english|youtube|second|main) channel\b|\b(?:my|our|your)\s+(?:[\w'’]+\s+){0,2}?channel\b", re.IGNORECASE)


def _names_a_channel(title: str) -> bool:
    # Capitals tell nothing in a title that has only one case.
    if title.isupper() or title.islower():
        title = title.title()
    return bool(_TV_NAME_RE.search(_NO_CHANNEL_RE.sub("", title)))


# Words of a trailer word or a reaction word that means something else.
_NOT_A_TRAILER_RE = re.compile(
    r"\btrailer park boys\b"
    r"|\b(?:trailer|tráiler) (?:loading|hitch|wiring|brakes|axle|de carga|de caballos|de remolque)\b",
    re.IGNORECASE)
_NOT_A_REACTION_RE = re.compile(r"\b(?:chain|chemical|allergic) reaction\b", re.IGNORECASE)

# A marked full album: a bracket that ends the title, or is followed only by
# brackets, a year and marks of a release, or a whole last part of the title.
_FULL_ALBUM_RE = re.compile(
    r"[(\[{【][^()\[\]{}【】]*\bfull album\b[^()\[\]{}【】]*[)\]}】]"
    r"(?:[\s|–—-]+|[(\[{【][^()\[\]{}【】]*[)\]}】]|(?:19|20)\d\d\b|(?:hd|hq|4k|720p|1080p|remastered)\b)*$"
    r"|(?:\s[-–—]|\|)\s*full album\s*$",
    re.IGNORECASE)
_LYRICS_RE = re.compile(r"[(\[]\s*(?:lyrics|with lyrics)\s*[)\]]", re.IGNORECASE)

# "Season 2023/24" is the year of a league or an orchestra, not a season number.
_SEASON_YEAR_RE = re.compile(r"\bseason\s?(?:\d{4}|\d{2}[/-]\d{2})\b", re.IGNORECASE)

# "at 430 AM" is a time, not a frequency.
_TIME_RE = re.compile(r"\b(?:at|às|um|à|a las) \d{3,4}\s?am\b", re.IGNORECASE)

# A time of day in words, not the AM band.
_CLOCK_RE = re.compile(
    r"\b(?:one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve) am\b",
    re.IGNORECASE,
)


# "am" is also an English verb and a time of day. These name an AM station: a
# frequency, a dash ("XEW-AM"), or call letters (US, Canada, Mexico, Philippines).
_AM_STATION_RE = re.compile(
    r'(?i:\b\d{3,4}\s?am\b|\bam\s?\d{3,4}\b)'
    r'|\b[A-Z]{3,5}-AM\b'
    r'|\b(?:[KW][A-Z]{2,3}|C[F-K][A-Z]{2}|D[W-Z][A-Z]{2}|XE[A-Z]{1,4})[ -](?:AM|am)\b(?!(?i: (?:I|we|you)\b))'
)
# Upper case inside mixed-case text ("Itatiaia AM").
_UPPER_AM_RE = re.compile(r'(?<!\bI )(?<!\d )\bAM\b(?! I\b)')
# A name, then "am" at the end of the title or before a separator ("Cadena SER am").
_NAME_AM_RE = re.compile(
    r'(?<![^\W_])(?!(?i:the|who)\b)[^\W\d_]{2,}\d* '
    r'(?:(?:AM|am)(?=\s*(?:$|[|,:()\[\]–—-])| (?i:ao vivo|en vivo|en direct|(?:en )?directo)\b)|AM(?= LIVE\b))'
)


def _names_a_station(title: str) -> bool:
    """A station name in a title that no live flag or other word explains."""
    named = _AO_VIVO_RE.sub("", title) if _RECORD_WORD_RE.search(title) else title
    return bool(_FM_STATION_RE.search(title)
                or _RADIO_NAME_RE.search(title) and _STATION_WORD_RE.search(named)
                or _AM_STATION_RE.search(_TIME_RE.sub("", title)))


def _is_am_station(text: str) -> bool:
    if _AM_STATION_RE.search(text):
        return True
    text = _CLOCK_RE.sub("", text)
    if not text.isupper() and _UPPER_AM_RE.search(text):
        return True
    name = _NAME_AM_RE.search(text)
    # "I" before it makes "am" the verb: "this is who I really am".
    return bool(name and not re.search(r'\bI\b', text[:name.end()], re.IGNORECASE))


# ---------------------------------------------------------------------------
# Result type
# ---------------------------------------------------------------------------

@dataclass
class ClassificationResult:
    """Typed mediavocab fields inferred from text + metadata signals.

    All fields are optional / have safe defaults — partial results are
    valid. ``confidence`` is a rough [0.0, 1.0] estimate; callers should
    treat it as a hint, not a guarantee.
    """
    media_type: Optional[MediaType] = None
    content_form: ContentForm = ContentForm.PRIMARY
    content_genres: List[str] = field(default_factory=list)
    programme_format: Optional[ProgrammeFormat] = None
    confidence: float = 0.5

    def add_genre(self, genre: str) -> None:
        if genre not in self.content_genres:
            self.content_genres.append(genre)


# ---------------------------------------------------------------------------
# Locale helpers
# ---------------------------------------------------------------------------

def _rx(voc_name: str, lang: Optional[str]) -> Optional[re.Pattern]:
    """Return the compiled regex for a vocabulary file, or None if missing."""
    try:
        from mediavocab.locale import voc_regex
        return voc_regex(voc_name, lang=lang)
    except Exception:
        return None


def _match(voc_name: str, text: str, lang: Optional[str]) -> bool:
    rx = _rx(voc_name, lang)
    return bool(rx and rx.search(text))


def _words_of_all_locales(voc_name: str) -> str:
    """A regex alternation of one vocabulary of every locale: the language of a
    title is not the language of the caller."""
    from mediavocab.locale import voc_set
    locales = [p.parent.name for p in (Path(__file__).parents[1] / "locale").glob(f"*/{voc_name}.voc")]
    words = set().union(*(voc_set(voc_name, lang) for lang in locales))
    return "|".join(map(re.escape, sorted(words, key=len, reverse=True)))


@lru_cache(maxsize=1)
def _trailer_re() -> re.Pattern:
    return re.compile(rf"\b(?:{_words_of_all_locales('trailer_keywords')})\b", re.IGNORECASE)


@lru_cache(maxsize=1)
def _reaction_re() -> re.Pattern:
    return re.compile(rf"\b(?:{_words_of_all_locales('reaction_keywords')})\b", re.IGNORECASE)


def _reaction_words(danish: bool) -> set:
    from mediavocab.locale import voc_set
    locales = [p.parent.name for p in (Path(__file__).parents[1] / "locale").glob("*/reaction_keywords.voc")]
    return set().union(*(voc_set("reaction_keywords", lang) for lang in locales
                         if danish or lang != "da-dk"))


# Everyday words of news and talk: "Ministeren svarer på kritik". Outside Danish
# they name a reaction video only beside a trailer word.
_CLEAR_DANISH = {"første reaktion", "blind reaktion"}
_EVERYDAY_ENGLISH = {"responds to"}


def _alternation(words: set) -> str:
    return "|".join(map(re.escape, sorted(words, key=len, reverse=True)))


@lru_cache(maxsize=None)
def _reaction_res(danish: bool) -> re.Pattern:
    if danish:
        return re.compile(rf"\b(?:{_alternation(_reaction_words(True))})\b", re.IGNORECASE)
    plain = _reaction_words(False) - _EVERYDAY_ENGLISH
    everyday = _reaction_words(True) - _reaction_words(False) - _CLEAR_DANISH | _EVERYDAY_ENGLISH
    everyday = _alternation(everyday)
    return re.compile(
        rf"\b(?:{_alternation(plain | _CLEAR_DANISH)})\b"
        rf"|\btrailer(?:en)?[\s-]+(?:(?:deutsch|german)[\s-]+)?(?:{everyday})\b"
        rf"|\b(?:{everyday})\s+(?:(?:på|auf|zum|to|the|den)\s+)?(?:[\w'’:]+\s+){{0,4}}?trailer(?:en)?\b",
        re.IGNORECASE)


def _is_reaction(title: str, lang: Optional[str]) -> bool:
    """The title alone decides: a description uses these words of any event."""
    danish = (lang or "").lower().startswith("da")
    return bool(_reaction_res(danish).search(_NOT_A_REACTION_RE.sub("", title)))


@lru_cache(maxsize=1)
def _talk_re() -> re.Pattern:
    """Talk, lessons and covers of a song or an album."""
    return re.compile(rf"\b(?:{_words_of_all_locales('talk_keywords')})\b", re.IGNORECASE)


def _is_avance(title: str, season: Optional[re.Match]) -> bool:
    """"avance" is also a plain word: it is a trailer beside a season."""
    return bool(season) and bool(
        re.search(r"(?i)\bavance\W*$", title[:season.start()])
        or re.match(r"(?i)\W*avance\b", title[season.end():])
    )


@lru_cache(maxsize=1)
def _numbered_season_re() -> re.Pattern:
    """A season word of any locale with its number.

    An episode word alone numbers an instalment of any medium.
    """
    words = _words_of_all_locales("season_words")
    # "Saison 1", "1ª Temporada", "2. Staffel". A year is no season number.
    return re.compile(
        rf"\b(?:{words})\s?#?\d{{1,2}}\b(?![/-]\d)"
        rf"|\b\d{{1,2}}(?:[ªº]|\.|a|st|nd|rd|th)\s(?:{words})\b",
        re.IGNORECASE,
    )


def _is_podcast(text: str, season: Optional[re.Match], lang: Optional[str]) -> bool:
    """"episode" beside a season does not name a podcast."""
    rx = _rx("podcast_keywords", lang)
    return bool(rx) and any(
        season is None or m.group().lower() != "episode" for m in rx.finditer(text)
    )


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------

def classify_video(
    title: str,
    description: str = "",
    length: int = 0,
    is_live: bool = False,
    is_upcoming: bool = False,
    is_official_artist: bool = False,
    is_podcast: bool = False,
    channel_tags: Optional[List[str]] = None,
    lang: Optional[str] = None,
) -> ClassificationResult:
    """Classify a piece of video/audio content from text + metadata signals.

    Args:
        title: the content title (required).
        description: body text / synopsis / feed description.
        length: duration in seconds. 0 = unknown.
        is_live: True if the source signals this is a live stream.
        is_upcoming: True if the content has not aired yet (scheduled).
        is_official_artist: True for YouTube Official Artist Channel badge.
        is_podcast: True when the feed/source is explicitly a podcast.
        channel_tags: tags declared by the publishing channel / feed.
        lang: BCP 47 language tag for keyword matching (default: en-us).

    Returns:
        A ``ClassificationResult`` with typed mediavocab fields.
    """
    combined    = f"{title} {description}".strip()
    channel_set = {t.lower() for t in (channel_tags or [])}

    result = ClassificationResult()
    season = _TV_EPISODE_RE.search(title) or _numbered_season_re().search(title)

    # ------------------------------------------------------------------
    # 1. Live stream
    # ------------------------------------------------------------------
    if is_live:
        if _match("live_news_keywords", combined, lang):
            result.media_type       = MediaType.TV
            result.programme_format = ProgrammeFormat.NEWS
            result.confidence = 0.85
            return result

        if _match("live_radio_keywords", combined, lang) or "radio" in channel_set:
            result.media_type = MediaType.RADIO
            result.confidence = 0.85
            return result

        # Check for radio keywords (station name patterns) before sport
        if (_FM_STATION_RE.search(title) or _RADIO_NAME_RE.search(title)
                or re.search(r'\b(fm|mhz|radio)\b', combined, re.IGNORECASE)) or any(
                map(_is_am_station, (title, description))):
            result.media_type = MediaType.RADIO
            result.confidence = 0.75
            return result

        if _match("sport_keywords", combined, lang) or "sport" in channel_set or "sports" in channel_set:
            result.media_type       = MediaType.TV
            result.programme_format = ProgrammeFormat.SPORTS
            result.confidence = 0.80
            return result

        # A live stream is not by itself a TV channel: a weak guess.
        result.media_type = MediaType.TV
        result.confidence = 0.70 if _names_a_channel(title) else 0.50
        return result

    # ------------------------------------------------------------------
    # 2. Podcast
    # ------------------------------------------------------------------
    if is_podcast or "podcast" in channel_set:
        result.media_type = MediaType.PODCAST
        result.confidence = 0.90
        return result

    # Anime check before podcast — "anime episode" should not become a podcast
    if _match("anime_keywords", combined, lang) or "anime" in channel_set:
        result.media_type = MediaType.SHORT_FILM if length and length < _SHORT_FILM_MAX else MediaType.MOVIE
        result.add_genre("anime")
        result.confidence = 0.82
        return result

    if _is_podcast(combined, season, lang) and not _match("movie_keywords", combined, lang):
        result.media_type = MediaType.PODCAST
        result.confidence = 0.70
        return result

    # ------------------------------------------------------------------
    # 3. News
    # ------------------------------------------------------------------
    if _match("live_news_keywords", combined, lang) or "news" in channel_set:
        result.media_type       = MediaType.TV
        result.programme_format = ProgrammeFormat.NEWS
        result.confidence = 0.75
        return result

    # ------------------------------------------------------------------
    # 4. Sport
    # ------------------------------------------------------------------
    if _match("sport_keywords", combined, lang) or "sport" in channel_set or "sports" in channel_set:
        result.media_type       = MediaType.TV
        result.programme_format = ProgrammeFormat.SPORTS
        result.confidence = 0.75
        return result

    # ------------------------------------------------------------------
    # 5. TV episode (structural: S01E01 pattern)
    # ------------------------------------------------------------------
    if season or _TV_EPISODE_RE.search(combined) or _match("tv_episode_keywords", _SEASON_YEAR_RE.sub("", combined), lang):
        result.media_type = MediaType.EPISODIC_SERIES
        result.confidence = 0.80
        # Continue to detect content_form / genres below

    # ------------------------------------------------------------------
    # 6. Behind-the-scenes / reaction / supplement (before trailer so
    #    "reacting to the trailer" → REACTION not TRAILER)
    # ------------------------------------------------------------------
    if _match("behind_the_scenes_keywords", combined, lang):
        result.content_form = ContentForm.BEHIND_SCENES
        result.confidence = 0.82
        return result

    if _is_reaction(title, lang):
        result.content_form = ContentForm.REACTION
        result.confidence = 0.78
        return result

    # ------------------------------------------------------------------
    # 7. Trailer / teaser
    # ------------------------------------------------------------------
    if (_trailer_re().search(_NOT_A_TRAILER_RE.sub("", combined))
            or _is_avance(title, season)):
        result.content_form = ContentForm.TRAILER
        # Keep whatever media_type was already set (or leave None)
        result.confidence = 0.88
        return result

    if _match("clip_keywords", title, lang):
        result.content_form = ContentForm.EXCERPT
        result.confidence = 0.88
        return result

    # ------------------------------------------------------------------
    # 8. Music video
    # ------------------------------------------------------------------
    if _match("music_video_keywords", combined, lang) or (
            _LYRICS_RE.search(title) and not _talk_re().search(title)) or is_official_artist:
        result.media_type = MediaType.MUSIC_VIDEO
        result.confidence = 0.88 if is_official_artist else 0.80
        _detect_music_genres(combined, result, lang)
        return result

    if "music" in channel_set and (length == 0 or length <= _SHORT_FILM_MAX):
        result.media_type = MediaType.MUSIC_VIDEO
        result.confidence = 0.65
        _detect_music_genres(combined, result, lang)
        return result

    # ------------------------------------------------------------------
    # 9. Concert film
    # ------------------------------------------------------------------
    if _match("concert_keywords", combined, lang) or "concert" in channel_set:
        result.media_type       = MediaType.MOVIE
        result.programme_format = ProgrammeFormat.CONCERT
        result.confidence = 0.80
        _detect_music_genres(combined, result, lang)
        return result

    # ------------------------------------------------------------------
    # 11. Stand-up comedy
    # ------------------------------------------------------------------
    if _match("stand_up_keywords", combined, lang) or "stand-up" in channel_set or "comedy" in channel_set:
        result.media_type       = MediaType.MOVIE
        result.programme_format = ProgrammeFormat.STAND_UP
        result.add_genre("comedy")
        result.confidence = 0.82
        return result

    # ------------------------------------------------------------------
    # 12. Documentary
    # ------------------------------------------------------------------
    if _match("documentary_keywords", combined, lang) or "documentary" in channel_set or "docs" in channel_set:
        result.media_type       = MediaType.MOVIE
        result.programme_format = ProgrammeFormat.DOCUMENTARY
        result.confidence = 0.80
        return result

    # ------------------------------------------------------------------
    # 13. Gaming
    # ------------------------------------------------------------------
    if _match("gaming_keywords", combined, lang) or "gaming" in channel_set or "games" in channel_set:
        result.media_type = MediaType.GAME
        result.confidence = 0.78
        return result

    # ------------------------------------------------------------------
    # 14. Audiobook
    # ------------------------------------------------------------------
    if _match("audiobook_keywords", combined, lang) or "audiobooks" in channel_set:
        result.media_type = MediaType.AUDIOBOOK
        result.confidence = 0.85
        return result

    # A full album, when no word above names a kind. A length is a weaker sign.
    if (result.media_type is None and _FULL_ALBUM_RE.search(title) and not _talk_re().search(title)
            and not _match("short_film_keywords", combined, lang)
            and not _match("movie_keywords", combined, lang)
            and not _names_a_station(title)):
        result.media_type = MediaType.MUSIC
        result.confidence = 0.85
        _detect_music_genres(combined, result, lang)
        return result

    # ------------------------------------------------------------------
    # 15. Short film (keyword or duration ≤ 60 min, only if not episodic)
    # ------------------------------------------------------------------
    if result.media_type != MediaType.EPISODIC_SERIES:
        if _match("short_film_keywords", combined, lang):
            result.media_type = MediaType.SHORT_FILM
            result.confidence = 0.78
            return result

        if 0 < length <= _SHORT_FILM_MAX and not _match("movie_keywords", combined, lang):
            result.media_type = MediaType.SHORT_FILM
            result.confidence = 0.55
            return result

    # ------------------------------------------------------------------
    # 16. Full movie (keyword or duration ≥ 60 min, only if not episodic)
    # ------------------------------------------------------------------
    if result.media_type != MediaType.EPISODIC_SERIES:
        if _match("movie_keywords", combined, lang):
            result.media_type = MediaType.MOVIE
            result.confidence = 0.82
            return result

        if length >= _MOVIE_MIN:
            result.media_type = MediaType.MOVIE
            result.confidence = 0.60
            return result

    # ------------------------------------------------------------------
    # 17. Already classified as EPISODIC_SERIES from step 5
    # ------------------------------------------------------------------
    if result.media_type == MediaType.EPISODIC_SERIES:
        return result

    # ------------------------------------------------------------------
    # 18. A station name, or nothing
    # ------------------------------------------------------------------
    if _names_a_station(title):
        result.media_type = MediaType.RADIO
        result.confidence = 0.75
        return result

    result.confidence = 0.0
    return result


# ---------------------------------------------------------------------------
# Genre helpers
# ---------------------------------------------------------------------------

# Genre -> the words that name it. A word such as "Therapy" must not match "rap",
# so compounds are listed.
_MUSIC_GENRE_WORDS = {
    "rock": ("rock", "rockabilly", "glamrock", "hardrock", "indierock", "krautrock",
             "poprock", "postrock", "punkrock", "rocknroll"),
    "metal": ("metal", "metalcore", "blackmetal", "deathmetal", "heavymetal", "numetal",
              "powermetal"),
    "jazz": ("jazz", "jazzy", "acidjazz", "nujazz"),
    "classical": ("classical",),
    "hip_hop": ("hip hop", "hip-hop", "hip_hop", "rap", "rapper", "rappers", "rapping",
                "trap"),
    "rnb": ("r&b",),
    "soul": ("soul", "soulful", "neosoul"),
    "funk": ("funk", "funky", "afrofunk", "electrofunk"),
    "disco": ("disco", "eurodisco", "italodisco", "nudisco"),
    "pop": ("pop", "afropop", "britpop", "cpop", "dancepop", "dreampop", "electropop", "europop",
            "indiepop", "jpop", "kpop", "poppunk", "poprock", "synthpop",
            "technopop"),
    "indie": ("indie", "indiepop", "indierock", "indietronica"),
    "folk": ("folk", "folktronica", "neofolk", "turbofolk"),
    "blues": ("blues", "bluesy"),
    "country": ("country",),
    "reggae": ("reggae", "reggaeton"),
    "latin": ("latin", "latina", "latinas", "latino", "latinos"),
    "electronic": ("electronic", "electronica"),
    "house": ("house", "deephouse", "microhouse", "techhouse"),
    "techno": ("techno", "hardtechno", "technopop"),
    "trance": ("trance", "psytrance"),
    "dubstep": ("dubstep",),
    "drum_and_bass": ("drum and bass",),
    "punk": ("punk", "poppunk", "postpunk", "punkrock"),
    "ambient": ("ambient",),
}
_MUSIC_GENRE_RES = {
    # "_" separates words here: "indie_pop".
    genre: re.compile(rf"(?<![^\W_])(?:{'|'.join(map(re.escape, words))})(?![^\W_])")
    for genre, words in _MUSIC_GENRE_WORDS.items()
}


def _detect_music_genres(text: str, result: ClassificationResult,
                          lang: Optional[str]) -> None:
    low = text.lower()
    for genre, words_re in _MUSIC_GENRE_RES.items():
        if words_re.search(low):
            result.add_genre(genre)


def extract_tags(title: str, description: str = "",
                 lang: Optional[str] = None) -> List[str]:
    """Extract orthogonal content tags from title + description.

    Returns a list of KNOWN_GENRES values present in the text. Unlike
    ``classify_video``, this does not pick a single MediaType — it
    collects all genre signals regardless of priority.

    Useful for enriching ``Work.content_genres`` from scraped text.
    """
    from mediavocab.taxonomy.genre import KNOWN_GENRES
    combined = f"{title} {description}".lower()
    found = []
    for genre in sorted(KNOWN_GENRES):
        # Match on word boundaries using the genre value (underscores → spaces)
        pattern = genre.replace("_", r"[\s\-_]")
        if re.search(rf"\b{pattern}\b", combined, re.IGNORECASE):
            found.append(genre)
    return found
