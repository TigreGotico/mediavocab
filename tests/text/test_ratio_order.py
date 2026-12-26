"""The order of two titles does not change what they score (#143)."""
import pytest

from mediavocab import MediaType, Signals, Work, compare_signals
from mediavocab.models.signals import match_quality
from mediavocab.text import compare, fuzzy_ratio, score, token_sort_ratio

PAIRS = [
    ("Akuma kun", "The Racing Strain"),
    ("Kiyo in Kyoto", "Maiko-san Chi no Makanai-san"),
    ("Kamarád do deste", "Kamarád do dse"),
    ("Anger's Violin", "Anger's Violni n"),
]


@pytest.mark.parametrize("ours, theirs", PAIRS)
def test_both_orders_give_one_answer(ours, theirs):
    assert fuzzy_ratio(ours, theirs) == fuzzy_ratio(theirs, ours)
    assert token_sort_ratio(ours, theirs) == token_sort_ratio(theirs, ours)
    a, b = Work(title=ours, media_type=MediaType.MOVIE), Work(title=theirs, media_type=MediaType.MOVIE)
    assert score(a, b) == score(b, a)
    assert [c.field for c in compare(a, b)] == [c.field for c in compare(b, a)]
    x, y = Signals(title=ours, medium=MediaType.MOVIE), Signals(title=theirs, medium=MediaType.MOVIE)
    assert match_quality(x, y) == match_quality(y, x)
    assert [c.signal for c in compare_signals(x, y)] == [c.signal for c in compare_signals(y, x)]
