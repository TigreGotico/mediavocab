"""The number of a part or a chapter in the title of an episode (spec: §6.5)."""
import pytest

from mediavocab import MediaType, Signals, Work, compare_signals, match_quality
from mediavocab.text import compare, score

# (title, episode, title, episode, one work). Labelled by hand.
PAIRS = [
    ("The Best of Both Worlds (1)", 26, "The Best of Both Worlds, Part I", 26, True),
    ("Redemption (2)", 1, "Redemption, Part Two", 1, True),
    ("Chain of Command (Part 1)", 10, "Chain of Command, Part 1", 10, True),
    ("Descent: Part II", 1, "Descent (2)", 1, True),
    ("Zero Hour - Part 3", 3, "Zero Hour (3)", 3, True),
    ('Chapter 3 "Schooltown Follies"', 3, "Schooltown Follies", 3, True),
    ("Chapter 1: The Mandalorian", 1, "The Mandalorian", 1, True),
    ("Chapter Two: The Weirdo on Maple Street", 2, "The Weirdo on Maple Street", 2, True),
    ("Episode 5: The Pact", 5, "The Pact", 5, True),
    ("Capítulo 4: El regreso", 4, "El regreso", 4, True),
    ("Emissary", 1, "Emissary (1)", 1, True),
    ("Chapter 9", 9, "Chapter 9", 9, True),
    ("The Best of Both Worlds (1)", None, "The Best of Both Worlds (2)", None, False),
    ("Redemption, Part I", None, "Redemption (2)", None, False),
    ("Chain of Command (1)", None, "Chain of Command, Part Two", None, False),
    ("The Siege (2)", 2, "The Siege, Part III", 2, False),
    ("Pilot (1)", 1, "Pilot (2)", 1, False),
    ("Part 1", None, "Part 2", None, False),
    ("Episode 1", None, "Episode 2", None, False),
    ("Chapter 3", None, "Chapter 4", None, False),
    ("Chapter 1: Dawn", None, "Chapter 2: Dawn", None, False),
    ("Chapter 5: Redemption", 5, "Chapter 5: Revenge", 5, False),
    ("Chapter 7: The Visit", 2, "The Return", 2, False),
    ("The Pact (1)", 5, "The Pack (1)", 5, False),
]


def _answers(a, episode_a, b, episode_b, medium=MediaType.EPISODIC_SERIES):
    """One answer of each operation that reads two titles: True for one work."""
    x = Signals(title=a, episode=episode_a, medium=medium)
    y = Signals(title=b, episode=episode_b, medium=medium)
    u = Work(title=a, episode=episode_a, media_type=medium)
    v = Work(title=b, episode=episode_b, media_type=medium)
    return {
        "compare_signals": "title" not in [c.signal for c in compare_signals(x, y)],
        "compare": "title" not in [c.field for c in compare(u, v)],
        "match_quality": match_quality(x, y) > 0.8,
        "score": score(u, v) > 0.8,
    }


@pytest.mark.parametrize("a,episode_a,b,episode_b,same", PAIRS)
def test_labelled_pairs(a, episode_a, b, episode_b, same):
    for answers in (_answers(a, episode_a, b, episode_b), _answers(b, episode_b, a, episode_a)):
        if same:
            assert all(answers.values()), answers
        else:
            assert not answers["compare_signals"] and not answers["compare"], answers


def test_a_conflict_names_the_titles_as_they_were_given():
    a, b = (Signals(title=t, medium=MediaType.EPISODIC_SERIES) for t in ("Pilot (1)", "Pilot (2)"))
    [conflict] = compare_signals(a, b)
    assert (conflict.ours, conflict.theirs) == ("Pilot (1)", "Pilot (2)")
