"""Two spellings of one title: "&", "A Novel" and number words (spec: §6.5)."""
import pytest

from mediavocab import MediaType, Signals, Work, compare_signals, match_quality, signal_hash
from mediavocab.text import compare, score

MOVIE, BOOK = MediaType.MOVIE, MediaType.BOOK
# (title, title, medium, one work). Labelled by hand.
PAIRS = [
    ("War & Peace", "War and Peace", MOVIE, True),
    ("Ishida & Asakura", "Ishida and Asakura", MOVIE, True),
    ("Tom & Jerry", "Tom e Jerry", MOVIE, True),
    ("AT&T", "AT T", MOVIE, True),
    ("Tom & Jerry", "Tom or Jerry", MOVIE, False),
    ("Law & Order", "Law and Ardor", MOVIE, False),
    ("Villette", "Villette, a novel", BOOK, True),
    ("Dear Cyborgs", "Dear Cyborgs: A Novel", BOOK, True),
    ("The Whale: A Love Story", "The Whale: A Love Story: A Novel", BOOK, True),
    ("A Novel Idea", "Idea", BOOK, False),
    ("Emma", "Emma: A Novel Approach", BOOK, False),
    ("Seven Samurai", "7 Samurai", MOVIE, True),
    ("Ocean's Eleven", "Ocean's 11", MOVIE, True),
    ("Three Kings", "3 Kings", MOVIE, True),
    ("Apollo 13", "Apollo Thirteen", MOVIE, True),
    ("Twelve O'Clock High", "12 O'Clock High", MOVIE, True),
    ("One Direction", "1 Direction", MOVIE, True),
    ("Seven", "7", MOVIE, False),
    ("Nine", "9", MOVIE, False),
    ("Ocean's Eleven", "Ocean's 12", MOVIE, False),
    ("Apollo 11", "Apollo Thirteen", MOVIE, False),
    ("Three Kings", "4 Kings", MOVIE, False),
    ("Three Days", "3 Ways", MOVIE, False),
    ("Road to Glory", "Road 2 Glory", MOVIE, False),
]


def _answers(a, b, medium):
    """One answer of each operation that reads two titles: True for one work."""
    x, y = Signals(title=a, medium=medium), Signals(title=b, medium=medium)
    u, v = Work(title=a, media_type=medium), Work(title=b, media_type=medium)
    return {
        "compare_signals": "title" not in [c.signal for c in compare_signals(x, y)],
        "compare": "title" not in [c.field for c in compare(u, v)],
        "match_quality": match_quality(x, y) > 0.9,
        "score": score(u, v) > 0.9,
    }


@pytest.mark.parametrize("a,b,medium,same", PAIRS)
def test_labelled_pairs(a, b, medium, same):
    for answers in (_answers(a, b, medium), _answers(b, a, medium)):
        if same:
            assert all(answers.values()), answers
        else:
            assert not answers["compare_signals"] and not answers["compare"], answers


def test_the_hash_keeps_the_given_spelling():
    assert signal_hash(Signals(title="War & Peace")) != signal_hash(Signals(title="War and Peace"))
