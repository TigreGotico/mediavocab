"""Two parts behind a guest credit are two titles (#195)."""
import pytest

from mediavocab import Appearance, MediaType, Signals, Work, compare_signals
from mediavocab.models.signals import match_quality
from mediavocab.text import compare, merge, score


def music(title):
    return Work(title=title, media_type=MediaType.MUSIC)


PARTS = [
    ("Song feat. X Part 1", "Song feat. X Part 2"),
    ("Song ft. Beyoncé, Pt. 1", "Song ft. Beyoncé, Pt. 2"),
    ("Song feat. X (Part 1)", "Song feat. X (Part 2)"),
    ("Song featuring X - Part I", "Song featuring X - Part II"),
    ("Song feat. X, Vol. 2", "Song feat. X, Vol. 3"),
    ("Song feat. X Part 1 (Live)", "Song feat. X Part 2 (Live)"),
    ("Song feat. X Part 1 - Remix", "Song feat. X Part 2 - Remix"),
    ("Song feat. X Part 1", "Song Part 2"),
]


@pytest.mark.parametrize("ours, theirs", PARTS)
def test_two_parts_are_two_titles(ours, theirs):
    for one, other in ((ours, theirs), (theirs, ours)):
        a, b = music(one), music(other)
        assert [c.field for c in compare(a, b)] == ["title"]
        assert score(a, b) == 0.0
        x, y = Signals(title=one, medium=MediaType.MUSIC), Signals(title=other, medium=MediaType.MUSIC)
        assert [c.signal for c in compare_signals(x, y)] == ["title"]
        assert match_quality(x, y) == 0.0


@pytest.mark.parametrize("ours, theirs", PARTS)
def test_a_merge_keeps_both_tracks(ours, theirs):
    a, b = (Work(title="Album", media_type=MediaType.MUSIC, tracklist=[Appearance(work=music(t), position=n)])
            for n, t in enumerate((ours, theirs), 1))
    assert [t.work.title for t in merge(a, b).tracklist] == [ours, theirs]


@pytest.mark.parametrize("ours, theirs", [
    ("Song feat. X Part 1", "Song feat. Y Part 1"),
    ("Song feat. X Part 1", "Song feat. X Pt. One"),
    ("Song feat. X Part 1", "Song"),
    ("Song feat. X", "Song ft. X"),
])
def test_one_part_stays_one_title(ours, theirs):
    assert compare(music(ours), music(theirs)) == []


def test_a_word_that_holds_ft_is_no_credit():
    # "Left" and "10 ft" are no guest credit, so the other rules decide.
    assert compare(music("Left Behind (Part 1)"), music("Left Behind Part One")) == []
    assert compare(music("10 ft Under Part 1"), music("10 ft Under Part 2")) != []
