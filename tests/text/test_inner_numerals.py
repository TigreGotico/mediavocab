"""A Roman number before a subtitle and the same number in digits are one number (#176)."""
import pytest

from mediavocab import MediaType, Signals, Work, compare_signals
from mediavocab.text import compare, merge


def film(title):
    return Signals(title=title, medium=MediaType.MOVIE)


ROMAN = [ten + unit for ten in ("", "X", "XX", "XXX")
         for unit in ("", "I", "II", "III", "IV", "V", "VI", "VII", "VIII", "IX")][1:]


@pytest.mark.parametrize("number, roman", list(enumerate(ROMAN, 1)))
def test_the_two_forms_agree_before_a_subtitle(number, roman):
    ours, theirs = f"Harbour Lights {roman}: Red Sky", f"Harbour Lights {number}: Red Sky"
    assert compare_signals(film(ours), film(theirs)) == []
    assert compare_signals(film(theirs), film(ours)) == []


@pytest.mark.parametrize("ours, theirs", [
    ("Harbour Lights XIII: Red Sky", "Harbour Lights 14: Red Sky"),
    ("Harbour Lights XIII: Red Sky", "Harbour Lights 13: Blue Moon Over the Sea"),
    ("Harbour Lights XIII: Red Sky", "Harbour Nights 13: Red Sky at Dawn"),
    # The first word is no sequel number: "XXX" is a title.
    ("XXX: State of the Union", "30: State of the Union"),
])
def test_other_titles_still_conflict(ours, theirs):
    assert [c.signal for c in compare_signals(film(ours), film(theirs))] == ["title"]


@pytest.mark.parametrize("number, roman", [(1, "I"), (5, "V"), (10, "X")])
def test_a_single_letter_agrees_in_a_short_title(number, roman):
    assert compare_signals(film(f"Saw {roman}: Up"), film(f"Saw {number}: Up")) == []


@pytest.mark.parametrize("main, other", [("Saw II: Up", "Saw 2: Up"), ("Saw 2: Up", "Saw II: Up"),
                                         ("Harbour Lights XIII: Red Sky", "Harbour Lights 13: Red Sky")])
def test_the_two_forms_agree_between_a_title_and_an_other_title(main, other):
    a, b = film(main), Signals(title="Quite Another Name", aka=[other], medium=MediaType.MOVIE)
    assert compare_signals(a, b) == []
    assert compare_signals(b, a) == []
    x = Work(title=main, media_type=MediaType.MOVIE)
    y = Work(title="Quite Another Name", media_type=MediaType.MOVIE, aka=[other])
    for first, second in ((x, y), (y, x)):
        merged = merge(first, second)
        assert {main, "Quite Another Name"} <= {merged.title, *merged.aka}


@pytest.mark.parametrize("word, number", [("Plan C", "Plan 100"), ("Vitamin C Story", "Vitamin 100 Story")])
def test_the_letter_c_is_no_inner_number(word, number):
    assert [c.signal for c in compare_signals(film(f"{word}: Up"), film(f"{number}: Up"))] == ["title"]

