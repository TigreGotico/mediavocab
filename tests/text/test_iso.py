import hashlib
import json
import unicodedata

from pathlib import Path

import pytest

from mediavocab import MediaType, Signals, Work
from mediavocab.text.iso import (
    validate_language, validate_country,
    normalize_language, normalize_country,
)


def test_validate_language_alpha2():
    assert validate_language("en") == "en"
    assert validate_language("EN") == "en"


def test_validate_language_alpha3_collapses():
    assert validate_language("eng") == "en"
    assert validate_language("deu") == "de"


def test_validate_language_invalid():
    with pytest.raises(ValueError):
        validate_language("zzz")


def test_validate_country():
    assert validate_country("us") == "US"
    assert validate_country("GB") == "GB"


def test_validate_country_invalid():
    with pytest.raises(ValueError):
        validate_country("ZZ")


def test_normalize_language_full_name():
    assert normalize_language("English") == "en"
    assert normalize_language("Portuguese") == "pt"


def test_normalize_country_full_name():
    code = normalize_country("United States")
    assert code == "US"
    assert normalize_country("gb") == "GB"


# ---------------------------------------------------------------------------
# Empty / whitespace / case edge cases
# ---------------------------------------------------------------------------

def test_validate_language_empty_raises():
    with pytest.raises(ValueError, match="empty"):
        validate_language("")


def test_validate_country_empty_raises():
    with pytest.raises(ValueError, match="empty"):
        validate_country("")


def test_normalize_language_empty_raises():
    with pytest.raises(ValueError):
        normalize_language("")


def test_normalize_country_empty_raises():
    with pytest.raises(ValueError):
        normalize_country("")


def test_normalize_language_strips_whitespace():
    assert normalize_language("  en  ") == "en"
    assert normalize_language("  English  ") == "en"


def test_normalize_country_strips_whitespace():
    assert normalize_country("  US  ") == "US"
    assert normalize_country("  United States  ") == "US"


def test_normalize_language_case_insensitive_name():
    assert normalize_language("ENGLISH") == "en"
    assert normalize_language("portuguese") == "pt"


def test_normalize_country_case_insensitive_name():
    assert normalize_country("UNITED STATES") == "US"
    assert normalize_country("united kingdom") == "GB"


def test_validate_language_alpha3_variants():
    """Both bibliographic and terminological alpha-3 codes collapse to alpha-2."""
    # German: 'deu' (terminological) and 'ger' (bibliographic) both → 'de'
    assert validate_language("deu") == "de"
    # French: 'fra' / 'fre' both → 'fr'
    assert validate_language("fra") == "fr"


def test_normalize_language_alpha3_passthrough():
    """normalize_language accepts 3-letter codes and resolves to 2-letter."""
    assert normalize_language("eng") == "en"
    assert normalize_language("fra") == "fr"


def test_normalize_country_rejects_3_letter():
    """ISO 3166-1 alpha-3 is not supported — only alpha-2."""
    with pytest.raises(ValueError):
        normalize_country("USA")     # alpha-3 form not recognised by name lookup


@pytest.mark.parametrize("name, code", [
    ("Greek", "el"), ("Malay", "ms"), ("Swahili", "sw"), ("Punjabi", "pa"),
    ("Nepali", "ne"), ("Pashto", "ps"), ("Castilian", "es"), ("Flemish", "nl"),
    ("Scottish Gaelic", "gd"), ("Kyrgyz", "ky"),
])
def test_iso_639_2_english_names(name, code):
    assert normalize_language(name) == code


def test_the_tables_that_feed_the_hashes_are_frozen():
    """A change here moves stored IDs: increment NORMALISE_TITLE_VERSION."""
    from mediavocab.text import _iso_data as d

    def digest(*tables):
        return hashlib.sha256(json.dumps([sorted(t.items()) for t in tables]).encode()).hexdigest()

    assert digest(d.LANGUAGES_639_1, d.LANG_3_TO_1, d.LANGUAGE_NAME_TO_CODE) == (
        "31bbf0ed64af0f7bf45e40459f82790ba6d285138ab6ab6534b3f28ce8b6d9e4")
    assert digest(d.COUNTRIES_3166_1, d.COUNTRY_KEYS) == (
        "60e29b28c125bcbb2349a835600951e6639f73a9c2e390df0bb851ce02d6c108")


@pytest.mark.parametrize("name, code", [
    ("Farsi", "fa"), ("Filipino", "tl"), ("fil", "tl"), ("Slovene", "sl"), ("Bokmål", "nb"),
    ("Odia", "or"), ("Myanmar", "my"), ("iw", "he"), ("in", "id"), ("mo", "ro"),
    ("scc", "sr"), ("scr", "hr"),
])
def test_everyday_language_names_and_old_codes(name, code):
    assert normalize_language(name) == code


@pytest.mark.parametrize("name", ["Mandarin", "cmn"])
def test_mandarin_stays_apart(name):
    with pytest.raises(ValueError):
        normalize_language(name)


def test_a_table_key_reads_the_same_composed_and_decomposed():
    from mediavocab.text import _iso_data as d
    from mediavocab.text.identity import _country_key

    for lookup, table in ((normalize_language, d.LANGUAGE_NAME_TO_CODE),
                          (_country_key, d.COUNTRY_KEYS)):
        wrong = [key for key, code in table.items()
                 for form in ("NFC", "NFD")
                 if _or_none(lookup, unicodedata.normalize(form, key)) != code]
        assert wrong == []


def _or_none(lookup, value):
    try:
        return lookup(value)
    except ValueError:
        return None


@pytest.mark.parametrize("name, code", [
    ("UAE", "AE"), ("Vatican", "VA"), ("Deutschland", "DE"), ("España", "ES"), ("Brasil", "BR"),
    ("Italia", "IT"), ("Österreich", "AT"), ("Schweiz", "CH"), ("Suisse", "CH"), ("Svizzera", "CH"),
    ("Nederland", "NL"), ("België", "BE"), ("Belgique", "BE"), ("Polska", "PL"), ("Sverige", "SE"),
    ("Norge", "NO"), ("Danmark", "DK"), ("Suomi", "FI"), ("Česko", "CZ"), ("Magyarország", "HU"),
    ("România", "RO"), ("Ελλάδα", "GR"), ("Россия", "RU"), ("Україна", "UA"), ("日本", "JP"),
    ("中国", "CN"), ("한국", "KR"),
])
def test_the_own_name_of_a_country_is_its_code(name, code):
    assert Signals(country=name).country == code
    assert Work(title="x", media_type=MediaType.MOVIE, country=unicodedata.normalize("NFD", name)).country == code


# The alpha-3 codes of ISO 3166-3 (iso-codes 4.20.1), without ATF, which is a
# current code too, and GDR, the sports code of East Germany.
FORMER_ALPHA_3 = [
    "AFI", "ANT", "ATB", "ATN", "BUR", "BYS", "CSK", "CTE", "DDR", "DHY", "FXX", "GEL", "HVO", "JTN", "MID",
    "NHB", "NTZ", "PCI", "PCZ", "PUS", "RHO", "SCG", "SKM", "SUN", "TMP", "VDR", "WAK", "YMD", "YUG", "ZAR",
]


@pytest.mark.parametrize("name", [*FORMER_ALPHA_3, "GDR"])
def test_the_code_of_a_former_state_stays_as_written(name):
    assert Signals(country=name).country == name


def _iso_639_2():
    """(code, its ISO 639-1 code or "") of each line of the ISO 639-2 list of the Library of Congress,
    https://www.loc.gov/standards/iso639-2/ISO-639-2_utf-8.txt, cut to its code columns (B, T, 639-1)."""
    for line in (Path(__file__).parents[1] / "data" / "iso_639_2.txt").read_text(encoding="utf-8").splitlines():
        bibliographic, terminological, two = line.split("|")
        codes = ("qaa", "qmm", "qtz") if "-" in bibliographic else filter(None, (bibliographic, terminological))
        for code in codes:
            yield code, two


def test_validate_language_takes_each_iso_639_2_code():
    codes = dict(_iso_639_2())
    assert len(codes) == 509
    wrong = {}
    for code, two in codes.items():
        try:
            got = validate_language(code.upper())
        except ValueError:
            got = None
        if got != (two or code) or two and validate_language(two) != two:
            wrong[code] = got
    assert wrong == {}


@pytest.mark.parametrize("code", ["Klingon!!", "xx-??", "en-US", "zzz", "cmn", "yue", "gsw-CH", "qua", "qb\xe9"])
def test_validate_language_refuses_what_is_no_iso_639_2_code(code):
    with pytest.raises(ValueError):
        validate_language(code)
