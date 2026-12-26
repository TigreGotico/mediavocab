"""Tests for `MergeStrategy`, `IdentityConflict`, and §6.6 contract rules."""
import random
import sys
from itertools import permutations

import pytest

from mediavocab import (
    AvailabilityWindow,
    Chapter,
    Credit,
    EntityKind,
    EntityRef,
    MediaType,
    RelationRole,
    Release,
    ReleaseStatus,
    Work,
)
from mediavocab.helpers import is_available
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


def _person(name):
    return Credit(entity=EntityRef(name=name, kind=EntityKind.PERSON), relation_role=RelationRole.DIRECTOR)


def _three_films(years=(1984, 1984, 1984), directors=False):
    def film(title, year, genre, director, **kwargs):
        credits = [_person(director)] if directors else []
        return Work(title=title, media_type=MediaType.MOVIE, year=year, content_genres=[genre], credits=credits, **kwargs)

    return [film("Dune", years[0], "g_link", "Ann Lee", aka=["Der Wüstenplanet"]),
            film("Dune", years[1], "g_imdb", "Bo Kim", original_languages=["en"]),
            film("Der Wüstenplanet", years[2], "g_tmdb", "Cy Poe")]


@pytest.mark.parametrize("years, directors", [((1984, 1984, 1984), False), ((2001, 2000, 2002), True)],
                         ids=["other-title", "years-in-steps"])
def test_a_priority_keeps_each_list_of_a_strict_merge(years, directors):
    names = ["tvdb", "imdb", "tmdb"]
    joined = merge(*_three_films(years, directors), strategy=_prefer("tmdb", "imdb"), providers=names)
    assert sorted(joined.content_genres) == ["g_imdb", "g_link", "g_tmdb"]
    assert joined.original_languages == ["en"]
    assert sorted(c.entity.name for c in joined.credits) == (["Ann Lee", "Bo Kim", "Cy Poe"] if directors else [])
    assert joined.year == years[2]
    plain = merge(*_three_films(years, directors))
    assert (joined.title, joined.aka) == (plain.title, plain.aka)


def test_a_preferred_title_moves_the_other_one_to_aka():
    strategy = MergeStrategy(provider_priority=["imdb"], title_strategy="first")
    joined = merge(*_three_films(), strategy=strategy, providers=["tvdb", "tmdb", "imdb"])
    assert (joined.title, joined.aka) == ("Der Wüstenplanet", ["Dune"])


_POOL = {
    "title": ["Dune", "dune", "Der Wüstenplanet"], "year": [None, 1983, 1984], "country": ["", "US"],
    "runtime": [None, 8000.0, 8100.0], "edition": ["", "Cut", "Final Cut"], "content_genres": [[], ["a"], ["b", "c"]],
    "original_languages": [[], ["en"], ["de"]], "aka": [[], ["Der Wüstenplanet"], ["Dune Part"]],
    "credits": [[], [_person("Ann Lee")], [_person("ann lee")], [_person("Bo Kim")]],
    "external_ids": [{}, {"imdb": "tt1"}, {"wikidata": "Q1"}],
}
_RELEASE_POOL = {
    "container": ["", "mp4"], "subtitle_languages": [[], ["en"], ["pt"]], "region_locked": [None, True, False],
    "regions_available": [[], ["US"], ["PT"]],
    "availability_windows": [[], [AvailabilityWindow(start="2000", end="2002")],
                             [AvailabilityWindow(start="2001", end="2003")],
                             [AvailabilityWindow(start="2004", end="2005")]],
    "chapters": [[], [Chapter(offset=0, title="x")], [Chapter(offset=0, title="y")]],
}


def _draw(rng, pool):
    return {name: rng.choice(values) for name, values in pool.items()}


def _release(rng):
    fields = _draw(rng, _RELEASE_POOL)
    if fields["region_locked"] is False:
        fields["regions_available"] = []
    return Release(work=Work(media_type=MediaType.MOVIE, **_draw(rng, _POOL)), **fields)


def _lists(work):
    return {"titles": {t.casefold() for t in (work.title, *work.aka)}, "genres": work.content_genres, "languages": work.original_languages,
            "credits": work.credits}


@pytest.mark.parametrize("releases", [False, True], ids=["merge", "merge_releases"])
def test_a_strict_merge_holds_the_same_lists_with_and_without_a_priority(releases):
    rng = random.Random(7)
    passed = 0
    for _ in range(4000):
        records = [_release(rng) for _ in range(3)]
        if not releases:
            records = [r.work for r in records]
        join = merge_releases if releases else merge
        try:
            plain = join(*records)
        except IdentityConflict:
            with pytest.raises(IdentityConflict):
                join(*records, strategy=_prefer("c", "b"), providers=["a", "b", "c"])
            continue
        preferred = join(*records, strategy=_prefer("c", "b"), providers=["a", "b", "c"])
        passed += 1
        if not releases:
            assert _lists(preferred) == _lists(plain)
            continue
        for name in ("subtitle_languages", "availability_windows", "chapters"):
            assert getattr(preferred, name) == getattr(plain, name), name
        # The lock and its regions are those of the records sorted by hand.
        try:
            by_hand = merge_releases(records[2], records[1], records[0])
        except IdentityConflict:
            # No strict merge by hand: each region of the preferred release is still there.
            assert set(preferred.regions_available) >= set(records[2].regions_available)
        else:
            assert (preferred.region_locked, preferred.regions_available) == (
                by_hand.region_locked, by_hand.regions_available)
        ours, theirs = _lists(preferred.work), _lists(plain.work)
        assert ours.pop("titles") >= theirs.pop("titles") and ours == theirs
        assert preferred.region_locked is not False or not preferred.regions_available
        Release.model_validate(preferred.model_dump())
    assert passed > 100


def test_an_order_that_does_not_change_needs_one_pass(monkeypatch):
    calls = []
    real = compare_module._merge_works
    monkeypatch.setattr(compare_module, "_merge_works", lambda *a, **k: calls.append(1) or real(*a, **k))
    merge(_record(), _record(), strategy=_prefer("a"), providers=["a", "b"])
    assert len(calls) == 1


@pytest.mark.parametrize("first, second, available", [
    ((False, []), (True, ["GB", "PT"]), {"GB": True, "PT": True, "US": False}),
    ((True, ["GB", "PT"]), (False, []), {"GB": True, "PT": True, "US": True}),
    ((True, ["US"]), (True, ["GB", "PT"]), {"GB": True, "PT": True, "US": True}),
], ids=["preferred-locks", "preferred-unlocks", "both-lock"])
def test_the_lock_and_its_regions_follow_the_priority(first, second, available):
    releases = [Release(work=_record(), region_locked=locked, regions_available=regions)
                for locked, regions in (first, second)]
    joined = merge_releases(*releases, strategy=_prefer("b"), providers=["a", "b"])
    assert {region: is_available(joined, region) for region in available} == available
    assert joined == merge_releases(*releases[::-1])


@pytest.mark.parametrize("blank", ["", "  "])
def test_a_blank_id_of_the_preferred_work_replaces_nothing(blank):
    releases = [Release(work=_record(imdb="tt1"), external_ids={"imdb": "tt2"}),
                Release(work=_record(imdb=blank), external_ids={"imdb": blank})]
    joined = merge_releases(*releases, strategy=_prefer("b"), providers=["a", "b"])
    assert (joined.work.external_ids, joined.external_ids) == ({"imdb": "tt1"}, {"imdb": "tt2"})


@pytest.mark.parametrize("field, strategy, kept", [
    ("title", None, "the first"),
    ("title", MergeStrategy(), "'Ronin Returns'"),
    ("title", MergeStrategy(title_strategy="first"), "the first"),
    ("title", MergeStrategy(title_strategy="newest"), "the first"),
    ("edition", None, "the first"),
    ("edition", MergeStrategy(), "the first"),
    ("edition", MergeStrategy(edition_strategy="longest"), "'Final Cut'"),
    ("edition", MergeStrategy(edition_strategy="newest"), "the first"),
])
def test_the_warning_names_the_value_that_stays(field, strategy, kept, caplog):
    compare_module._log_conflict.cache_clear()
    values = {"title": ("Heat", "Ronin Returns"), "edition": ("Cut", "Final Cut")}[field]
    first, second = (Work(media_type=MediaType.MOVIE, **{"title": "Heat", field: value}) for value in values)
    joined = merge(first, second, strict=False, strategy=strategy)
    assert getattr(joined, field) == (values[1] if kept != "the first" else values[0])
    assert [r.getMessage().rsplit(": kept ", 1)[1] for r in caplog.records
            if f": {field} differs" in r.getMessage()] == [kept]


def test_merge_releases_keeps_the_first_title_with_each_strategy(caplog):
    compare_module._log_conflict.cache_clear()
    releases = [Release(work=Work(title=t, media_type=MediaType.MOVIE)) for t in ("Heat", "Ronin Returns")]
    assert merge_releases(*releases, strict=False, strategy=MergeStrategy()).work.title == "Heat"
    assert [r.getMessage().rsplit(": kept ", 1)[1] for r in caplog.records] == ["the first"]
