"""Two artist names with no script in common cannot be compared (spec: §6.5).

Such a pair is one work only when the year or the runtime agrees too.
"""
import pytest

from mediavocab import MediaType, Signals, compare_signals


def _conflicts(a, b, title="Heroes", title_b=None, medium=MediaType.MUSIC, facts=None, facts_b=None):
    facts = {"year": 2004} if facts is None else facts
    x = Signals(title=title, artist=a, medium=medium, **facts)
    y = Signals(title=title_b or title, artist=b, medium=medium, **(facts if facts_b is None else facts_b))
    forward = [c.signal for c in compare_signals(x, y)]
    assert forward == [c.signal for c in compare_signals(y, x)]
    return forward


@pytest.mark.parametrize("a,b", [
    ("Katya Lel", "Катя Лель"),
    ("Keigo Higashino", "東野圭吾"),
    ("Tanpopo", "タンポポ"),
    ("Nogizaka46", "乃木坂46"),
    ("Shigure Ui", "しぐれうい"),
    ("Fyodor Dostoyevsky", "Фёдор Михайлович Достоевский"),
])
def test_a_name_in_another_script_and_an_equal_year_are_no_conflict(a, b):
    assert _conflicts(a, b) == []


@pytest.mark.parametrize("facts,facts_b", [
    ({}, {}),
    ({"year": 2004}, {}),
    ({"runtime": 200.0}, {}),
])
def test_an_absent_fact_vouches_for_no_name(facts, facts_b):
    assert _conflicts("Katya Lel", "Катя Лель", facts=facts, facts_b=facts_b) == ["artist"]


def test_a_runtime_that_is_not_compared_vouches_for_no_name():
    facts = {"runtime": 1440.0}
    assert _conflicts("Katya Lel", "Катя Лель", medium=MediaType.EPISODIC_SERIES, facts=facts) == ["artist"]


@pytest.mark.parametrize("a,b", [
    ("David Bowie", "Philip Glass"),
    ("Катя Лель", "Анжелика Варум"),
    ("西野カナ", "今井美樹"),
    ("BTS 방탄소년단", "BLACKPINK"),
    ("112", "Prince"),
])
def test_names_that_share_a_script_are_compared(a, b):
    assert _conflicts(a, b) == ["artist"]


def test_a_name_in_another_script_vouches_for_no_subtitle():
    titles = "Mine", "Mine: The Remains", MediaType.BOOK
    assert _conflicts("Katya Lel", "Катя Лель", *titles) == ["title"]
    assert _conflicts("Katya Lel", "Katya Lel", *titles) == []


# Constructed records: the names are of real artists, the facts are not checked.
M, B = MediaType.MUSIC, MediaType.BOOK
# (title, artist, facts, artist, facts, medium, same)
PAIRS = [
    # One work: the same artist in two scripts.
    ("Love", "Kumi Koda", {"year": 2005}, "倖田來未", {"year": 2005}, M, True),
    ("Home", "Angela Aki", {"year": 2007}, "アンジェラ・アキ", {"year": 2007}, M, True),
    ("Yesterday", "Kana Nishino", {"runtime": 251.0}, "西野カナ", {"runtime": 252.0}, M, True),
    ("Alone", "Miki Imai", {"year": 1988}, "今井美樹", {"year": 1989}, M, True),
    ("Stay", "Katya Lel", {"year": 2004, "runtime": 215.0}, "Катя Лель", {"year": 2004, "runtime": 214.0}, M, True),
    ("Forever", "Ayaka", {"runtime": 300.0}, "絢香", {"year": 2009, "runtime": 303.0}, M, True),
    ("Dream", "Hiromi Iwasaki", {"year": 1976}, "岩崎宏美", {"year": 1976}, M, True),
    ("Kitchen", "Banana Yoshimoto", {"year": 1988}, "吉本ばなな", {"year": 1988}, B, True),
    ("Smile", "Maaya Sakamoto", {}, "坂本真綾", {"year": 2011}, M, True),
    ("Friends", "Anzhelika Varum", {}, "Анжелика Варум", {}, M, True),
    # Two works: other artists, one common title.
    ("Love", "John Lennon", {}, "西野カナ", {}, M, False),
    ("Home", "Michael Bublé", {"year": 2005}, "アンジェラ・アキ", {}, M, False),
    ("Yesterday", "The Beatles", {"year": 1965}, "今井美樹", {"year": 1991}, M, False),
    ("Alone", "Heart", {"runtime": 218.0}, "倖田來未", {"runtime": 262.0}, M, False),
    ("Stay", "Rihanna", {}, "Катя Лель", {"runtime": 215.0}, M, False),
    ("Forever", "Chris Brown", {"year": 2008}, "絢香", {}, M, False),
    ("Kitchen", "Nigella Lawson", {}, "吉本ばなな", {}, B, False),
    ("Dream", "Priscilla Ahn", {"year": 2008}, "岩崎宏美", {"year": 1976}, M, False),
    # A fact agrees by chance.
    ("Smile", "Lily Allen", {"year": 2006}, "坂本真綾", {"year": 2006}, M, False),
    ("Friends", "Marshmello", {"runtime": 202.0}, "Анжелика Варум", {"runtime": 204.0}, M, False),
]


# Pairs that the rule gets wrong.
STAYS_WRONG = {
    "Smile": "true: one side has no fact; false: an equal year by chance",
    "Friends": "true: neither side has a fact; false: a near runtime by chance",
}


@pytest.mark.parametrize("title,a,facts,b,facts_b,medium,same", PAIRS)
def test_hard_pair(title, a, facts, b, facts_b, medium, same):
    joined = not _conflicts(a, b, title, medium=medium, facts=facts, facts_b=facts_b)
    if title in STAYS_WRONG:
        assert joined is not same
    else:
        assert joined is same
