"""A Work has one ``country`` field (spec: §5.3)."""
import pytest

from mediavocab import MediaType, Signals, Work
from mediavocab.text import merge, work_hash

OLD = ("production_country", "publication_country", "broadcaster_country")


def work(media_type=MediaType.MOVIE, **kw):
    return Work(title="Dune", media_type=media_type, **kw)


def test_country_is_a_field_and_a_work_hash_input():
    assert work(country="PT").model_dump()["country"] == "PT"
    assert work().country == work(country=None).country == work(country="").country == ""
    assert work_hash(work(country="PT")) != work_hash(work(country="ES"))
    assert work().model_copy(update={"country": "PT"}).country == "PT"


@pytest.mark.parametrize("value", ["UK", "usa", " pt ", "Europe", "USSR"])
def test_a_value_stays_as_written(value):
    assert work(country=value).country == value


@pytest.mark.parametrize("name", OLD)
def test_an_old_name_raises_and_names_country(name):
    with pytest.raises(ValueError, match=f"no {name}: give country='PT'"):
        work(**{name: "PT"})
    with pytest.raises(ValueError, match="give country"):
        work(country="ES", **{name: "PT"})


@pytest.mark.parametrize("dump", [
    # What a dump of 3.x holds, with and without `country`.
    {"production_country": "", "publication_country": "PT", "broadcaster_country": "", "country": "PT"},
    {"publication_country": "PT", "country": "PT"},
    {"production_country": "", "publication_country": "", "broadcaster_country": "", "country": ""},
])
def test_a_dump_of_3_loads(dump):
    loaded = Work.model_validate({"title": "Dune", "media_type": "music", **dump})
    assert loaded == work(MediaType.MUSIC, country=dump["country"])


def test_from_signals_and_its_overrides():
    signals = Signals(title="Dune", medium=MediaType.MUSIC, country="GB")
    assert Work.from_signals(signals).country == "GB"
    assert Work.from_signals(signals, country="PT").country == "PT"


def test_merge_takes_the_country_that_only_one_record_has():
    assert merge(work(), work(country="PT")).country == "PT"
    assert merge(work(country="ES"), work(country="PT")).country == "ES"
