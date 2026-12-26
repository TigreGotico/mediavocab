"""Tests for `MergeStrategy`, `IdentityConflict`, and §6.6 contract rules."""
import sys
from itertools import permutations

import pytest

from mediavocab import MediaType, Release, ReleaseStatus, Work
from mediavocab.text import (
    DEFAULT_STRATEGY,
    IdentityConflict,
    MergeStrategy,
    merge,
    merge_all,
    merge_releases,
    work_hash,
)

compare_module = sys.modules["mediavocab.text.compare"]


# ---------------------------------------------------------------------------
# MergeStrategy — defaults
# ---------------------------------------------------------------------------

def test_default_strategy_defaults():
    """Spec §6.6 — title 'longest', edition 'first', no priority."""
    s = MergeStrategy()
    assert s.title_strategy == "longest"
    assert s.edition_strategy == "first"
    assert s.provider_priority == []


# ---------------------------------------------------------------------------
# title_strategy
# ---------------------------------------------------------------------------

def test_title_strategy_longest_picks_longer():
    """Default ('longest') takes the longer spelling of one title."""
    a = Work(title="Tom & Jerry", media_type=MediaType.MOVIE)
    b = Work(title="Tom and Jerry", media_type=MediaType.MOVIE)
    assert merge(a, b).title == "Tom and Jerry"


def test_a_named_title_strategy_acts_on_a_conflict():
    a = Work(title="Inception", media_type=MediaType.MOVIE)
    b = Work(title="Inception: The Full Title", media_type=MediaType.MOVIE)
    m = merge(a, b, strategy=MergeStrategy(title_strategy="longest"), strict=False)
    assert m.title == "Inception: The Full Title"


def test_title_strategy_does_not_act_on_a_conflict_by_default():
    a = Work(title="Inception", media_type=MediaType.MOVIE)
    b = Work(title="Inception: The Full Title", media_type=MediaType.MOVIE)
    assert merge(a, b, strict=False).title == "Inception"


def test_title_strategy_first_keeps_first():
    a = Work(title="Inception", media_type=MediaType.MOVIE)
    b = Work(title="Inception: The Full Title", media_type=MediaType.MOVIE)
    m = merge(a, b, strategy=MergeStrategy(title_strategy="first"), strict=False)
    assert m.title == "Inception"


def test_title_strategy_handles_empty_titles():
    """A non-empty incoming title fills an (impossibly) empty base."""
    # title is required at construction so we exercise via model_copy.
    a = Work(title="x", media_type=MediaType.MOVIE).model_copy(update={"title": ""})
    b = Work(title="The Real Title", media_type=MediaType.MOVIE)
    m = merge(a, b)
    assert m.title == "The Real Title"


# ---------------------------------------------------------------------------
# edition_strategy — default 'first'
# ---------------------------------------------------------------------------

def test_edition_strategy_first_keeps_first():
    a = Work(title="x", media_type=MediaType.MOVIE, edition="Criterion")
    b = Work(title="x", media_type=MediaType.MOVIE, edition="Anniversary")
    m = merge(a, b, strict=False)
    assert m.edition == "Criterion"   # first non-empty wins


def test_edition_strategy_longest():
    a = Work(title="x", media_type=MediaType.MOVIE, edition="Criterion")
    b = Work(title="x", media_type=MediaType.MOVIE, edition="Anniversary Edition")
    m = merge(a, b, strategy=MergeStrategy(edition_strategy="longest"), strict=False)
    assert m.edition == "Anniversary Edition"


# ---------------------------------------------------------------------------
# release_status collapse (spec §6.6 rule 5)
# ---------------------------------------------------------------------------

def test_release_status_collapses_to_highest_confidence():
    """RELEASED > WITHDRAWN > ANNOUNCED > IN_PRODUCTION > CANCELLED > UNKNOWN."""
    a = Work(title="x", media_type=MediaType.MOVIE,
             release_status=ReleaseStatus.IN_PRODUCTION)
    b = Work(title="x", media_type=MediaType.MOVIE,
             release_status=ReleaseStatus.RELEASED)
    m = merge(a, b)
    assert m.release_status == ReleaseStatus.RELEASED


def test_release_status_keeps_higher_when_already_higher():
    a = Work(title="x", media_type=MediaType.MOVIE,
             release_status=ReleaseStatus.WITHDRAWN)
    b = Work(title="x", media_type=MediaType.MOVIE,
             release_status=ReleaseStatus.UNKNOWN)
    m = merge(a, b)
    assert m.release_status == ReleaseStatus.WITHDRAWN


def test_release_status_announced_beats_in_production():
    a = Work(title="x", media_type=MediaType.MOVIE,
             release_status=ReleaseStatus.IN_PRODUCTION)
    b = Work(title="x", media_type=MediaType.MOVIE,
             release_status=ReleaseStatus.ANNOUNCED)
    m = merge(a, b)
    assert m.release_status == ReleaseStatus.ANNOUNCED


# ---------------------------------------------------------------------------
# Identity conflict (strict mode)
# ---------------------------------------------------------------------------

def test_strict_merge_raises_on_year_conflict():
    a = Work(title="Inception", media_type=MediaType.MOVIE, year=2010)
    b = Work(title="Inception", media_type=MediaType.MOVIE, year=1999)
    with pytest.raises(IdentityConflict) as exc_info:
        merge(a, b, strict=True)
    assert exc_info.value.field == "year"
    assert 2010 in exc_info.value.values
    assert 1999 in exc_info.value.values


def test_strict_merge_raises_on_media_type_conflict():
    a = Work(title="Hotline", media_type=MediaType.MUSIC)
    b = Work(title="Hotline", media_type=MediaType.MOVIE)
    with pytest.raises(IdentityConflict) as exc_info:
        merge(a, b, strict=True)
    assert exc_info.value.field == "media_type"


def test_strict_merge_passes_when_identity_agrees():
    """Identical identity fields — no exception, normal merge."""
    a = Work(title="Inception", media_type=MediaType.MOVIE, year=2010,
             content_genres=["sci_fi"])
    b = Work(title="Inception", media_type=MediaType.MOVIE, year=2010,
             content_genres=["thriller"])
    m = merge(a, b, strict=True)
    assert set(m.content_genres) == {"sci_fi", "thriller"}


def test_a_strategy_refuses_an_unknown_field():
    with pytest.raises(ValueError, match="Extra inputs are not permitted"):
        MergeStrategy(titel_strategy="first")


def test_loose_merge_does_not_raise_on_year_conflict():
    a = Work(title="Inception", media_type=MediaType.MOVIE, year=2010)
    b = Work(title="Inception", media_type=MediaType.MOVIE, year=1999)
    assert merge(a, b, strict=False).year == 2010


def _film(year):
    return Work(title="Dune", media_type=MediaType.MOVIE, year=year)


@pytest.mark.parametrize("merge_two, first, second", [
    (merge, _film(1984), _film(2021)),
    (lambda *works: merge_all(works), _film(1984), _film(2021)),
    (merge_releases, Release(work=_film(1984), codec="h264"), Release(work=_film(1984), codec="hevc")),
    (merge_releases, Release(work=_film(1984)), Release(work=_film(2021))),
], ids=["works", "merge_all", "codecs", "releases of two works"])
def test_a_merge_of_two_records_raises_by_default(merge_two, first, second):
    with pytest.raises(IdentityConflict):
        merge_two(first, second)


def test_identity_conflict_message_is_informative():
    a = Work(title="x", media_type=MediaType.MOVIE, year=2010)
    b = Work(title="x", media_type=MediaType.MOVIE, year=2020)
    with pytest.raises(IdentityConflict, match="year"):
        merge(a, b, strict=True)


# ---------------------------------------------------------------------------
# IdentityConflict is a ValueError (for callers that catch ValueError)
# ---------------------------------------------------------------------------

def test_identity_conflict_is_value_error():
    """IdentityConflict subclasses ValueError so generic try/except works."""
    a = Work(title="x", media_type=MediaType.MOVIE, year=2010)
    b = Work(title="x", media_type=MediaType.MOVIE, year=2020)
    with pytest.raises(ValueError):
        merge(a, b, strict=True)


# ---------------------------------------------------------------------------
# Top-level re-exports (spec §6.6 names accessible from mediavocab)
# ---------------------------------------------------------------------------

def test_mergestrategy_importable_from_top_level():
    import mediavocab
    assert mediavocab.MergeStrategy is MergeStrategy
    assert mediavocab.IdentityConflict is IdentityConflict
    assert mediavocab.DEFAULT_STRATEGY is DEFAULT_STRATEGY


def test_country_slot_importable_from_text():
    from mediavocab.text import country_slot
    from mediavocab import MediaType, Work
    w = Work(title="x", media_type=MediaType.MUSIC, country="GB")
    assert country_slot(w) == "GB"


def test_merge_keeps_the_first_country():
    a = Work(title="A", media_type=MediaType.MOVIE, country="US")
    b = Work(title="A", media_type=MediaType.MOVIE, country="GB")
    assert merge(a, b, strict=False).country == "US"


def test_merge_takes_a_country_when_the_base_has_none():
    a = Work(title="A", media_type=MediaType.MOVIE)
    b = Work(title="A", media_type=MediaType.MOVIE, country="GB")
    c = Work(title="A", media_type=MediaType.MOVIE, country="US")
    m = merge(a, b, c, strict=False)
    assert m.country == "GB"



def test_merge_all_passes_the_strategy_on_only_when_one_is_given():
    works = [Work(title="Inception", media_type=MediaType.MOVIE),
             Work(title="Inception: The Full Title", media_type=MediaType.MOVIE)]
    assert merge_all(works, strict=False).title == "Inception"
    assert merge_all(works, strategy=DEFAULT_STRATEGY, strict=False).title == "Inception: The Full Title"


@pytest.mark.parametrize("first, second, kept", [
    ("Blade Runner", "blade runner ", "Blade Runner"),
    ("blade runner ", "Blade Runner", "blade runner"),
    ("  Blade Runner", "Blade Runner", "Blade Runner"),
    ("Tom & Jerry    ", "Tom and Jerry", "Tom and Jerry"),
])
def test_title_length_leaves_out_outer_spaces(first, second, kept):
    a = Work(title=first, media_type=MediaType.MOVIE, year=1982)
    b = Work(title=second, media_type=MediaType.MOVIE, year=1982)
    assert merge(a, b).title == kept
    assert work_hash(merge(a, b)) == work_hash(Work(title=kept, media_type=MediaType.MOVIE, year=1982))


def test_a_spaced_title_is_no_other_title():
    a = Work(title="Blade Runner ", media_type=MediaType.MOVIE, aka=["Android"])
    b = Work(title="Android ", media_type=MediaType.MOVIE)
    m = merge(a, b)
    assert (m.title, m.aka) == ("Blade Runner", ["Android"])


def test_edition_length_leaves_out_outer_spaces():
    a = Work(title="x", media_type=MediaType.MOVIE, edition="Criterion")
    b = Work(title="x", media_type=MediaType.MOVIE, edition="criterion  ")
    assert merge(a, b, strategy=MergeStrategy(edition_strategy="longest")).edition == "Criterion"


# ---------------------------------------------------------------------------
# provider_priority
# ---------------------------------------------------------------------------

def _record(year=None, edition="", **ids):
    return Work(title="Dune", media_type=MediaType.MOVIE, year=year, edition=edition, external_ids=ids)


def _prefer(*names):
    return MergeStrategy(provider_priority=list(names))


@pytest.mark.parametrize("providers, edition, ids", [
    (["a", "b", "c"], "Second", {"imdb": "tt2", "tmdb": "1"}),
    (["b", "a", "c"], "First", {"imdb": "tt1", "tmdb": "1"}),
    # A provider that the list does not name keeps its place, after the named ones.
    (["x", "y", "b"], "Third", {"imdb": "tt3", "tmdb": "1"}),
], ids=["second-preferred", "first-preferred", "unlisted"])
def test_the_preferred_provider_wins(providers, edition, ids):
    records = [_record(edition="First", imdb="tt1", tmdb="1"), _record(edition="Second", imdb="tt2"),
               _record(edition="Third", imdb="tt3")]
    for joined in (merge(*records, strategy=_prefer("b"), strict=False, providers=providers),
                   merge_all(records, strategy=_prefer("b"), strict=False, providers=providers)):
        assert (joined.edition, joined.external_ids) == (edition, ids)


def test_unlisted_records_keep_their_order():
    records = [_record(edition=name) for name in ("x", "y", "z")]
    assert merge(*records, strategy=_prefer("b"), strict=False, providers=["p", "q", "r"]).edition == "x"


def test_the_preferred_release_and_its_work_stay():
    releases = [Release(work=_record(edition=name), uri=f"file:///{name}") for name in ("a", "b")]
    joined = merge_releases(*releases, strategy=_prefer("b"), strict=False, providers=["a", "b"])
    assert (joined.uri, joined.work.edition) == ("file:///b", "b")


@pytest.mark.parametrize("join", [
    lambda records, **kwargs: merge(*records, **kwargs),
    merge_all,
    lambda records, **kwargs: merge_releases(*(Release(work=r) for r in records), **kwargs),
], ids=["merge", "merge_all", "merge_releases"])
def test_providers_has_one_name_for_each_record(join):
    for names in (["a"], ["a", "b", "c"]):
        with pytest.raises(ValueError, match=f"{len(names)} names for 2 records"):
            join([_record(), _record()], providers=names)


@pytest.mark.parametrize("join", [
    lambda a, b, **kwargs: merge(a, b, **kwargs),
    lambda a, b, **kwargs: merge_releases(Release(work=a), Release(work=b), **kwargs),
], ids=["merge", "merge_releases"])
def test_a_conflict_holds_the_values_in_the_order_of_the_caller(join):
    with pytest.raises(IdentityConflict) as raised:
        join(_record(1984), _record(2021), strategy=_prefer("b"), providers=["a", "b"])
    assert (raised.value.field, raised.value.values) == ("year", [1984, 2021])


@pytest.mark.parametrize("years", list(permutations((2000, 2001, 2002))))
def test_a_priority_does_not_change_whether_a_merge_raises(years):
    def outcome(**kwargs):
        try:
            merge(*(_record(year) for year in years), **kwargs)
        except IdentityConflict as error:
            return error.field, error.values

    for preferred in ("a", "b", "c"):
        assert outcome(strategy=_prefer(preferred), providers=["a", "b", "c"]) == outcome()


def test_a_priority_without_providers_warns_once(caplog):
    compare_module._warn_unread_priority.cache_clear()
    records = [_record(edition="First"), _record(edition="Second")]
    for _ in range(2):
        assert merge(*records, strategy=_prefer("b"), strict=False).edition == "First"
    assert [r.getMessage() for r in caplog.records if "provider_priority" in r.getMessage()] == [
        "merge: provider_priority has no effect without providers"]


def test_providers_without_a_priority_change_nothing():
    records = [_record(1984), _record(edition="Second")]
    assert merge(*records, providers=["a", "b"]) == merge(*records)


@pytest.mark.parametrize("strict", [True, False])
def test_the_dropped_id_warning_names_the_value_that_is_dropped(strict, caplog):
    compare_module._log_conflict.cache_clear()
    records = [_record(imdb="tt1"), _record(imdb="tt2")]
    joined = merge(*records, strategy=_prefer("b"), strict=strict, providers=["a", "b"])
    assert joined.external_ids == {"imdb": "tt2"}
    assert [r.getMessage() for r in caplog.records] == [
        "merge: 'Dune' and 'Dune': external_ids[imdb] differs, 'tt2' and 'tt1': kept the first"]
