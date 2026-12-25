"""A Work has one ``country`` field (spec: §5.3)."""
import logging

import pytest

from mediavocab import MediaType, Signals, Work, signal_hash
from mediavocab.text import merge, work_hash
from mediavocab.text.iso import country_or_empty

OLD = ("production_country", "publication_country", "broadcaster_country")


def work(media_type=MediaType.MOVIE, **kw):
    return Work(title="Dune", media_type=media_type, **kw)


def test_country_is_a_field_and_a_work_hash_input():
    assert work(country="PT").model_dump()["country"] == "PT"
    assert work().country == work(country=None).country == work(country="").country == ""
    assert work_hash(work(country="PT")) != work_hash(work(country="ES"))
    assert work().model_copy(update={"country": "PT"}).country == "PT"


@pytest.mark.parametrize("value, code", [
    ("UK", "GB"), ("usa", "US"), ("Portugal", "PT"), (" pt ", "PT"), ("England", "GB"), ("Britain", "GB"),
    ("Kosovo", "XK"), ("XC", "Czechoslovakia"), ("XG", "East Germany"),
    ("Bahamas, The", "BS"), ("Gambia, The", "GM"), ("Congo, Democratic Republic of the", "CD"), ("Man, Isle of", "IM"),
    ("Pitcairn Islands", "PN"), ("Republic of Congo", "CG"), ("S\u00e3o Tom\u00e9 and Pr\u00edncipe", "ST"),
    ("Sint Maarten", "SX"), ("State of Palestine", "PS"),
    # A former state stays as written.
    ("USSR", "USSR"), ("SU", "SU"), ("German Democratic Republic (GDR)", "German Democratic Republic (GDR)"),
    ("Socialist Federal Republic of Yugoslavia", "Socialist Federal Republic of Yugoslavia"),
    ("Upper Volta", "Upper Volta"), ("Rhodesia", "Rhodesia"), ("South Vietnam", "South Vietnam"),
])
def test_a_country_is_its_code(value, code):
    assert work(country=value).country == Signals(country=value).country == code


@pytest.mark.parametrize("value", ["XW", "XE", "Europe", "Narnia", "UK & Europe"])
def test_what_is_no_country_is_empty(value):
    signals = Signals(title="Dune", country=value)
    assert signals.country is None and work(country=value).country == ""
    assert signal_hash(signals) == signal_hash(Signals(title="Dune"))


def test_a_release_region_stays_as_written():
    assert Signals(region="Europe").region == "Europe"


def test_one_warning_for_each_value(caplog):
    country_or_empty.cache_clear()
    with caplog.at_level(logging.WARNING):
        for _ in range(3):
            Signals(country="Atlantis")
            work(country="Atlantis")
    assert [r.getMessage() for r in caplog.records] == ["'Atlantis' is not a country: left empty"]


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
    assert merge(work(), work(country="PT"), strict=False).country == "PT"
    assert merge(work(country="ES"), work(country="PT"), strict=False).country == "ES"
