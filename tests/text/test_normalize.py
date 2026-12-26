import time
import unicodedata

import pytest

from mediavocab.text import (
    strip_diacritics, normalize, fuzzy_ratio, best_match, title_words,
)


def test_strip_diacritics():
    assert strip_diacritics("café") == "cafe"
    assert strip_diacritics("naïve") == "naive"
    assert strip_diacritics("") == ""


def test_normalize_strips_feat():
    assert normalize("Hotline Bling (feat. Drake)") == "hotline bling"
    assert normalize("Song ft. Someone") == "song"


def test_normalize_strips_brackets():
    assert normalize("Title [Remastered 2016]") == "title"


def test_normalize_lowercases_and_collapses_punctuation():
    assert normalize("Hello, World!!!") == "hello world"


def test_fuzzy_ratio_identical():
    assert fuzzy_ratio("Café Society", "cafe society") == 1.0


def test_fuzzy_ratio_empty_pair():
    assert fuzzy_ratio("", "") == 1.0
    assert fuzzy_ratio("x", "") == 0.0


def test_best_match():
    cands = ["The Matrix", "Matrix Reloaded", "Matrix Revolutions"]
    best, score = best_match("The Matrix (1999)", cands)
    assert best == "The Matrix"
    assert score > 0.9


def test_title_words_strips_articles():
    assert title_words("The Lord of the Rings") == ["lord", "of", "rings"]
    # Note: "of" is not in the article list — only definite/indefinite articles are stripped.


# ---------------------------------------------------------------------------
# Edge cases
# ---------------------------------------------------------------------------

def test_normalize_empty_string():
    assert normalize("") == ""


def test_normalize_handles_unicode_quote_chars():
    """Smart quotes / em-dashes get normalised away as non-word characters."""
    assert normalize("Hello — World") == "hello world"
    assert normalize("It's “fine”") == "it s fine"


def test_strip_diacritics_preserves_non_european_scripts():
    """Japanese, Cyrillic, etc. characters should pass through (no combining marks)."""
    assert strip_diacritics("東京") == "東京"
    assert strip_diacritics("Москва") == "Москва"


def test_fuzzy_ratio_unicode_normalised():
    """NFKD-normalised diacritics fold."""
    assert fuzzy_ratio("Pokémon", "Pokemon") == 1.0
    assert fuzzy_ratio("Beyoncé", "Beyonce") == 1.0


def test_best_match_empty_candidates():
    best, score = best_match("anything", [])
    assert best == ""
    assert score == 0.0


def test_best_match_picks_strongest():
    """When candidates differ in strength, the strongest wins."""
    best, score = best_match("Inception",
                             ["Reception", "Inception", "Inception 2"])
    assert best == "Inception"
    assert score == 1.0


def test_title_words_filters_articles_multiple_languages():
    """Stopword list covers EN, DE, FR, ES, IT, PT articles."""
    assert "the" not in title_words("the cat")
    assert "der" not in title_words("der Mann")
    assert "le" not in title_words("le chat")
    assert "el" not in title_words("el gato")


def test_normalize_strips_feat_at_end():
    """feat. credits stripped wherever they appear."""
    assert "feat" not in normalize("Song feat. Drake")
    assert "ft" not in normalize("Song ft. Drake")


@pytest.mark.parametrize("title, expected", [
    ("Left Behind", "left behind"),
    ("Left 4 Dead", "left 4 dead"),
    ("Grand Theft Auto V", "grand theft auto v"),
    ("Grand Theft Auto: Vice City", "grand theft auto vice city"),
    ("Soft Cell", "soft cell"),
    ("Minecraft Story", "minecraft story"),
    ("Defeat the Enemy", "defeat the enemy"),
    ("Song (feat. Someone)", "song"),
    ("Song (ft Someone)", "song"),
    ("Song ft. Someone", "song"),
    ("Song feat Someone", "song"),
    ("Song [featuring Someone]", "song"),
    ("(feat. Someone) Song", "song"),
    ("Ft. Worth Blues", "ft worth blues"),
    ("Ft. Worth [Live] Sessions!", "ft worth sessions"),
    ("  Featuring Norah Jones", "featuring norah jones"),
])
def test_featured_artist_words_are_whole_words(title, expected):
    assert normalize(title) == expected


@pytest.mark.parametrize("title, expected", [
    ("[REC]", "rec"),
    ("(Untitled)", "untitled"),
    ("(feat. Someone)", "feat someone"),
    ("!!!", "!!!"),
    ("???", "???"),
    ("   ", ""),
])
def test_a_title_never_normalises_to_nothing(title, expected):
    assert normalize(title) == expected


@pytest.mark.parametrize("title, expected", [
    ("Café", "cafe"),
    ("Ἰλιάς", "ιλιας"),
    ("Йод", "иод"),
    ("مُحَمَّد", "محمد"),
    ("❤️ Song", "song"),
    ("हिन्दी फिल्म", "हिन्दी फिल्म"),
    ("किताब", "किताब"),
    # NFKD form: the voiced mark is U+3099 after the plain kana.
    ("ガンダム", "カ\u3099ンタ\u3099ム"),
    ("カンタム", "カンタム"),
    ("ภาษาไทย", "ภาษาไทย"),
])
def test_marks_stay_where_they_are_part_of_the_letter(title, expected):
    assert normalize(title) == expected


@pytest.mark.parametrize("title, expected", [
    # A decomposed accent before "ft" is part of a Latin word.
    ("Das Geschäft mit dem Tod", "das geschaft mit dem tod"),
    ("Geschäft ist Geschäft", "geschaft ist geschaft"),
    ("Skäft och yxa", "skaft och yxa"),
    ("Søft Cell", "søft cell"),
    # A letter of another script before the word does not join it.
    ("千本桜feat. 初音ミク", "千本桜"),
    ("Песняfeat. Баста", "песня"),
    ("노래feat. 가수", unicodedata.normalize("NFKD", "노래")),
    ("バンドfeat. X", unicodedata.normalize("NFKD", "バンド")),
    # A place or a noun, not a credit.
    ("Live at Ft. Worth", "live at ft worth"),
    ("12 ft Under", "12 ft under"),
    ("Attack of the 50 Ft. Woman", "attack of the 50 ft woman"),
    ("6 Ft. Deep", "6 ft deep"),
    ("From Ft. Lauderdale with Love", "from ft lauderdale with love"),
    ("Little Feat - Willin'", "little feat willin"),
    ("A Feat of Strength", "a feat of strength"),
    ("Levels 2 ft. X", "levels 2"),
    ("Route 66 Ft. Worth", "route 66 ft worth"),
    ("The 12 ft Drop", "the 12 ft drop"),
    ("Jump 10 ft in the Air", "jump 10 ft in the air"),
    ("Hello, Ft. Bragg", "hello ft bragg"),
    ("Song ft. Riley Green", "song"),
    ("Song ft. Collins", "song"),
    ("Song ft. Myers", "song"),
    ("[PC] 1942", "1942"),
    ("Levels 2 feat. X", "levels 2"),
    ("Live at Ft. Worth (feat. Someone)", "live at ft worth"),
    ("A Feat of Strength ft. Someone", "a feat of strength"),
])
def test_credit_boundary(title, expected):
    assert normalize(title) == expected


@pytest.mark.parametrize("title, expected", [
    ("❤", "❤"),
    ("❤️", "❤"),
    ("[REC] 2", "rec 2"),
    ("[REC]²", "rec 2"),
    ("1917 (2019)", "1917"),
    ("300 [Remastered]", "300"),
])
def test_signs_and_numbers_next_to_brackets(title, expected):
    assert normalize(title) == expected


@pytest.mark.parametrize("title, expected", [
    ("שָׁלוֹם", "שלום"),
    # An enclosing mark on a Latin letter blanks, also in a text that keeps marks.
    ("a\u20ddb", "a b"),
    ("का a\u20ddb", "का a b"),
])
def test_optional_and_spacing_marks(title, expected):
    assert normalize(title) == expected


@pytest.mark.parametrize("title, expected", [
    # With a dot, or written out, the word is a credit after any word.
    ("Vitamin A feat. X", "vitamin a"),
    ("What I'm Made Of feat. X", "what i m made of"),
    ("Letter from featuring X", "letter from"),
    # Credits go before the bracket fallback.
    ("(feat. X) 99", "99"),
    ("[1080p] 1917", "1917"),
    ("[HD] 300", "300"),
    ("[1080p BluRay] 1917", "1917"),
    ("[HD] [REC] 2", "rec 2"),
    # A digit directly before the word.
    ("24feat. X", "24feat x"),
    ("24ft. x", "24ft x"),
    ("Song of Ft. Knox", "song of ft knox"),
    ("Camp near Ft. Knox", "camp near ft knox"),
    ("Escape the Ft. Knox Vault", "escape the ft knox vault"),
    # A variation selector after a letter that keeps its marks.
    ("葛\U000E0100", "葛"),
    ("Song {Live}", "song"),
    ("{REC} 2", "rec 2"),
])
def test_credit_words_tags_and_brackets(title, expected):
    assert normalize(title) == expected


@pytest.mark.parametrize("title", [
    "a" + "\u0301" * 20000,
    "क" + "\u093e" * 20000,
    "!" + "\u0301" * 20000,
    "12 ft " * 5000,
], ids=["latin marks", "owned marks", "marks after a sign", "refused credit words"])
def test_normalize_time_grows_with_the_length_only(title):
    start = time.perf_counter()
    normalize(title)
    assert time.perf_counter() - start < 0.8


@pytest.mark.parametrize("title, expected", [
    # A decomposed accent is no word border: "María" does not end in "a".
    ("María ft. X", "maria"),
    ("Día ft. X", "dia"),
    ("Todavía ft X", "todavia"),
    ("Sofía feat X", "sofia"),
    ("Bahía ft. X", "bahia"),
    ("Ámbar of ft. X", "ambar of ft x"),
    ("Song of A ft. X", "song of a ft x"),
    ("A ft. X", "a ft x"),
    # The bracket fallback drops the credit first.
    ("(feat. X) [REC]", "rec"),
    # A sign ends the letter that owns a mark.
    ("か!\u0301", "か"),
])
def test_word_before_a_credit_in_decomposed_text(title, expected):
    assert normalize(title) == expected


@pytest.mark.parametrize("title, expected", [
    # "ft" without a dot after a number is a length.
    ("Surfing 60 ft Waves", "surfing 60 ft waves"),
    ("Surfing 60 ft Barrels", "surfing 60 ft barrels"),
    ("Building Tiny 20 ft Container Home", "building tiny 20 ft container home"),
    ("Climbing 100 ft Trees", "climbing 100 ft trees"),
    ("DIY 8 ft Fence", "diy 8 ft fence"),
    ("Meet 7 ft Teenager", "meet 7 ft teenager"),
    ("Vol. 2 ft X", "vol 2 ft x"),
    # With the dot it is a credit after a one-digit number or a year.
    ("Levels 2 ft. X", "levels 2"),
    ("Part 2 ft. Beyoncé", "part 2"),
    ("Summer 2019 ft. Bad Bunny", "summer 2019"),
    ("Surfing 60 ft. Waves", "surfing 60 ft waves"),
    ("Climbing 100 ft. Trees", "climbing 100 ft trees"),
    # A fort stands at the start of a title or of a part of it, or after a
    # preposition or an article.
    ("All Night ft. Knox Fortune", "all night"),
    ("All Night ft Knox Fortune", "all night"),
    ("Live in Ft. Worth", "live in ft worth"),
    ("Ft. Worth Blues", "ft worth blues"),
    ("Hello, Ft. Bragg", "hello ft bragg"),
])
def test_ft_after_a_number_and_before_a_fort(title, expected):
    assert normalize(title) == expected
