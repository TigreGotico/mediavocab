"""Two artist names with no script in common cannot be compared (spec: §6.5)."""
import pytest

from mediavocab import MediaType, Signals, compare_signals


def _conflicts(a, b, title="Heroes", title_b=None, **both):
    x = Signals(title=title, artist=a, medium=MediaType.MUSIC, **both)
    y = Signals(title=title_b or title, artist=b, medium=MediaType.MUSIC, **both)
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
def test_a_name_in_another_script_is_no_conflict(a, b):
    assert _conflicts(a, b) == []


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
    assert _conflicts("Katya Lel", "Катя Лель", "Mine", "Mine: The Remains", year=2010) == ["title"]
    assert _conflicts("Katya Lel", "Katya Lel", "Mine", "Mine: The Remains", year=2010) == []
