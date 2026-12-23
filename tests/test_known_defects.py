"""Known defects, one row each. A row is strict: when its defect is repaired,
it turns red until the test moves to the file of the repaired code."""
import re
import subprocess
import sys
from pathlib import Path

import pytest
from pydantic import ValidationError

from mediavocab import (
    AccessibilityKind, Appearance, ContentForm, Credit, EntityKind, EntityRef,
    MediaType, PictureFormat, PlaybackType, ProgrammeFormat, Release,
    ReleaseStatus, Signals, StreamMode, Work, WorkRelation, WorkRelationKind,
)
from mediavocab.models.signals import compare_signals, merge_signals
from mediavocab.text import (
    classify_video, compare, merge, merge_releases, normalise_title,
    parse_title, score, work_hash,
)
from mediavocab.text.compare import IdentityConflict

ROOT = Path(__file__).resolve().parent.parent
DID_NOT_RAISE = pytest.fail.Exception


def movie(**kwargs):
    return Work(title="Dune", media_type=MediaType.MOVIE, **kwargs)


def release(**kwargs):
    return Release(work=kwargs.pop("work", movie()), **kwargs)


def song(artist):
    return Work(title="Intro", media_type=MediaType.MUSIC, credits=[
        Credit(entity=EntityRef(name=artist, kind=EntityKind.PERSON), role="Performer")])


def run_example(name):
    done = subprocess.run([sys.executable, str(ROOT / "examples" / name)],
                          capture_output=True, text=True, cwd=ROOT)
    assert done.returncode == 0, done.stderr


def python_floor():
    assert 'requires-python = ">=3.11"' in (ROOT / "pyproject.toml").read_text()


def pydantic_floor():
    # Below 2.9, Work has no JSON schema.
    minor = re.search(r'"pydantic>=2(?:\.(\d+))?', (ROOT / "pyproject.toml").read_text())[1]
    assert int(minor or 0) >= 9


def no_editor_folder():
    tracked = subprocess.run(["git", "ls-files", ".idea"], cwd=ROOT,
                             capture_output=True, text=True, check=True).stdout
    assert tracked == ""


def raises(error, call):
    with pytest.raises(error):
        call()


def equal(call, expected):
    assert call() == expected


def joined(field, first, second):
    merged = merge(movie(**{field: [first]}), movie(**{field: [second]}))
    assert len(getattr(merged, field)) == 2


def director(name):
    return Credit(entity=EntityRef(name=name, kind=EntityKind.PERSON), role="Director")


def track(title, position):
    return Appearance(work=Work(title=title, media_type=MediaType.MUSIC), position=position)


def adapted_from(title):
    return WorkRelation(kind=WorkRelationKind.ADAPTED_FROM, target=Work(title=title, media_type=MediaType.MOVIE))


def merged_signals(field, value):
    merged = merge_signals(Signals(title="Dune"), Signals(title="Dune", **{field: value}))
    assert getattr(merged, field) == value


def same_match_key():
    from mediavocab.text import match_key
    assert match_key(movie()) == match_key(movie(year=2021))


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


def parsed(raw, title):
    result = parse_title(raw)
    assert (result.title, result.episode) == (title, None)


def normalised(raw, expected):
    assert normalise_title(raw) == expected


ROWS = {
    # examples and repository
    "examples": [
        ("example-10", run_example, ("10_box_set_and_quality.py",)),
        ("example-11", run_example, ("11_license_and_rights.py",)),
        ("idea-folder", no_editor_folder, ()),
    ],
    "floors": [
        ("python-floor", python_floor, ()),
        ("pydantic-floor", pydantic_floor, ()),
    ],
    "merge-identity": [
        ("merge-two-years", raises,
         (IdentityConflict, lambda: merge(movie(year=1984), movie(year=2021))), DID_NOT_RAISE),
        ("merge-two-codecs", raises,
         (IdentityConflict, lambda: merge_releases(release(codec="h264"), release(codec="hevc"))), DID_NOT_RAISE),
        ("merge-releases-of-two-works", raises,
         (IdentityConflict, lambda: merge_releases(release(work=movie(year=1984)), release(work=movie(year=2021)))),
         DID_NOT_RAISE),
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
        ("runtime-within-tolerance", equal,
         (lambda: work_hash(movie(runtime=179)) == work_hash(movie(runtime=181)), True)),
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
        ("match-key", same_match_key, (), ImportError),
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
        ("edition-article", parsed, ("Blade Runner: The Director's Cut [1992] [Blu-ray]", "Blade Runner")),
        ("final-cut", parsed, ("Blade Runner - The Final Cut (1982)", "Blade Runner")),
        ("dotted-release-name", parsed, ("Dune.Part.Two.2024.1080p.BluRay.x264-GROUP", "Dune Part Two")),
    ],
    "norm-credits": [
        ("fort-bragg", normalised, ("Hello, Ft. Bragg", "hello ft bragg")),
        ("fort-lauderdale", normalised, ("Spring Break in Ft. Lauderdale", "spring break in ft lauderdale")),
        ("credit-after-number", normalised, ("Levels 2 ft. X", "levels 2")),
        ("platform-tag", normalised, ("[PS2] 1917", "1917")),
    ],
}

ISSUE = {
    "examples": "#38",
    "floors": "#48",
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
