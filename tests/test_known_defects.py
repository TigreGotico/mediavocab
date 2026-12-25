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


def two_series(ours, theirs):
    def pilot(show):
        return Work(title="Pilot", media_type=MediaType.EPISODIC_SERIES, season=1, episode=1, series_title=show)
    assert [c.field for c in compare(pilot(ours), pilot(theirs))] == ["series_title"]


def parsed(raw, title, year=None):
    result = parse_title(raw)
    assert (result.title, result.year, result.episode) == (title, year, None)


ROWS = {
    "classify": [
        ("trailer-park-boys-episode", classified,
         ("Trailer Park Boys episode 3", "media_type", MediaType.EPISODIC_SERIES)),
        ("one-piece-episode", classified,
         ("One Piece episode 5", "media_type", MediaType.EPISODIC_SERIES)),
    ],
    "#77": [
        ("horse-trailer-for-sale", classified,
         ("Horse trailer for sale", "content_form", ContentForm.PRIMARY)),
        ("reaction-time-test", classified,
         ("Reaction Time Test", "content_form", ContentForm.PRIMARY)),
        ("boat-trailer", classified,
         ("Boat Trailer Bearing Replacement", "content_form", ContentForm.PRIMARY)),
        ("utility-trailer", classified,
         ("Utility Trailer Build", "content_form", ContentForm.PRIMARY)),
    ],
    "#182": [
        ("series-countries-in-brackets", two_series, ("The Office (UK)", "The Office (US)")),
        ("series-years-in-brackets", two_series,
         ("Battlestar Galactica (1978)", "Battlestar Galactica (2004)")),
    ],
    "#33": [
        ("dotted-release-name", parsed, ("Dune.Part.Two.2024.1080p.BluRay.x264-GROUP", "Dune Part Two", 2024)),
    ],
}

ISSUE = {
    "classify": "#44",
    "#77": "#77",
    "#182": "#182",
    "#33": "#33",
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
