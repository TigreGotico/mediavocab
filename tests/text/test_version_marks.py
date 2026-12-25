"""A "live" or "remix" mark on one side of a piece of music (spec: §6.5).

The pairs are labelled by hand. ``False`` is two recordings, ``True`` one.
"""
import pytest

from mediavocab import MediaType, Signals, Work, compare_signals, match_quality
from mediavocab.text import compare, score

PAIRS = [
    ("Africa", "Africa (RAC remix)", False),
    ("You Belong With Me", "You Belong With Me (remixes)", False),
    ("Happy Hour", "Happy Hour (The Remixes)", False),
    ("Anti-Hero", "Anti-Hero [Jayda G remix]", False),
    ("Lover", "Lover (Live from Paris)", False),
    ("Heroes", "Heroes (Live)", False),
    ("Creep", "Creep (Acoustic Live)", False),
    ("Aquarela", "Aquarela (Ao Vivo)", False),
    ("La Bamba", "La Bamba (En Vivo)", False),
    ("Valerie", "Valerie - Live at Wembley", False),
    # One work: a rule that is too wide loses these.
    ("Lover", "Lover (Album Version)", True),
    ("Lover", "Lover (Radio Edit)", True),
    ("Immigrant Song", "Immigrant Song (Remastered)", True),
    ("Heroes", "Heroes (2011 Mix)", True),
    ("Love Story", "Love Story (Single Mix)", True),
    ("Live Forever", "Live Forever (Remastered)", True),
    ("Theme", "Theme (Live and Let Die)", True),
    ("Long Live", "Long Live (Taylor's Version)", True),
    ("Say It", "Say It (Live Forever)", True),
    ("Breathe", "Breathe (Alive)", True),
]


def _answers(a, b, medium=MediaType.MUSIC, edition_a=None, edition_b=None):
    """One answer of each operation that reads two titles: True for one work."""
    x = Signals(title=a, medium=medium, edition=edition_a)
    y = Signals(title=b, medium=medium, edition=edition_b)
    u = Work(title=a, media_type=medium, edition=edition_a or "")
    v = Work(title=b, media_type=medium, edition=edition_b or "")
    return {
        "compare_signals": "title" not in [c.signal for c in compare_signals(x, y)],
        "compare": "title" not in [c.field for c in compare(u, v)],
        "match_quality": match_quality(x, y) > 0,
        "score": score(u, v) > 0,
    }


@pytest.mark.parametrize("a,b,same", PAIRS)
def test_labelled_pairs(a, b, same):
    for first, second in ((a, b), (b, a)):
        assert _answers(first, second) == dict.fromkeys(_answers(first, second), same)


@pytest.mark.parametrize("edition", ["Live", "Ao Vivo"])
def test_an_edition_that_says_the_same_is_no_conflict(edition):
    assert set(_answers("Lover", "Lover (Live from Paris)", edition_a=edition).values()) == {True}


def test_an_edition_of_another_kind_keeps_the_conflict():
    assert set(_answers("Lover", "Lover (Live)", edition_a="Remix").values()) == {False}


def test_no_other_title_joins_a_live_version_to_the_studio_one():
    a = Signals(title="Lover", medium=MediaType.MUSIC)
    b = Signals(title="Lover (Live)", aka=["Lover"], medium=MediaType.MUSIC)
    assert [c.signal for c in compare_signals(a, b)] == ["title"]
    assert match_quality(a, b) == 0.0


@pytest.mark.parametrize("a,b", [("Lover (Live in Paris)", "Lover (Live in Tokyo)"),
                                 ("Lover (A Remix)", "Lover (B Remix)")])
def test_two_marked_titles_are_left_to_the_title_ratio(a, b):
    assert set(_answers(a, b).values()) == {True}


def test_the_rule_is_for_music_only():
    assert set(_answers("Lover", "Lover (Live)", MediaType.MOVIE).values()) == {True}


@pytest.mark.parametrize("a,b", [
    ("Summer of 69", "Summer of 69 (Live)"),
    ("Hotel California", "Hotel California (Live 1994)"),
    ("Three Kings (Live)", "3 Kings"),
    ("Three Kings (2017 Remix)", "3 Kings"),
])
def test_a_mark_in_brackets_keeps_two_spellings_of_numbers_apart(a, b):
    x, y = (Signals(title=t, medium=MediaType.MUSIC) for t in (a, b))
    assert [c.signal for c in compare_signals(x, y)] == ["title"]
    assert [c.signal for c in compare_signals(y, x)] == ["title"]
    assert match_quality(x, y) < 1.0 and match_quality(y, x) < 1.0
    v, w = (Work(title=t, media_type=MediaType.MUSIC) for t in (a, b))
    assert [c.field for c in compare(v, w)] == ["title"]
    assert score(v, w) == 0.0 and score(w, v) == 0.0
