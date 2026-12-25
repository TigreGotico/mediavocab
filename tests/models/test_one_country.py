"""`country` is one input on Work, and a country is a code or empty."""
import logging

import pytest

from mediavocab import MediaType, Release, Signals, Work, signal_hash
from mediavocab.text import release_hash, work_hash
from mediavocab.text.iso import country_or_empty

SLOTS = ("production_country", "publication_country", "broadcaster_country")


def work(media_type=MediaType.MOVIE, **kw):
    return Work(title="Dune", media_type=media_type, **kw)


@pytest.mark.parametrize("media_type, slot", [
    (MediaType.MOVIE, "production_country"), (MediaType.MUSIC, "publication_country"),
    (MediaType.RADIO, "broadcaster_country"), (MediaType.PLAYLIST, "production_country"),
    ("music", "publication_country"),
])
def test_country_fills_the_slot_of_the_media_type(media_type, slot):
    new = work(media_type, country="PT")
    old = work(media_type, **{slot: "PT"})
    assert new.country == getattr(new, slot) == "PT"
    assert new == old
    assert work_hash(new) == work_hash(old)
    assert release_hash(Release(work=new)) == release_hash(Release(work=old))


@pytest.mark.parametrize("slot", SLOTS)
def test_an_old_name_reads_back_on_each_media_type(slot):
    item = work(MediaType.MUSIC, **{slot: "PT"})
    assert (item.country, getattr(item, slot)) == ("PT", "PT")


def test_a_dump_holds_country_and_the_old_names_and_loads():
    item = work(MediaType.RADIO, country="PT")
    dump = item.model_dump()
    assert {k: dump[k] for k in ("country", *SLOTS)} == {
        "country": "PT", "production_country": "", "publication_country": "",
        "broadcaster_country": "PT"}
    assert Work(**dump) == item
    assert Work.model_validate_json(item.model_dump_json()) == item
    assert Release.model_validate(Release(work=item).model_dump()).work == item
    old_dump = {k: v for k, v in dump.items() if k != "country"}
    assert Work(**old_dump) == item
    assert Work(**work().model_dump()).country == ""
    assert "country" in Work.model_json_schema(mode="serialization")["$defs"]["Work"]["properties"]


@pytest.mark.parametrize("kw", [
    {"country": "PT", "broadcaster_country": "ES"},
    {"production_country": "PT", "publication_country": "ES"},
    {"production_country": "PT", "publication_country": "PT"},
    {"country": "PT", "production_country": "PT", "publication_country": "ES"},
])
def test_two_values_in_one_call_raise(kw):
    with pytest.raises(ValueError, match="at most one"):
        work(**kw)


def test_one_value_under_two_names_is_one_value():
    assert work(MediaType.MUSIC, country="UK", publication_country="GB").publication_country == "GB"
    assert work(country="PT", production_country="Europe").production_country == "PT"
    assert work(country="Europe", production_country="PT").production_country == "PT"


def test_model_copy_sets_country():
    item = work(MediaType.MOVIE, publication_country="US")
    copy = item.model_copy(update={"country": "PT"})
    assert (copy.country, copy.publication_country, copy.production_country) == ("PT", "PT", "")
    assert work(MediaType.RADIO).model_copy(update={"country": "PT"}).broadcaster_country == "PT"
    assert item.country == "US"


def test_country_reads_the_slot_of_an_earlier_media_type():
    copy = work(MediaType.RADIO, country="PT").model_copy(update={"media_type": MediaType.MUSIC})
    assigned = work(MediaType.RADIO, country="PT")
    assigned.media_type = MediaType.MUSIC
    for item in (copy, assigned):
        assert (item.country, item.broadcaster_country, item.publication_country) == ("PT", "PT", "")
        assert Work(**item.model_dump()) == item
    assert copy.model_copy(update={"country": "ES"}).broadcaster_country == "ES"


def test_from_signals_and_its_overrides():
    signals = Signals(title="Dune", medium=MediaType.MUSIC, country="UK")
    assert Work.from_signals(signals).publication_country == "GB"
    assert Work.from_signals(signals, country="PT").country == "PT"


@pytest.mark.parametrize("value, code", [
    ("UK", "GB"), ("usa", "US"), ("Portugal", "PT"), (" pt ", "PT"),
    ("England", "GB"), ("Scotland", "GB"), ("Wales", "GB"), ("Northern Ireland", "GB"),
    ("Britain", "GB"), ("Great Britain", "GB"),
    ("XC", "Czechoslovakia"), ("XG", "East Germany"),
    ("Kosovo", "XK"), ("xk", "XK"), ("XKX", "XK"),
    ("USSR", "USSR"), ("SU", "SU"), ("Yugoslavia", "Yugoslavia"),
])
def test_a_country_is_its_code(value, code):
    signals = Signals(country=value, region=value)
    assert (signals.country, signals.region) == (code, code)
    for slot in SLOTS:
        assert getattr(work(**{slot: value}), slot) == code
    assert work(country=value).country == code


@pytest.mark.parametrize("value", ["XW", "XE", "Europe", "Narnia", "UK & Europe"])
def test_what_is_no_country_is_empty(value):
    signals = Signals(title="Dune", country=value, region=value)
    assert (signals.country, signals.region) == (None, None)
    assert signal_hash(signals) == signal_hash(Signals(title="Dune"))
    assert work(production_country=value).country == ""
    assert work(country=value).country == ""


def test_one_warning_for_each_value(caplog):
    with caplog.at_level(logging.WARNING):
        for _ in range(3):
            Signals(country="Atlantis")
            Signals(region="Atlantis")
            work(country="Atlantis")
    assert [r.getMessage() for r in caplog.records] == ["'Atlantis' is not a country: left empty"]


@pytest.mark.parametrize("code, name", [("XC", "Czechoslovakia"), ("XG", "East Germany")])
def test_an_old_state_code_hashes_as_its_name(code, name):
    assert signal_hash(Signals(country=code)) == signal_hash(Signals(country=name))
    assert work_hash(work(country=code)) == work_hash(work(country=name))


def test_a_long_run_of_one_value_logs_one_line(caplog):
    country_or_empty.cache_clear()
    with caplog.at_level(logging.WARNING):
        for _ in range(100_000):
            Signals(country="XW")
    assert len(caplog.records) == 1


def test_the_memory_of_warned_values_has_a_limit():
    for number in range(3000):
        country_or_empty(f"nowhere {number}")
    assert country_or_empty.cache_info().currsize == 1024
