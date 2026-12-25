"""A number after a promo word numbers the promo, not an episode."""
import pytest

from mediavocab.text import parse_title


@pytest.mark.parametrize("raw, title", [
    ("Official Trailer #1 - Dune", "Dune"),
    ("Official Trailer 2 - Dune", "Dune"),
    ("Official Teaser #3 - Alien", "Alien"),
    ("Official Trailer #2 | Dune (2021)", "Dune"),
    ("Official Trailer 2 | Dune", "Dune"),
    ("Official Trailer #1 | Dune | Warner Bros", "Dune"),
    ("Dune - Official Trailer #2", "Dune"),
    ("Official Trailer 12 Angry Men", "12 Angry Men"),
    ("TV Spot #4 - Dune", "TV Spot #4 - Dune"),
    ("Movie Clip #3 - Heat", "Movie Clip #3 - Heat"),
    ("Promo #2: The Bear", "Promo #2: The Bear"),
    ("Teaser #1 - Severance", "Teaser #1 - Severance"),
    ("Sneak Peek #2 - The Boys", "Sneak Peek #2 - The Boys"),
    ("Offizieller Trailer #2 - Dune", "Offizieller Trailer #2 - Dune"),
    ("Trailer Oficial #2 - Duna", "Trailer Oficial #2 - Duna"),
    ("Tráiler #2 - Duna", "Tráiler #2 - Duna"),
    ("Bande-annonce #1 - Dune", "Bande-annonce #1 - Dune"),
])
def test_a_promo_number_is_no_episode(raw, title):
    result = parse_title(raw)
    assert (result.title, result.episode) == (title, None)


@pytest.mark.parametrize("raw", ["Official Trailer #1 (2024)", "Official Trailer (HD) | 2024"])
def test_a_number_is_not_the_title(raw):
    assert not parse_title(raw).title.strip("#").isdigit()


@pytest.mark.parametrize("raw, title, episode", [
    ("Trailer Park Boys #3 - The Kids", "Trailer Park Boys", 3),
    ("The Daily Show #12 - Guests", "The Daily Show", 12),
])
def test_another_number_stays_an_episode(raw, title, episode):
    result = parse_title(raw)
    assert (result.title, result.episode) == (title, episode)
