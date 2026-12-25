"""A title that the other side lists in ``aka`` agrees, in whatever form the
comparison reads the main titles (spec: §6.5)."""
import itertools

import pytest

from mediavocab import MediaType, Signals, Work, compare_signals, match_quality
from mediavocab.text.compare import score
from mediavocab.text.identity import two_numbers, compared_titles, other_version

MOVIE, BOOK, EPISODE, MUSIC = MediaType.MOVIE, MediaType.BOOK, MediaType.EPISODIC_SERIES, MediaType.MUSIC

# Titles that each rule reads in another form, or refuses to join.
TITLES = (
    'Chapter 3: The Sin', 'El pecado', 'Chapter 3 "Schooltown Follies"', "Episode 3",
    "The Visit (1)", "The Visit, Part I", "The Visit (Part Two)", "Deuxième partie", "Partie 2",
    "The Road: A Novel", "A Estrada", "Fire & Ice", "Fogo e Gelo", "Fire and Ice",
    "Three Kings", "3 Kings", "Three Kings (Live)", "Heroes (Live 1994)", "Heroes", "Song - Remix",
    "Iron Man 2 HD", "Iron Man 3 HD", "Rocky II", "Rocky 2", "Taxi", "Vol. 3", "Volume 3",
    "Kira: The Movie", "Kira", "Annual 2009", "Annual 2010", "東京 & 大阪",
)


@pytest.mark.parametrize("a,b,medium,episode", [
    ("Chapter 3: The Sin", "El pecado", EPISODE, 3),
    ("The Road: A Novel", "A Estrada", BOOK, None),
    ("Fire & Ice", "Fogo e Gelo", MOVIE, None),
])
def test_each_side_lists_the_title_of_the_other(a, b, medium, episode):
    for one, two in ((a, b), (b, a)):
        x = Signals(title=one, aka=[two], medium=medium, episode=episode)
        y = Signals(title=two, aka=[one], medium=medium, episode=episode)
        assert compare_signals(x, y) == []
        assert match_quality(x, y) == 1.0
        query = Work(title=one, media_type=medium, episode=episode)
        assert score(query, Work(title=two, aka=[one], media_type=medium, episode=episode)) == 1.0


@pytest.mark.parametrize("medium,episode", [(MOVIE, None), (BOOK, None), (MUSIC, None), (EPISODE, None), (EPISODE, 3)])
def test_a_title_in_the_aka_of_the_other_side_agrees(medium, episode):
    wrong = []
    for a, b in itertools.permutations(TITLES, 2):
        x = Signals(title=a, medium=medium, episode=episode)
        y = Signals(title=b, aka=[a], medium=medium, episode=episode)
        # The two cases where no other title joins two main titles.
        if (other_version(x, y, medium, medium) or two_numbers(a, b)
                or two_numbers(*compared_titles(x, y, medium))):
            continue
        query = Work(title=a, media_type=medium, episode=episode)
        work = Work(title=b, aka=[a], media_type=medium, episode=episode)
        for one, two in ((x, y), (y, x)):
            if any(c.signal == "title" for c in compare_signals(one, two)) or match_quality(one, two) != 1.0:
                wrong.append((one.title, two.title))
        if score(query, work) != 1.0:
            wrong.append(("score", a, b))
    assert wrong == []
