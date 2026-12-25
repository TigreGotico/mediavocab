"""Tests for ``mediavocab.models.Signals`` + companions."""
import hashlib

import pytest

from mediavocab import (
    AccessibilityKind, MediaType, PictureFormat, PlaybackType, ProgrammeFormat,
    Signals, SignalConflict, VariantKind,
)
from mediavocab.models.signals import (
    compare_signals, match_quality, merge_signals, signal_hash,
)


# ---------------------------------------------------------------------------
# compare_signals — overlapping disagreement only
# ---------------------------------------------------------------------------

def test_no_overlap_is_match():
    a = Signals(title="Inception")
    b = Signals(year=2010)
    assert compare_signals(a, b) == []


def test_title_fuzzy_below_threshold_conflicts():
    a = Signals(title="Inception")
    b = Signals(title="Interstellar")
    out = compare_signals(a, b)
    assert any(c.signal == "title" for c in out)


def test_title_fuzzy_above_threshold_matches():
    a = Signals(title="The Matrix")
    b = Signals(title="The Matrix.")  # punctuation only
    assert compare_signals(a, b) == []


def test_diacritic_fold_in_title():
    assert compare_signals(Signals(title="Café"), Signals(title="cafe")) == []
    assert compare_signals(Signals(title="Pokémon"), Signals(title="Pokemon")) == []


def test_year_outside_window_conflicts():
    out = compare_signals(Signals(year=2010), Signals(year=2015))
    assert len(out) == 1
    assert out[0].signal == "year"


def test_year_inside_window_matches():
    # default YEAR_WINDOW = 1
    assert compare_signals(Signals(year=2010), Signals(year=2011)) == []


def test_runtime_uses_per_media_tolerance():
    # EPISODIC_SERIES tolerance = 30s in mediavocab; same delta MUSIC = 3s ⇒ conflict
    same_delta_episodic = compare_signals(
        Signals(runtime=2400.0, medium=MediaType.EPISODIC_SERIES),
        Signals(runtime=2425.0, medium=MediaType.EPISODIC_SERIES),
    )
    assert same_delta_episodic == []
    same_delta_music = compare_signals(
        Signals(runtime=200.0, medium=MediaType.MUSIC),
        Signals(runtime=225.0, medium=MediaType.MUSIC),
    )
    assert any(c.signal == "runtime" for c in same_delta_music)


def test_medium_mismatch_conflicts():
    out = compare_signals(
        Signals(medium=MediaType.MOVIE),
        Signals(medium=MediaType.EPISODIC_SERIES),
    )
    assert any(c.signal == "medium" for c in out)


def test_country_case_insensitive():
    assert compare_signals(Signals(country="us"), Signals(country="US")) == []
    out = compare_signals(Signals(country="US"), Signals(country="GB"))
    assert any(c.signal == "country" for c in out)


def test_variant_kind_mismatch_conflicts():
    out = compare_signals(
        Signals(variant_kind=VariantKind.DIRECTORS),
        Signals(variant_kind=VariantKind.THEATRICAL),
    )
    assert any(c.signal == "variant_kind" for c in out)


def test_fanedit_subtype_mismatch_conflicts():
    out = compare_signals(
        Signals(fanedit_subtype="fanfix"),
        Signals(fanedit_subtype="fanmix"),
    )
    assert any(c.signal == "fanedit_subtype" for c in out)


# ---------------------------------------------------------------------------
# merge_signals — first-non-empty wins; content_genres unioned
# ---------------------------------------------------------------------------

def test_merge_first_non_empty_wins():
    a = Signals(title="A", year=2010)
    b = Signals(title="B", artist="x")
    out = merge_signals(a, b)
    assert out.title == "A"
    assert out.year == 2010
    assert out.artist == "x"


def test_merge_unions_content_genres():
    a = Signals(content_genres=["anime", "horror"])
    b = Signals(content_genres=["horror", "thriller"])
    out = merge_signals(a, b)
    assert out.content_genres == ["anime", "horror", "thriller"]


def test_merge_include_variants_or():
    assert merge_signals(Signals(), Signals(include_variants=True)).include_variants is True
    assert merge_signals(Signals(), Signals()).include_variants is False


# ---------------------------------------------------------------------------
# match_quality
# ---------------------------------------------------------------------------

def test_match_quality_perfect():
    a = Signals(title="Inception", year=2010, medium=MediaType.MOVIE)
    assert match_quality(a, a) == 1.0


def test_match_quality_year_mismatch_halves():
    a = Signals(title="X", year=2010, medium=MediaType.MOVIE)
    b = Signals(title="X", year=2020, medium=MediaType.MOVIE)
    assert match_quality(a, b) == 0.5


def test_match_quality_medium_mismatch_halves():
    a = Signals(title="X", medium=MediaType.MOVIE)
    b = Signals(title="X", medium=MediaType.EPISODIC_SERIES)
    assert match_quality(a, b) == 0.5


def test_match_quality_unknown_fields_dont_penalise():
    assert match_quality(Signals(), Signals(title="X")) == 1.0


# ---------------------------------------------------------------------------
# signal_hash — stable across identical inputs, distinct across non-identical
# ---------------------------------------------------------------------------

def test_signal_hash_stable():
    a = Signals(title="Inception", year=2010, medium=MediaType.MOVIE)
    assert signal_hash(a) == signal_hash(a.model_copy(deep=True))


def test_signal_hash_distinct_on_year():
    a = Signals(title="X", year=2010)
    b = Signals(title="X", year=2011)
    assert signal_hash(a) != signal_hash(b)


def test_signal_hash_normalises_title():
    """Whitespace and case in title shouldn't affect the hash."""
    assert signal_hash(Signals(title="The Matrix")) == signal_hash(Signals(title="the   matrix"))


def test_signal_hash_distinct_on_fanedit_subtype():
    a = Signals(title="X", fanedit_subtype="fanfix")
    b = Signals(title="X", fanedit_subtype="fanmix")
    assert signal_hash(a) != signal_hash(b)


def test_signal_hash_separates_a_trailer_from_its_film():
    from mediavocab import ContentForm, MediaType, Signals, signal_hash
    film = Signals(title="Dune", year=2021, medium=MediaType.MOVIE)
    primary = film.model_copy(update={"content_form": ContentForm.PRIMARY})
    trailer = film.model_copy(update={"content_form": ContentForm.TRAILER})
    # sha1 of "dune||2021|||movie|||||||" (14 parts; no content_form part)
    assert signal_hash(film) == signal_hash(primary) == hashlib.sha1(
        b"dune||2021|||movie||||||||").hexdigest()
    assert signal_hash(trailer) == hashlib.sha1(
        b"dune||2021|||movie|||||||||trailer").hexdigest()


@pytest.mark.parametrize("spelling", ["eng", "EN", "English"])
def test_one_hash_for_one_language(spelling):
    from mediavocab import MediaType, Release, Signals, Work, signal_hash
    from mediavocab.text import release_hash, work_hash
    def hashes(lang):
        work = Work(title="Dune", media_type=MediaType.MOVIE, language=lang)
        return (signal_hash(Signals(title="Dune", language=lang)), work_hash(work),
                release_hash(Release(work=work, audio_language=lang)))
    assert hashes(spelling) == hashes("en")


def test_an_unknown_language_tag_keeps_its_hash():
    from mediavocab import MediaType, Work
    from mediavocab.text import work_hash
    assert work_hash(Work(title="Dune", media_type=MediaType.MOVIE, language="pt-BR")) == \
        hashlib.sha256("\x1f".join(
            ["dune", "movie", "primary", "", "", "pt-br"] + [""] * 7).encode()).hexdigest()


def test_merge_signals_keeps_content_form():
    from mediavocab import ContentForm, MediaType, Signals, merge_signals, signal_hash
    film = Signals(title="Dune", medium=MediaType.MOVIE)
    trailer = Signals(title="Dune", content_form=ContentForm.TRAILER)
    merged = merge_signals(film, trailer)
    assert merged.content_form == ContentForm.TRAILER
    assert signal_hash(merged) != signal_hash(film)


def test_signal_hash_reads_edition_and_source_format_as_work_hash_does():
    from mediavocab import Signals, signal_hash
    a = Signals(title="Dune", edition="Final-Cut", source_format="Blu-ray")
    b = Signals(title="Dune", edition="Final Cut", source_format="Blu ray")
    assert signal_hash(a) == signal_hash(b)


@pytest.mark.parametrize("ours, theirs", [
    ({"language": "eng"}, {"language": "en"}),
    ({"country": "US"}, {"country": "USA"}),
    ({"region": "GB"}, {"region": "UK"}),
])
def test_compare_signals_agrees_with_the_hash(ours, theirs):
    from mediavocab import Signals, compare_signals, signal_hash
    a, b = Signals(title="Dune", **ours), Signals(title="Dune", **theirs)
    assert compare_signals(a, b) == []
    assert signal_hash(a) == signal_hash(b)


@pytest.mark.parametrize("ours, theirs", [
    ({"language": "eng"}, {"language": "en"}),
    ({"country": "US"}, {"country": "USA"}),
])
def test_compare_works_agrees_with_the_hash(ours, theirs):
    from mediavocab import MediaType, Work
    from mediavocab.text import compare, work_hash
    a, b = (Work(title="Dune", media_type=MediaType.MOVIE, **kw) for kw in (ours, theirs))
    assert compare(a, b) == []
    assert work_hash(a) == work_hash(b)


def test_compare_keeps_two_countries_apart():
    from mediavocab import Signals, compare_signals
    conflicts = compare_signals(Signals(country="USA"), Signals(country="GBR"))
    assert [(c.signal, c.ours, c.theirs) for c in conflicts] == [("country", "US", "GB")]


@pytest.mark.parametrize("spelling, code", [
    ("US", "US"), ("usa", "US"), ("United States", "US"), ("UK", "GB"),
    ("GBR", "GB"), ("Great Britain", "GB"), ("South Korea", "KR"), ("Russia", "RU"),
    ("DEU", "DE"),
])
def test_one_hash_for_one_country(spelling, code):
    from mediavocab import MediaType, Release, Signals, Work, signal_hash
    from mediavocab.text import release_hash, work_hash
    def hashes(country):
        work = Work(title="Dune", media_type=MediaType.MOVIE, country=country)
        return (work_hash(work), release_hash(Release(work=work, region=country)),
                signal_hash(Signals(title="Dune", country=country, region=country)))
    assert hashes(spelling) == hashes(code)


@pytest.mark.parametrize("country", [
    "USSR", "Yugoslavia", "Czechoslovakia", "East Germany",
])
def test_a_former_country_keeps_its_hash(country):
    from mediavocab import MediaType, Work
    from mediavocab.text import work_hash
    work = Work(title="Dune", media_type=MediaType.MOVIE, country=country)
    assert work_hash(work) == hashlib.sha256("\x1f".join(
        ["dune", "movie", "primary", "", country.upper()] + [""] * 8).encode()).hexdigest()


@pytest.mark.parametrize("spelling, code", [
    ("Turkey", "TR"), ("Turkiye", "TR"), ("Ivory Coast", "CI"), ("Cote d'Ivoire", "CI"),
    ("Cape Verde", "CV"), ("Brunei", "BN"), ("Macau", "MO"), ("Palestine", "PS"),
    ("Vatican City", "VA"), ("Micronesia", "FM"), ("Falkland Islands", "FK"),
    ("Bosnia", "BA"), ("Bosnia & Herzegovina", "BA"), ("Trinidad & Tobago", "TT"),
    ("The Netherlands", "NL"), ("Holland", "NL"), ("The Bahamas", "BS"),
    ("The Gambia", "GM"), ("The Philippines", "PH"), ("St. Lucia", "LC"),
    ("St Kitts & Nevis", "KN"), ("Reunion", "RE"), ("Curacao", "CW"), ("U.S.", "US"),
    ("U.S.A.", "US"), ("U.K.", "GB"), ("DR Congo", "CD"),
    ("Democratic Republic of the Congo", "CD"), ("Republic of Ireland", "IE"),
    ("Macedonia", "MK"), ("Swaziland", "SZ"), ("Burma", "MM"), ("East Timor", "TL"),
])
def test_one_hash_for_an_everyday_country_name(spelling, code):
    from mediavocab import Signals, signal_hash
    assert signal_hash(Signals(country=spelling)) == signal_hash(Signals(country=code))


@pytest.mark.parametrize("name, key", [
    ("England", "GB"), ("Scotland", "GB"), ("Wales", "GB"), ("Northern Ireland", "GB"),
    ("Korea", ""), ("Europe", ""), ("Worldwide", ""),
])
def test_the_hash_of_a_name_that_is_no_iso_country(name, key):
    from mediavocab import Signals, signal_hash
    # 14 parts; the country is the fourth.
    assert signal_hash(Signals(country=name)) == hashlib.sha1(
        ("|||" + key + "|" * 10).encode()).hexdigest()


@pytest.mark.parametrize("field, first, second", [
    ("playback_type", PlaybackType.AUDIO, PlaybackType.VIDEO),
    ("programme_format", ProgrammeFormat.DOCUMENTARY, ProgrammeFormat.NEWS),
    ("picture_format", PictureFormat.BLACK_AND_WHITE, PictureFormat.COLOR),
])
def test_merge_keeps_the_first_set_value(field, first, second):
    empty, one, two = Signals(), Signals(**{field: first}), Signals(**{field: second})
    assert getattr(merge_signals(empty, one), field) == first
    assert getattr(merge_signals(one, two), field) == first
    assert getattr(merge_signals(two, one), field) == second


def test_merge_joins_accessibility_in_a_stable_order():
    one = Signals(accessibility=[AccessibilityKind.AUDIO_DESCRIPTION])
    two = Signals(accessibility=[AccessibilityKind.SUBTITLES, AccessibilityKind.AUDIO_DESCRIPTION])
    expected = [AccessibilityKind.AUDIO_DESCRIPTION, AccessibilityKind.SUBTITLES]
    merged = merge_signals(one, two)
    assert merged.accessibility == expected
    assert merge_signals(merged, two).accessibility == expected
    assert "accessibility" not in merge_signals(Signals(), Signals()).model_dump(exclude_unset=True)
