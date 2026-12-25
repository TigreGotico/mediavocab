"""Known defects, one row each. A row is strict: when its defect is repaired,
it turns red until the test moves to the file of the repaired code."""
import pytest
from pydantic import ValidationError

from mediavocab import (
    ContentForm, Credit, EntityKind, EntityRef,
    MediaType, Release,
    Signals, Work,
)
from mediavocab.models.signals import compare_signals, signal_hash
from mediavocab.text import (
    classify_video, compare, merge, merge_releases,
    parse_title, work_hash,
)
from mediavocab.text.compare import IdentityConflict

DID_NOT_RAISE = pytest.fail.Exception


def movie(**kwargs):
    return Work(title="Dune", media_type=MediaType.MOVIE, **kwargs)


def release(**kwargs):
    return Release(work=kwargs.pop("work", movie()), **kwargs)


def raises(error, call):
    with pytest.raises(error):
        call()


def equal(call, expected):
    assert call() == expected


def one_hash(digest, record, field, first, second):
    assert digest(record(**{field: first})) == digest(record(**{field: second}))


def classified(title, field, expected, **kwargs):
    assert getattr(classify_video(title, **kwargs), field) == expected


def parsed(raw, title, year=None):
    result = parse_title(raw)
    assert (result.title, result.year, result.episode) == (title, year, None)


def no_other_title(raw):
    assert parse_title(raw).aka == []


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
    ],
    "classify": [
        ("trailer-park-boys-episode", classified,
         ("Trailer Park Boys episode 3", "media_type", MediaType.EPISODIC_SERIES)),
        ("one-piece-episode", classified,
         ("One Piece episode 5", "media_type", MediaType.EPISODIC_SERIES)),
    ],
    "#33": [
        ("dotted-release-name", parsed, ("Dune.Part.Two.2024.1080p.BluRay.x264-GROUP", "Dune Part Two", 2024)),
    ],
    "version-marks": [
        ("remix-as-aka", no_other_title, ("Some Name (Foo Remix)",)),
        ("live-as-aka", no_other_title, ("Some Name (Live)",)),
        ("live-from-as-aka", no_other_title, ("Some Name (Live from Paris)",)),
    ],
}

ISSUE = {
    "merge-identity": "#39",
    "classify": "#44",
    "#33": "#33",
    "version-marks": "#72",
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
