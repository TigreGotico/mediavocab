"""`country` is one input on Work beside the three country slots."""
import pytest
from pydantic import ValidationError

from mediavocab import MediaType, Release, Signals, Work
from mediavocab.text import release_hash, work_hash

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


@pytest.mark.parametrize("value", [
    "UK", "usa", " pt ", "England", "XW", "XE", "Europe", "Worldwide", "USSR", "Narnia",
])
def test_a_value_stays_as_written(value):
    for item in (work(country=value), work(production_country=value)):
        assert item.country == item.production_country == value
    signals = Signals(country=value, region=value)
    assert (signals.country, signals.region) == (value, value)


DUMPS = [
    {}, {"exclude_defaults": True}, {"exclude_unset": True},
    {"include": {"title", "media_type", "production_country"}},
    {"exclude": {"publication_country", "broadcaster_country"}},
]


@pytest.mark.parametrize("how", DUMPS)
def test_a_dump_holds_no_country_and_loads(how):
    item = work(country="PT")
    dump = item.model_dump(**how)
    assert "country" not in dump
    assert dump["production_country"] == "PT"
    assert Work(**dump) == item


@pytest.mark.parametrize("how", DUMPS)
@pytest.mark.parametrize("edit, expected", [
    ({"production_country": ""}, ("", "", "")),
    ({"production_country": "ES"}, ("ES", "", "")),
    ({"production_country": "", "publication_country": "ES"}, ("", "ES", "")),
])
def test_an_edited_dump_reads_as_its_slots(how, edit, expected):
    item = Work(**{**work(production_country="PT").model_dump(**how), **edit})
    assert tuple(getattr(item, slot) for slot in SLOTS) == expected
    assert item.country == "".join(expected)


@pytest.mark.parametrize("media_type, slot", [
    (MediaType.MOVIE, "production_country"), (MediaType.MUSIC, "publication_country"),
    (MediaType.RADIO, "broadcaster_country"),
])
def test_a_dump_that_holds_only_country_loads(media_type, slot):
    dump = work(media_type).model_dump(exclude=set(SLOTS))
    item = Work.model_validate({**dump, "country": "PT"})
    assert item == work(media_type, **{slot: "PT"})


@pytest.mark.parametrize("kw", [
    {"country": "PT", "production_country": "ES"},
    {"country": "PT", "broadcaster_country": "ES"},
    {"country": "UK", "production_country": "GB"},
    {"production_country": "PT", "publication_country": "ES"},
    {"production_country": "PT", "publication_country": "PT"},
    {"country": "PT", "production_country": "PT", "publication_country": "ES"},
    {"country": "PT", "production_country": ""},
    {"country": "", "production_country": "PT"},
    {"country": "PT", "production_country": "PT", "publication_country": ""},
])
def test_two_values_in_one_call_raise(kw):
    with pytest.raises(ValueError, match="at most one|different values"):
        work(**kw)


def test_one_value_under_two_names_is_one_value():
    assert work(MediaType.MUSIC, country="PT", publication_country="PT").publication_country == "PT"
    assert work(country="PT", publication_country="PT").production_country == ""


@pytest.mark.parametrize("name", ["country", "production_country"])
def test_a_value_that_is_no_text_raises(name):
    with pytest.raises(ValueError, match="valid string"):
        work(**{name: 5})


def test_no_country_is_no_value():
    assert work(country=None).country == ""
    assert work(country=None, production_country="PT").country == "PT"
    assert work(country="").country == ""


def test_country_stays_text_after_a_copy_with_none_slots():
    assert work().model_copy(update=dict.fromkeys(SLOTS)).country == ""


def test_a_media_type_that_is_no_text_raises_a_validation_error():
    with pytest.raises(ValidationError):
        Work(title="Dune", media_type=["movie"], country="PT")


def test_model_copy_sets_country_as_given():
    item = work(MediaType.MOVIE, publication_country="US")
    copy = item.model_copy(update={"country": "uk"})
    assert (copy.country, copy.publication_country, copy.production_country) == ("uk", "uk", "")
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
    assert Work.from_signals(signals).publication_country == "UK"
    assert Work.from_signals(signals, country="PT").country == "PT"
    assert Work.from_signals(signals, country=None).country == "UK"
