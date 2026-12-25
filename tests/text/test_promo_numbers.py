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
    ("Official Promo #2: The Bear", "Official Promo #2: The Bear"),
    ("Official Clip #3 - Heat", "Official Clip #3 - Heat"),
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
    ("Hot Spot #3 - Beach", "Hot Spot", 3),
    ("Blind Spot #3 - Ice", "Blind Spot", 3),
    ("Sweet Spot #7: Golf", "Sweet Spot", 7),
    ("Paper Clip #2 - Office", "Paper Clip", 2),
    ("Spot #3 - The Dog", "Spot", 3),
    ("Promo #2: The Bear", "Promo", 2),
    ("Preview #4 - Autumn", "Preview", 4),
])
def test_another_number_stays_an_episode(raw, title, episode):
    result = parse_title(raw)
    assert (result.title, result.episode) == (title, episode)


@pytest.mark.parametrize("name, title", [
    ("65", "65"), ("21", "21"), ("9", "9"), ("24: Live Another Day", "24: Live Another Day"),
    ("42 - The Jackie Robinson Story", "42 - The Jackie Robinson Story"),
])
def test_a_work_that_is_a_number_keeps_its_name(name, title):
    for raw in (f"Official Trailer {name} (2023)", f"Official Teaser {name} (2023)"):
        assert parse_title(raw).title == title


@pytest.mark.parametrize("raw, title", [
    ("21 (2008)", "21"), ("9 (2009)", "9"),
    ("!!! | Myth Takes", "!!!"), ("$ | Heist (1971)", "$"), ("\u00f7 | Ed Sheeran", "\u00f7"),
    ("??? | Short Film", "???"),
])
def test_a_name_of_symbols_or_a_number_is_no_upload_mark(raw, title):
    assert parse_title(raw).title == title


def test_the_year_leaves_the_title_when_the_name_is_only_a_mark():
    result = parse_title("Official Trailer (2024)")
    assert (result.title, result.year) == ("Official Trailer", 2024)


@pytest.mark.parametrize("name", [
    "3:10 to Yuma", "2:22", "4:44 Last Day on Earth", "3-Iron", "1-800-Hot-Nite", "5-25-77",
])
def test_a_name_that_starts_with_a_number_stays_whole(name):
    assert parse_title(f"Official Teaser {name} (2007)").title == name


@pytest.mark.parametrize("raw", [
    "Official Trailer 2: Dune", "Official Trailer 2 - Dune", "Official Trailer 2 | Dune",
])
def test_the_number_of_a_trailer_goes_before_a_separator(raw):
    assert parse_title(raw).title == "Dune"
