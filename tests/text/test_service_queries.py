"""Requests of the six OVOS media providers that have the name of their service."""
import pytest

from mediavocab.text import service_queries

PREPOSITIONS = {
    "ca": "en", "da": "på i", "de": "mit auf per in", "en": "on in at from", "es": "en",
    "fr": "sur avec dans au à depuis", "gl": "en de", "it": "su in a con", "nl": "in op bij",
    "pl": "na w przy", "pt": "em no", "ru": "на в",
}
# name, the other spellings that the .voc files remove only after a preposition
SERVICES = [
    ("spotify", ()), ("soundcloud", ("sound cloud",)), ("bandcamp", ("band camp",)),
    ("tunein", ("tune in", "tune-in")), ("youtube", ("you tube",)), ("music assistant", ()),
]


def phrases(name, spellings, lang):
    """The content of a provider's .voc file."""
    return [f"{p} {s}" for p in PREPOSITIONS[lang].split() for s in (name, *spellings)] + [name]


@pytest.mark.parametrize("name,spellings", SERVICES)
@pytest.mark.parametrize("lang", PREPOSITIONS)
def test_a_preposition_and_the_name_are_removed(name, spellings, lang):
    voc = phrases(name, spellings, lang)
    for preposition in PREPOSITIONS[lang].split():
        for spelling in (name, *spellings):
            assert service_queries(f"queen {preposition} {spelling}", name, voc) == ["queen"]


@pytest.mark.parametrize("name,spellings", SERVICES)
def test_the_name_can_be_a_part_of_the_title(name, spellings):
    voc = phrases(name, spellings, "en")
    assert service_queries(f"{name} sessions", name, voc) == [f"{name} sessions", "sessions"]
    assert service_queries(f"{name} thriller", name, voc) == [f"{name} thriller", "thriller"]
    assert service_queries(f"sessions {name}", name, voc) == [f"sessions {name}", "sessions"]
    assert service_queries(name, name, voc) == []
    assert service_queries("queen", name, voc) == ["queen"]
    assert service_queries("", name, voc) == []


@pytest.mark.parametrize("name,spellings,title", [
    ("soundcloud", ("sound cloud",), "sound cloud of witnesses"),
    ("bandcamp", ("band camp",), "band camp stories"),
    ("tunein", ("tune in", "tune-in"), "tune in tokyo"),
    ("youtube", ("you tube",), "you tube poop"),
])
def test_another_spelling_stays_whole_without_a_preposition(name, spellings, title):
    assert service_queries(title, name, phrases(name, spellings, "en")) == [title]


@pytest.mark.parametrize("title,expected", [
    ("  Queen   ON   Spotify ", ["Queen"]),
    ("SPOTIFY Sessions", ["SPOTIFY Sessions", "Sessions"]),
    ("queen on spotify please", ["queen on spotify please", "queen please"]),
    ("on spotify queen", ["on spotify queen", "queen"]),
    ("spotifys greatest hits", ["spotifys greatest hits"]),
    ("queen on spotify on youtube", ["queen on spotify on youtube", "queen on youtube"]),
])
def test_case_spaces_word_borders_and_position(title, expected):
    assert service_queries(title, "spotify", phrases("spotify", (), "en")) == expected


@pytest.mark.parametrize("lang,title,expected", [
    ("pt", "no spotify toca queen", ["no spotify toca queen", "toca queen"]),
    ("de", "spiel queen auf spotify ab", ["spiel queen auf spotify ab", "spiel queen ab"]),
    ("de", "spiel queen auf spotify", ["spiel queen"]),
])
def test_the_order_of_the_words(lang, title, expected):
    assert service_queries(title, "spotify", phrases("spotify", (), lang)) == expected


def test_no_phrases():
    assert service_queries("queen on spotify", "spotify", []) == ["queen on spotify", "queen on"]
    assert service_queries("spotify", "spotify", []) == []


def test_a_capital_letter_in_the_name_or_the_phrases():
    voc = ["on Spotify", "at Spotify", "Spotify"]
    assert service_queries("queen on spotify", "Spotify", voc) == ["queen"]
    assert service_queries("Queen on Spotify", "spotify", voc) == ["Queen"]
    assert service_queries("Spotify Sessions", "Spotify", voc) == ["Spotify Sessions", "Sessions"]
