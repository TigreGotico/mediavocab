"""Known defects, one row each. A row is strict: when its defect is repaired,
it turns red until the test moves to the file of the repaired code."""
import pytest
from pydantic import ValidationError

from mediavocab import (
    AccessibilityKind, Appearance, ContentForm, Credit, EntityKind, EntityRef,
    MediaType, PictureFormat, PlaybackType, ProgrammeFormat, Release,
    ReleaseStatus, Signals, StreamMode, Work, WorkRelation, WorkRelationKind,
)
from mediavocab.models.signals import compare_signals, merge_signals, signal_hash
from mediavocab.text import (
    MergeStrategy, classify_video, compare, merge, merge_releases, normalise_title,
    parse_title, score, work_hash,
)
from mediavocab.text.compare import IdentityConflict

DID_NOT_RAISE = pytest.fail.Exception


def movie(**kwargs):
    return Work(title="Dune", media_type=MediaType.MOVIE, **kwargs)


def release(**kwargs):
    return Release(work=kwargs.pop("work", movie()), **kwargs)


def song(artist):
    return Work(title="Intro", media_type=MediaType.MUSIC, credits=[
        Credit(entity=EntityRef(name=artist, kind=EntityKind.PERSON), role="Performer")])


def raises(error, call):
    with pytest.raises(error):
        call()


def equal(call, expected):
    assert call() == expected


def joined(field, first, second):
    merged = merge(movie(**{field: [first]}), movie(**{field: [second]}))
    assert getattr(merged, field) == [first, second]


def director(name):
    return Credit(entity=EntityRef(name=name, kind=EntityKind.PERSON), role="Director")


def track(title, position):
    return Appearance(work=Work(title=title, media_type=MediaType.MUSIC), position=position)


def adapted_from(title):
    return WorkRelation(kind=WorkRelationKind.ADAPTED_FROM, target=Work(title=title, media_type=MediaType.MOVIE))


def merged_signals(field, value):
    merged = merge_signals(Signals(title="Dune"), Signals(title="Dune", **{field: value}))
    assert getattr(merged, field) == value


def candidate_keys():
    from mediavocab.text import match_keys
    dune = match_keys(movie())
    assert dune & match_keys(movie(year=2021))
    assert not dune & match_keys(Work(title="Arrival", media_type=MediaType.MOVIE))
    assert not dune & match_keys(Work(title="Dune", media_type=MediaType.BOOK))


def priority_wins():
    # A Work has no provider field: a key of external_ids stands for the provider.
    first = movie(external_ids={"tmdb": "841"}, extra={"tagline": "first"})
    second = movie(external_ids={"imdb": "tt0087182"}, extra={"tagline": "second"})
    merged = merge(first, second, strategy=MergeStrategy(provider_priority=["imdb"]))
    assert merged.extra["tagline"] == "second"


def one_hash(digest, record, field, first, second):
    assert digest(record(**{field: first})) == digest(record(**{field: second}))


def external_id(key, value, field, expected):
    model = movie(external_ids={key: value}).external_ids_model
    assert getattr(model, field) == expected


def bad_id_keeps_the_others():
    work = movie(external_ids={"tvdb": "abc", "imdb": "tt0087182"})
    assert work.external_ids_model.imdb == "tt0087182"


def assign_text_as_year():
    movie().year = "abc"


def classified(title, field, expected, **kwargs):
    assert getattr(classify_video(title, **kwargs), field) == expected


def not_radio(title):
    assert classify_video(title, is_live=True).media_type is not MediaType.RADIO


def parsed(raw, title, year=None):
    result = parse_title(raw)
    assert (result.title, result.year, result.episode) == (title, year, None)


def normalised(raw, expected):
    assert normalise_title(raw) == expected


ROWS = {
    "merge-identity": [
        # The repair changes test_loose_merge_does_not_raise_on_year_conflict.
        ("merge-two-years", raises,
         (IdentityConflict, lambda: merge(movie(year=1984), movie(year=2021))), DID_NOT_RAISE),
        ("merge-two-codecs", raises,
         (IdentityConflict, lambda: merge_releases(release(codec="h264"), release(codec="hevc"))), DID_NOT_RAISE),
        ("merge-releases-of-two-works", raises,
         (IdentityConflict, lambda: merge_releases(release(work=movie(year=1984)), release(work=movie(year=2021)))),
         DID_NOT_RAISE),
        ("merge-provider-priority", priority_wins, ()),
    ],
    "merge-loses": [
        ("merge-credits", joined, ("credits", director("David Lynch"), director("Denis Villeneuve"))),
        ("merge-tracklist", joined, ("tracklist", track("Intro", 1), track("Outro", 2))),
        ("merge-relations", joined, ("relations", adapted_from("Nosferatu"), adapted_from("Dracula"))),
        ("merge-announced", equal,
         (lambda: merge(movie(), movie(release_status=ReleaseStatus.ANNOUNCED)).release_status,
          ReleaseStatus.ANNOUNCED)),
        ("merge-releases-announced", equal,
         (lambda: merge_releases(release(), release(release_status=ReleaseStatus.ANNOUNCED)).release_status,
          ReleaseStatus.ANNOUNCED)),
        ("merge-releases-confidence", equal,
         (lambda: merge_releases(release(), release(match_confidence=0.9)).match_confidence, 0.9)),
        ("merge-releases-stream-mode", equal,
         (lambda: merge_releases(release(), release(stream_mode=StreamMode.CONTINUOUS)).stream_mode,
          StreamMode.CONTINUOUS)),
        ("merge-signals-playback", merged_signals, ("playback_type", PlaybackType.AUDIO)),
        ("merge-signals-programme", merged_signals, ("programme_format", ProgrammeFormat.DOCUMENTARY)),
        ("merge-signals-picture", merged_signals, ("picture_format", list(PictureFormat)[0])),
        ("merge-signals-accessibility", merged_signals, ("accessibility", [list(AccessibilityKind)[0]])),
    ],
    "hash-compare": [
        ("trailer-conflicts-with-film", equal,
         (lambda: bool(compare_signals(Signals(title="Dune", medium=MediaType.MOVIE),
                                       Signals(title="Dune", medium=MediaType.MOVIE,
                                               content_form=ContentForm.TRAILER))), True)),
        ("two-songs-named-intro", equal,
         (lambda: work_hash(song("The xx")) == work_hash(song("M83")), False)),
        ("score-language-codes", equal, (lambda: score(movie(language="en"), movie(language="eng")), 1.0)),
        ("score-country-codes", equal,
         (lambda: score(movie(production_country="US"), movie(production_country="USA")), 1.0)),
        ("edition-punctuation", equal,
         (lambda: compare_signals(Signals(edition="Director's Cut"), Signals(edition="Directors Cut")), [])),
        ("blu-ray-spelling", equal,
         (lambda: compare(movie(source_format="Blu-ray"), movie(source_format="BluRay")), [])),
        ("match-keys", candidate_keys, (), ImportError),
        ("work-hash-edition", one_hash, (work_hash, movie, "edition", "Director's Cut", "Directors Cut")),
        ("work-hash-blu-ray", one_hash, (work_hash, movie, "source_format", "Blu-ray", "BluRay")),
        ("signal-hash-edition", one_hash, (signal_hash, Signals, "edition", "Director's Cut", "Directors Cut")),
        ("signal-hash-blu-ray", one_hash, (signal_hash, Signals, "source_format", "Blu-ray", "BluRay")),
    ],
    "strict-models": [
        ("unknown-field", raises, (ValidationError, lambda: movie(yaer=1984)), DID_NOT_RAISE),
        ("negative-runtime", raises, (ValidationError, lambda: movie(runtime=-5)), DID_NOT_RAISE),
        ("unknown-country", raises, (ValidationError, lambda: movie(production_country="Narnia")), DID_NOT_RAISE),
        ("assigned-year", raises, (ValidationError, assign_text_as_year), DID_NOT_RAISE),
    ],
    "external-ids": [
        ("tmdb", external_id, ("tmdb", "603", "tmdb_movie", 603)),
        ("anilist", external_id, ("anilist", "1", "anilist_id", 1)),
        ("igdb", external_id, ("igdb", "1942", "igdb_id", 1942)),
        ("one-bad-id", bad_id_keeps_the_others, (), ValidationError),
    ],
    "classify": [
        ("trailer-park-boys", classified,
         ("Trailer Park Boys S01E01", "content_form", ContentForm.PRIMARY)),
        ("trailer-park-boys-episode", classified,
         ("Trailer Park Boys episode 3", "media_type", MediaType.EPISODIC_SERIES)),
        ("one-piece-episode", classified,
         ("One Piece episode 5", "media_type", MediaType.EPISODIC_SERIES)),
        ("am-as-a-time", not_radio, ("Mass at ten am",)),
    ],
    "parse-numbers": [
        ("blade-runner-2049", parsed, ("Blade Runner 2049", "Blade Runner 2049")),
        ("2001-a-space-odyssey", parsed, ("2001 A Space Odyssey", "2001 A Space Odyssey")),
        ("godfather-part-2", parsed, ("The Godfather Part 2", "The Godfather Part 2")),
    ],
    "#33": [
        ("edition-article", parsed, ("Blade Runner: The Director's Cut [1992] [Blu-ray]", "Blade Runner", 1992)),
        ("final-cut", parsed, ("Blade Runner - The Final Cut (1982)", "Blade Runner", 1982)),
        ("dotted-release-name", parsed, ("Dune.Part.Two.2024.1080p.BluRay.x264-GROUP", "Dune Part Two", 2024)),
    ],
    "norm-credits": [
        ("fort-bragg", normalised, ("Hello, Ft. Bragg", "hello ft bragg")),
        ("fort-lauderdale", normalised, ("Spring Break in Ft. Lauderdale", "spring break in ft lauderdale")),
        # The repair changes the "levels 2 ft x" case in tests/text/test_normalize.py.
        ("credit-after-number", normalised, ("Levels 2 ft. X", "levels 2")),
        ("platform-tag", normalised, ("[PS2] 1917", "1917")),
    ],
}

ISSUE = {
    "merge-identity": "#39",
    "merge-loses": "#40",
    "hash-compare": "#41",
    "strict-models": "#42",
    "external-ids": "#43",
    "classify": "#44",
    "parse-numbers": "#45",
    "#33": "#33",
    "norm-credits": "#46",
}

CASES = [
    pytest.param(check, args, id=name, marks=pytest.mark.xfail(
        strict=True, reason=ISSUE[group], raises=error[0] if error else AssertionError))
    for group, rows in ROWS.items()
    for name, check, args, *error in rows
]


@pytest.mark.parametrize("check, args", CASES)
def test_known_defect(check, args):
    check(*args)
