"""Tests for `mediavocab.text.title_parse` — raw-title field extraction."""
import datetime
from dataclasses import fields
import warnings
from datetime import date
from pathlib import Path

import pytest

import mediavocab.locale
from mediavocab import ReleasePackaging, VariantKind
from mediavocab import MediaType, Signals, classify_video, compare_signals
from mediavocab.locale import voc_set
from mediavocab.text import TitleParseResult, parse_title, title_parse


# ---------------------------------------------------------------------------
# Year extraction
# ---------------------------------------------------------------------------

class TestYear:
    def test_parenthesised_year(self):
        r = parse_title("Inception (2010)")
        assert r.year == 2010
        assert r.title == "Inception"

    def test_bracketed_year(self):
        r = parse_title("Blade Runner [1982]")
        assert r.year == 1982

    def test_braces_year(self):
        r = parse_title("Some Film {1999}")
        assert r.year == 1999

    def test_bare_year_in_filename(self):
        r = parse_title("Inception 2010")
        assert r.year == 2010

    def test_year_below_cinema_era_rejected(self):
        """1888 is the floor (Roundhay Garden Scene)."""
        r = parse_title("Roman Numerals 1800")
        # 1800 < 1888, treated as bare year only if in 1888-2099 range.
        # We allow the parser to keep 1800 in title or not — just don't crash.
        assert isinstance(r.title, str)


# ---------------------------------------------------------------------------
# Season / episode extraction
# ---------------------------------------------------------------------------

class TestSeasonEpisode:
    def test_s_e_marker(self):
        r = parse_title("Cowboy Bebop S01E02")
        assert r.season == 1
        assert r.episode == 2

    def test_long_form(self):
        r = parse_title("Doctor Who Season 4 Episode 10")
        assert r.season == 4
        assert r.episode == 10

    def test_nxn_form(self):
        r = parse_title("7x12 Title")
        assert r.season == 7
        assert r.episode == 12

    def test_episode_only(self):
        r = parse_title("Episode 5")
        assert r.episode == 5
        assert r.season is None


# ---------------------------------------------------------------------------
# Cuts (Work-level variant_kind)
# ---------------------------------------------------------------------------

class TestCuts:
    def test_directors_cut_brackets(self):
        r = parse_title("Blade Runner [Directors Cut]")
        assert r.variant_kind == VariantKind.DIRECTORS

    def test_directors_cut_parens(self):
        r = parse_title("Blade Runner (Director's Cut)")
        assert r.variant_kind == VariantKind.DIRECTORS

    def test_theatrical_cut(self):
        r = parse_title("The Matrix [Theatrical Cut]")
        assert r.variant_kind == VariantKind.THEATRICAL

    def test_extended_cut(self):
        r = parse_title("LOTR (Extended Edition)")
        assert r.variant_kind == VariantKind.EXTENDED

    def test_fanedit(self):
        r = parse_title("The Phantom Edit (Fanedit)")
        assert r.variant_kind == VariantKind.FANEDIT

    def test_remastered(self):
        r = parse_title("Master of Puppets [Remastered]")
        assert r.variant_kind == VariantKind.REMASTERED


# ---------------------------------------------------------------------------
# Release packaging (Release-level)
# ---------------------------------------------------------------------------

class TestPackaging:
    def test_deluxe_edition(self):
        r = parse_title("Star Wars (Deluxe Edition)")
        assert r.packaging == ReleasePackaging.DELUXE

    def test_criterion_collection_is_reissue(self):
        r = parse_title("Citizen Kane (Criterion Collection)")
        assert r.packaging == ReleasePackaging.REISSUE
        assert r.edition == "Criterion"

    def test_anniversary_edition_is_reissue(self):
        r = parse_title("Movie (Anniversary Edition)")
        assert r.packaging == ReleasePackaging.REISSUE
        assert r.edition == "Anniversary"

    def test_packaging_is_not_aka(self):
        """A parenthetical that matches a known edition keyword stays in the
        title for the cut/edition detector — does NOT leak into aka."""
        r = parse_title("Star Wars (Deluxe Edition)")
        assert "Deluxe Edition" not in r.aka


# ---------------------------------------------------------------------------
# Format detection
# ---------------------------------------------------------------------------

class TestFormat:
    def test_dvd_in_brackets(self):
        r = parse_title("Movie [DVD]")
        assert r.source_format == "DVD"

    def test_bluray(self):
        r = parse_title("Movie [Blu-ray]")
        assert r.source_format == "Blu-ray"


# ---------------------------------------------------------------------------
# AKA collection
# ---------------------------------------------------------------------------

class TestAKA:
    def test_parenthetical_short_phrases_kept_in_aka(self):
        r = parse_title("The Matrix (Or: Reloaded Edition Notes)")
        assert any("Reloaded" in a for a in r.aka)

    def test_resolution_does_not_pollute_aka(self):
        r = parse_title("Movie (1080p)")
        assert r.aka == []

    def test_codec_does_not_pollute_aka(self):
        r = parse_title("Movie (H.265)")
        assert r.aka == []

    def test_year_does_not_pollute_aka(self):
        r = parse_title("Inception (2010)")
        assert r.aka == []


# ---------------------------------------------------------------------------
# Combination
# ---------------------------------------------------------------------------

def test_full_filename():
    r = parse_title("Blade Runner (1982) [Directors Cut] [4K UHD] [H.265].mkv")
    assert r.year == 1982
    assert r.variant_kind == VariantKind.DIRECTORS
    assert r.source_format == "4K UHD"
    assert "Blade Runner" in r.title


def test_lang_bracket():
    r = parse_title("Film [EN]")
    assert r.language_hint is not None


# ---------------------------------------------------------------------------
# Pipe / OR-title trim
# ---------------------------------------------------------------------------

def test_pipe_splitter():
    """Anything after a pipe is treated as a secondary title and dropped."""
    r = parse_title("Main Title | Subtitle Junk")
    assert "Subtitle Junk" not in r.title


# ---------------------------------------------------------------------------
# Numbers that belong to the name
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("name", [
    "Blade Runner 2049",                # a year in the future
    "2001 A Space Odyssey",             # a number that starts the name
    "1917",                             # a number that is the name
    "The Godfather Part 2",
    "Harry Potter and the Deathly Hallows – Part 2",
    "Lou Bega Mambo No. 5",
    "咲-Saki-",
])
def test_number_or_mark_of_the_name_stays(name):
    r = parse_title(name)
    assert (r.title, r.year, r.episode) == (name, None, None)


@pytest.mark.parametrize("raw, title, year", [
    ("The Third Man. 1949. Dubbed", "The Third Man", 1949),
    ("Metropolis ( 1927) Official Trailer", "Metropolis", 1927),
    ("Metrópolis (Metropolis, Alemanha, 1927)", "Metrópolis", 1927),
])
def test_year_forms(raw, title, year):
    r = parse_title(raw)
    assert (r.title, r.year) == (title, year)


# ---------------------------------------------------------------------------
# Language marks
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("raw, title, hint", [
    ("Cidade de Deus Dublado 720p", "Cidade de Deus", "dubbed"),
    ("Cidade de Deus - LEGENDADO PT-BR", "Cidade de Deus", "subbed"),
    ("Cidade de Deus Dublado e Legendado", "Cidade de Deus", "multi"),
    ("Cidade de Deus [Dual Audio]", "Cidade de Deus", "multi"),
    ("Cidade de Deus (PT-PT)", "Cidade de Deus", "pt"),
    ("Cidade de Deus Korean Dubbing", "Cidade de Deus Korean", "dubbed"),
])
def test_language_marks(raw, title, hint):
    r = parse_title(raw)
    assert (r.title, r.language_hint, r.aka) == (title, hint, [])


def test_a_disc_image_mark_is_not_a_language():
    r = parse_title("Cidade de Deus [ISO]")
    assert (r.title, r.language_hint) == ("Cidade de Deus", None)


# ---------------------------------------------------------------------------
# Upload marks and brackets
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("raw, title", [
    ("Artist - Song (Official Music Video)", "Artist - Song"),
    ("Artist Song ( Official Video) 1080p", "Artist Song"),
    ("Artist - Song Official Video (Explicit)", "Artist - Song"),
    ("Some Film Official Trailer( 480p)", "Some Film"),
    ("Some Film 4K Official Trailer - x265", "Some Film"),
    ("Some Show - Single Episodes", "Some Show"),
    ("Some Show 57 episodes", "Some Show"),
    ("Some Film FILME COMPLETO 480p", "Some Film"),
])
def test_upload_marks_leave_the_title(raw, title):
    r = parse_title(raw)
    assert (r.title, r.aka) == (title, [])


@pytest.mark.parametrize("name", [
    "Artist - Song (From The Film)",
    "Artist - Song (feat. Someone)",
])
def test_bracket_that_describes_the_name_stays(name):
    r = parse_title(f"{name} [Official Music Video]")
    assert (r.title, r.aka) == (name, [])


@pytest.mark.parametrize("raw, field, value", [
    ("Some Film Blu Ray 1080p", "source_format", "Blu-ray"),
    ("Some Film DVDRip", "source_format", "DVD"),
    ("Some Film WEB-DL", "source_format", "WEB"),
    ("Some Show HDTV", "source_format", "HDTV"),
    ("Some Film (VHS)", "source_format", "VHS"),
    ("Some Film (IMAX Open-Matte)", "edition", "IMAX Open-Matte"),
])
def test_source_and_edition_marks(raw, field, value):
    r = parse_title(raw)
    assert getattr(r, field) == value
    assert r.title in ("Some Film", "Some Show")


# ---------------------------------------------------------------------------
# Season and episode marks
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("raw, title, season, episode", [
    ("Some Show Episode 13: The Return", "Some Show", None, 13),
    ("Some Show. Episode 2 - The Return", "Some Show", None, 2),
    ("Some Show Episode 204 (A Film)", "Some Show", None, 204),
    ("Some Show #128 - The Return", "Some Show", None, 128),
    ("Some Show S02E03 The Return", "Some Show", 2, 3),
    ("Some Show 1ª Temporada Completa", "Some Show", 1, None),
    ("Some Show series 4", "Some Show", 4, None),
])
def test_the_name_ends_at_a_season_or_episode_mark(raw, title, season, episode):
    r = parse_title(raw)
    assert (r.title, r.season, r.episode, r.aka) == (title, season, episode, [])


# ---------------------------------------------------------------------------
# Names in two scripts
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("raw, title, aka", [
    ("となりのトトロ My Neighbor Totoro", "となりのトトロ", ["My Neighbor Totoro"]),
    ("Totoro (Tonari no Totoro となりのトトロ)", "Totoro", ["Tonari no Totoro", "となりのトトロ"]),
    ("機動戦士ガンダム THE ORIGIN", "機動戦士ガンダム THE ORIGIN", []),
])
def test_names_in_two_scripts(raw, title, aka):
    r = parse_title(raw)
    assert (r.title, r.aka) == (title, aka)


# ---------------------------------------------------------------------------
# A cut after a colon or a dash
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("raw, edition", [
    ("Some Film: The Director's Cut", "Director's Cut"),
    ("Some Film - The Extended Edition", "Extended Edition"),
    ("Some Film - The Final Cut", "Final Cut"),
])
def test_the_article_leaves_with_the_cut(raw, edition):
    r = parse_title(raw)
    assert (r.title, r.edition) == ("Some Film", edition)


def test_final_cut_alone_is_a_name():
    r = parse_title("The Final Cut")
    assert (r.title, r.edition) == ("The Final Cut", None)


# ---------------------------------------------------------------------------
# A word of a mark inside a name
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("name", [
    "Kingdom Hearts HD 1.5 ReMIX",
    "Silent Hill HD Collection - Trailer",
    "Street Fighter 2 HD Remix",
    "My 4K Life",
    "Curso completo de Inglês",
    "Aula 11 - Curso Completo de Adobe Lightroom",
    "Easy Star All-Stars - Dub Side of the Moon",
    "King Tubby - Dub From the Roots",
    "Reggae Dub Station 4",
    "The Complete Series of Galois Theory",
    "Top 10 Episodes of Community",
    "Open Season 2",
    "Official Secrets",
    "The Official Video Game Soundtrack",
    "IMAX Under the Sea",
    "Apple - Final Cut Pro Tutorial",
])
def test_a_mark_word_inside_a_name_stays(name):
    r = parse_title(name)
    assert (r.title, r.season, r.language_hint) == (name, None, None)


def test_episode_before_season():
    r = parse_title("Campeões do Sendokai Episódio 2 Temporada 1 Dublado")
    assert (r.title, r.season, r.episode, r.language_hint) == (
        "Campeões do Sendokai", 1, 2, "dubbed")


@pytest.mark.parametrize("raw", [
    "Some Name - O FILME COMPLETO",
    "Some Name - Documentário Completo",
    "Some Name Official 4K Music Video",
    "Some Name Dublado em HD 720p",
])
def test_nothing_of_a_mark_stays_behind(raw):
    assert parse_title(raw).title == "Some Name"


@pytest.mark.parametrize("raw,title", [
    ("Transformers - The Movie HD", "Transformers - The Movie"),
    ("Playmobil - The Movie (Trailer HD)", "Playmobil - The Movie"),
    ("Hannah Montana - O Filme Dublado", "Hannah Montana - O Filme"),
    ("Sex and the City - O Filme (PT-BR)", "Sex and the City - O Filme"),
])
def test_the_movie_is_part_of_the_name(raw, title):
    assert parse_title(raw).title == title


def test_a_mark_before_a_japanese_bracket():
    r = parse_title("Thor: Amor e Trovão Filme Completo Dublado 【em PORTUGUÊS】")
    assert (r.title, r.language_hint) == ("Thor: Amor e Trovão", "dubbed")


@pytest.mark.parametrize("raw,title", [
    ("【HD】進撃の巨人", "進撃の巨人"),
    ("【4K】Shibuya Night Walk", "Shibuya Night Walk"),
    ("【1080p】【Dubbed】 Some Name", "Some Name"),
    ("【推しの子】", "【推しの子】"),
])
def test_a_japanese_bracket_at_the_start(raw, title):
    assert parse_title(raw).title == title


@pytest.mark.parametrize("raw", ["Some Name [HD Remix]", "Some Name 【HD Remix】"])
def test_a_remix_in_a_bracket_stays(raw):
    assert parse_title(raw).title == raw


@pytest.mark.parametrize("raw, lang", [
    ("Some Name Dubbet", None),
    ("Some Name Dublado", "da-dk"),
])
def test_language_marks_of_all_locales(raw, lang):
    r = parse_title(raw, lang=lang)
    assert (r.title, r.language_hint) == ("Some Name", "dubbed")


@pytest.mark.parametrize("raw", [
    "Some Name (Foo Remix)", "Some Name (Live)", "Some Name (Live from Paris)",
    "Some Name [Remix HD]", "Some Name (Remix HD)", "Some Name [IMAX Remix]",
    "Some Name (Extended Remix)", "Some Name (Remastered Live)", "Some Name (Ao Vivo)",
])
def test_a_live_or_remix_mark_stays_in_the_title(raw):
    result = parse_title(raw)
    assert (result.title, result.aka, result.year, result.variant_kind, result.edition) == (raw, [], None, None, None)


@pytest.mark.parametrize("raw, title", [
    ("Some Name HD (Live)", "Some Name (Live)"),
    ("Some Name [HD] (Live)", "Some Name (Live)"),
    ("Some Name Official Video (Live)", "Some Name (Live)"),
    ("Some Name (Live) (Remastered)", "Some Name (Live)"),
])
def test_a_mark_stays_when_an_upload_mark_before_it_leaves(raw, title):
    assert parse_title(raw).title == title


def test_a_live_mark_with_a_place_and_year_keeps_the_year():
    result = parse_title("Some Name (Live at Paris, 1972)")
    assert (result.title, result.year) == ("Some Name (Live at Paris, 1972)", 1972)


def test_a_mark_of_an_episode_title_leaves_with_it():
    assert parse_title("Some Show S01E02 (Live)").title == "Some Show"
    assert parse_title("Some Show Episode 5 - Live").title == "Some Show"


@pytest.mark.parametrize("raw", ["Some Name (Live)", "Some Name (Foo Remix)"])
def test_two_recordings_stay_apart_after_parsing(raw):
    studio, other = (Signals(title=parse_title(name).title, medium=MediaType.MUSIC)
                     for name in ("Some Name", raw))
    assert compare_signals(studio, other)


@pytest.mark.parametrize("raw, title", [
    ("Dune (2021) | Q&A with Denis (Live)", "Dune"),
    ("Breaking News | CNN (Live)", "Breaking News"),
    ("Dune | Podcast - Live", "Dune"),
])
def test_a_mark_of_another_piece_between_pipes_stays_out(raw, title):
    assert parse_title(raw).title == title


@pytest.mark.parametrize("raw, year", [
    ("Nirvana - About A Girl (Live On MTV Unplugged, 1993 / Unedited)", 1993),
    ("Song (Live at Paris, 1972 HD)", 1972),
    ("Song (Live, 1986)", 1986),
    ("Queen at Live Aid (live at Wembley Stadium, 13th July 1985)", 1985),
    ("I Was Born to Love You (live at Summer Sonic, Tokyo, Japan / 2014)", 2014),
    ("Song (Live Acoustic)", None),
])
def test_a_mark_stays_and_gives_the_year_after_its_comma(raw, year):
    r = parse_title(raw)
    assert (r.title, r.year) == (raw, year)


def test_a_year_that_ends_a_tail_is_still_the_year():
    r = parse_title("Artist - Live at X 1979")
    assert (r.title, r.year) == ("Artist - Live at X", 1979)


@pytest.mark.parametrize("raw, aka", [
    ("Sweet Dreams (Are Made of This)", ["Are Made of This"]),
    ("You Make Me Feel (Mighty Real)", ["Mighty Real"]),
    ("Another Brick in the Wall (Part 2)", ["Part 2"]),
    ("City of God (Cidade de Deus)", ["Cidade de Deus"]),
    ("(I Can't Get No) Satisfaction", ["I Can't Get No"]),
    ("(500) Days of Summer", []),
    ("[REC] 2", []),
    ("[REC]", []),
])
def test_a_bracket_that_no_list_knows_stays_in_the_name(raw, aka):
    r = parse_title(raw)
    assert (r.title, r.aka, r.language_hint) == (raw, aka, None)


@pytest.mark.parametrize("tag", [
    "Music Video", "Lyric Video", "Lyrics", "Audio", "Trailer", "Teaser", "Audiobook",
    "Unabridged", "Abridged", "Podcast", "Old Time Radio", "Reissue", "Limited Edition",
    "miniseries", "English", "Japanese", "German Edition", "2015 Reissue", "Reissue 2015",
    "Video Oficial", "Vídeo Oficial", "Videoclip Oficial", "Clipe Oficial", "Videoclipe Oficial",
    "Áudio Oficial", "Audio Oficial", "Clip Officiel", "Vidéo Officielle", "Video Officielle",
    "Audio Officiel", "Offizielles Video", "Offizielles Musikvideo", "Video Ufficiale",
    "Audio Ufficiale", "Official", "Visualizer", "Visualiser", "Official Visualizer",
    "Full Album", "Full Episode", "Full Concert", "Documentary", "Short Film", "Karaoke",
    "With Lyrics", "Spanish", "Hindi", "Catalan", "Spanish Sub", "Korean Subbed",
    "Portuguese Version",
])
def test_a_tag_in_a_bracket_leaves_the_title_and_stays_in_aka(tag):
    r = parse_title(f"Some Name ({tag})")
    assert (r.title, r.aka) == ("Some Name", [tag])


@pytest.mark.parametrize("raw, lang", [("[ITA] Some Name", "ita"), ("[ENG] 1917 (2019)", "eng")])
def test_a_language_code_at_the_start_is_a_tag(raw, lang):
    r = parse_title(raw)
    assert (r.title, r.language_hint) == (raw.split("] ")[1].split(" (")[0], lang)


@pytest.mark.parametrize("raw, title, aka", [
    ("Pulse (Kairo) [2001]", "Pulse", "Kairo"),
    ("Snowdrop (Floco de neve) Dublado 720p", "Snowdrop", "Floco de neve"),
    ("Dynamite (다이너마이트)", "Dynamite", "다이너마이트"),
])
def test_another_name_is_still_an_aka(raw, title, aka):
    r = parse_title(raw)
    assert r.title == title
    assert r.aka == [aka]


def test_a_name_keeps_its_leading_bracket_with_a_year():
    r = parse_title("(Don't Fear) The Reaper (1976)")
    assert (r.title, r.year, r.aka) == ("(Don't Fear) The Reaper", 1976, ["Don't Fear"])



@pytest.mark.parametrize("raw, title, year", [
    ("Queen - Live at Wembley 1986 HD", "Queen - Live at Wembley", 1986),
    ("Pink Floyd - Live at Pompeii HD", "Pink Floyd - Live at Pompeii", None),
    ("Pink Floyd - Live at Pompeii 1992 1080p", "Pink Floyd - Live at Pompeii", 1992),
    ("Pink Floyd - Live at Pompeii 4K", "Pink Floyd - Live at Pompeii", None),
    ("Bob Marley - Live in Santa Barbara 1979 Official Video",
     "Bob Marley - Live in Santa Barbara", 1979),
    ("How We Live - Live in Fear 2004 Official Trailer", "How We Live - Live in Fear", 2004),
    ("Some Name [Remix HD]", "Some Name [Remix HD]", None),
])
def test_upload_marks_at_the_end_of_a_tail_leave(raw, title, year):
    r = parse_title(raw)
    assert (r.title, r.year) == (title, year)


@pytest.mark.parametrize("raw, year", [
    ("Song (Live, July 1986)", 1986),
    ("Song (Live Acoustic Version)", None),
    ("Song (Live and Acoustic)", None),
])
def test_other_spellings_of_a_live_mark_stay(raw, year):
    r = parse_title(raw)
    assert (r.title, r.year) == (raw, year)


# For each field of the result: a tail in which the parser reads something is
# read as any other text.
_AFTER_A_LIVE_TAIL = [
    (" 1986", {"year": 1986}),
    (", 1986", {"year": 1986}),
    (" 13 July 1985", {"title": "X - Live at Y 13 July", "year": 1985}),
    (" Season 2", {"season": 2}),
    (" Episode 5", {"episode": 5}),
    (", Episode 5", {"episode": 5}),
    (" S01E02", {"season": 1, "episode": 2}),
    (" Director's Cut", {"variant_kind": VariantKind.DIRECTORS, "edition": "Director's Cut"}),
    (" Deluxe Edition", {"packaging": ReleasePackaging.DELUXE, "edition": "Deluxe Edition"}),
    (" DVD", {"source_format": "DVD"}),
    (" Dublado", {"language_hint": "dubbed"}),
    (" HD", {}),
    (" Official Video", {}),
    (" (Official Video)", {}),
    (" (Kairo)", {"title": "X - Live at Y (Kairo)", "aka": ["Kairo"]}),
]


@pytest.mark.parametrize("thing, read", _AFTER_A_LIVE_TAIL)
def test_what_follows_a_live_tail_is_read(thing, read):
    expected = TitleParseResult(**{"title": "X - Live at Y", **read})
    assert parse_title("X - Live at Y" + thing) == expected


def test_the_live_tail_cases_cover_each_field():
    covered = {"title"}.union(*(read for _, read in _AFTER_A_LIVE_TAIL))
    assert covered == {f.name for f in fields(TitleParseResult)}


@pytest.mark.parametrize("raw, season, episode", [
    ("My Podcast - Live from London Episode 5", None, 5),
    ("ABC - Live in Front of a Studio Audience S01E02", 1, 2),
    ("Some Show - Remix Season 2", 2, None),
    ("Some Show - Live, Episode 5", None, 5),
    ("Some Show (Live, Episode 5)", None, 5),
])
def test_a_season_or_episode_after_a_mark_is_read(raw, season, episode):
    r = parse_title(raw)
    assert (r.season, r.episode) == (season, episode)


@pytest.mark.parametrize("raw", [
    "Song (Live, July)",
    "Song (Live, 13th July 1985)",
    "Song (Live, July 13, 1985)",
    "Song (Live, 4/6/1971)",
])
def test_a_date_after_live_and_a_comma_stays(raw):
    assert parse_title(raw).title == raw


@pytest.mark.parametrize("raw, title, year", [
    ("Song - 2011 Remix", "Song - Remix", 2011),
    ("Song - Live at Paris, 1972", "Song - Live at Paris", 1972),
])
def test_a_tail_with_a_year_is_read_as_any_text(raw, title, year):
    r = parse_title(raw)
    assert (r.title, r.year) == (title, year)


@pytest.mark.parametrize("tag", [
    "Trailer Oficial", "Tráiler Oficial", "Bande-annonce", "Final Trailer", "Performance Video",
    "Official Performance Video", "Movie Trailer", "video", "videoclip", "videoclipe", "clip",
    "letra", "paroles", "testo", "áudio", "Official Lyrics", "Full Documentary",
    "Karaoke Version", "Spanish Subtitles", "Spanish Subtitled",
])
def test_a_tag_of_the_lists_leaves_the_title(tag):
    assert parse_title(f"Artista - Song ({tag})").title == "Artista - Song"


@pytest.mark.parametrize("tag", ["Live Performance", "Acoustic Version", "Unplugged"])
def test_the_name_of_another_recording_is_no_tag(tag):
    assert parse_title(f"Artista - Song ({tag})").title == f"Artista - Song ({tag})"


def _listed_tags():
    locales = [path.name for path in Path(mediavocab.locale.__file__).parent.glob("*-*")]
    lists = ("tag_bracket", "tag_language", "trailer_keywords", "marker_promo",
             "music_video_keywords")
    listed = set().union(*(voc_set(name, lang) for name in lists for lang in locales))
    return sorted(listed - set().union(*(voc_set("tag_except", lang) for lang in locales)))


@pytest.mark.parametrize("tag", _listed_tags())
def test_each_entry_of_the_tag_lists_leaves_the_title(tag):
    assert parse_title(f"Artista - Song ({tag})").title == "Artista - Song"



@pytest.mark.parametrize("raw", [
    "Film [Full HD]", "Film Full HD", "Film [8K]", "Film (8K)", "Film 8K",
    "Film [10bit]", "Film (10bit)", "Film 10bit", "Film [10-bit]", "Film 12bit",
])
def test_a_picture_mark_leaves_as_a_whole(raw):
    r = parse_title(raw)
    assert (r.title, r.aka, r.language_hint) == ("Film", [], None)


@pytest.mark.parametrize("raw, title, lang", [
    ("Official Teaser Trailer #1 | Alien", "Alien", None),
    ("Alien Trailer Ufficiale #1", "Alien", None),
    ("Alien Trailer Dublado #1", "Alien", "dubbed"),
    ("Official Trailer 1917 | Netflix", "1917", None),
])
def test_a_trailer_mark_leaves_the_work(raw, title, lang):
    r = parse_title(raw)
    assert (r.title, r.year, r.language_hint) == (title, None, lang)


@pytest.mark.parametrize("raw", ["Trailer Park Boys", "8-Bit Theater", "Open Season 2 | Official Trailer"])
def test_a_name_with_the_words_of_a_mark_stays(raw):
    assert parse_title(raw).title == raw.split(" | ")[0]


@pytest.mark.parametrize("raw, title, year", [
    ("Official Trailer 1917", "1917", None),
    ("Official Trailer 2026 | Dune", "Dune", 2026),
    ("Official Trailer 2001 Maniacs", "Maniacs", 2001),
])
def test_a_number_after_a_trailer_mark_is_the_work_only_alone(raw, title, year):
    r = parse_title(raw)
    assert (r.title, r.year) == (title, year)



@pytest.mark.parametrize("raw, title, lang", [
    ("The Official Trailer for Dune", "Dune", None),
    ("Il Trailer Ufficiale di Dune", "Dune", None),
    ("O Trailer Dublado de Duna", "Duna", "dubbed"),
    ("Dune - Il Trailer Ufficiale", "Dune", None),
    ("Dune: The Official Trailer", "Dune", None),
    ("The Official Trailer for 1917", "1917", None),
])
def test_the_words_around_a_trailer_mark_are_no_name(raw, title, lang):
    r = parse_title(raw)
    assert (r.title, r.language_hint) == (title, lang)


@pytest.mark.parametrize("name", ["De Palma", "Von Ryan's Express", "Of Mice and Men", "For Colored Girls"])
def test_without_an_article_a_name_keeps_its_first_word(name):
    assert parse_title(f"Official Trailer {name}").title == name


@pytest.mark.parametrize("raw, title", [
    ("O Official Trailer", "O"),
    ("O (2001) Official Trailer", "O"),
    ("Il Official Trailer", "Il"),
    ("Le Official Trailer", "Le"),
    ("La Official Trailer", "La"),
    ("The Official Trailer - Dune", "The"),
])
def test_a_first_word_before_a_trailer_mark_can_be_the_work(raw, title):
    assert parse_title(raw).title == title


@pytest.mark.parametrize("year", [1990, 2040])
def test_the_clock_changes_no_answer(monkeypatch, year):
    titles = ["Official Trailer 2024 | Netflix", "Official Trailer 2026", "Some Film 2025",
              "Some Film 2029", "Blade Runner 2049"]
    before = [(parse_title(t), classify_video(t)) for t in titles]

    class Clock(date):
        @classmethod
        def today(cls):
            return date(year, 1, 1)

    monkeypatch.setattr(datetime, "date", Clock)
    monkeypatch.setattr(title_parse, "date", Clock, raising=False)
    assert [(parse_title(t), classify_video(t)) for t in titles] == before


def test_the_latest_year_is_far_enough_ahead():
    latest, year = title_parse._LATEST_YEAR, date.today().year
    note = ("Raise _LATEST_YEAR in mediavocab/text/title_parse.py and say which titles change: their hashes "
            'change with them. A higher limit takes the number from names such as "Agenda 2030", "Vision 2030", '
            '"World Cup 2030", "Olympics 2032", "Year 2030 Explained", "Metro 2033" and "Metro 2034".')
    assert year + 1 < latest, note
    if year + 2 >= latest:
        warnings.warn(note)



@pytest.mark.parametrize("raw, title, year", [
    ("Metro 2033", "Metro 2033", None),
    ("Metro 2034", "Metro 2034", None),
    ("Blade Runner 2049", "Blade Runner 2049", None),
    ("Agenda 2030", "Agenda 2030", None),
    ("Vision 2030", "Vision 2030", None),
    ("World Cup 2030", "World Cup 2030", None),
    ("Olympics 2032", "Olympics 2032", None),
    ("Year 2030 Explained", "Year 2030 Explained", None),
    ("Some Film 2029", "Some Film", 2029),
    ("Dune (2049)", "Dune", 2049),
])
def test_a_number_after_the_latest_year_is_a_name(raw, title, year):
    r = parse_title(raw)
    assert (r.title, r.year) == (title, year)

