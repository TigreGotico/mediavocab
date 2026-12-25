"""Known defects, one row each, under the issue that holds it. A row is strict:
when its defect is repaired, it turns red until the test moves to the file of the
repaired code."""
import time

import pytest
from pydantic import ValidationError

from mediavocab import (
    ContentForm, Credit, EntityKind, EntityRef,
    MediaType, Release,
    Signals, Work, classify_video,
)
from mediavocab.models.signals import compare_signals, merge_signals, signal_hash
from mediavocab.text import (
    compare, match_keys, merge, merge_releases,
    parse_title, work_hash,
)
from mediavocab.text.compare import IdentityConflict, MergeStrategy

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


def conflicts(medium, ours, theirs):
    return [c.signal for c in compare_signals(Signals(medium=medium, **ours), Signals(medium=medium, **theirs))]


def artists(ours, theirs):
    return conflicts(MediaType.MUSIC, {"title": "Morning Song", "artist": ours},
                     {"title": "Morning Song", "artist": theirs})


def titles(medium, ours, theirs):
    return conflicts(medium, {"title": ours}, {"title": theirs})


def share_a_key(ours, theirs):
    a, b = (Work(title=t, media_type=MediaType.MOVIE, year=1999) for t in (ours, theirs))
    return bool(match_keys(a) & match_keys(b))


def time_grows_with_length():
    """True when four times the version tails take less than eight times as long."""
    def seconds(count):
        title = "x" + " - live" * count + " (a)"
        runs = []
        for _ in range(2):
            start = time.perf_counter()
            titles(MediaType.MUSIC, title, title + "y")
            runs.append(time.perf_counter() - start)
        return min(runs)
    return seconds(2000) < 8 * seconds(500)


ROWS = {
    "#39": [
        ("unread-provider-priority", equal, (lambda: "provider_priority" in MergeStrategy.model_fields, False)),
    ],
    "#45": [
        ("year-that-ends-a-name", equal,
         (lambda: conflicts(MediaType.MUSIC, {"title": "Live at Leeds 1970"},
                            {"title": "Live at Leeds", "year": 1970}), [])),
    ],
    "#77": [
        ("trailer-park-boys-episode", classified,
         ("Trailer Park Boys episode 3", "media_type", MediaType.EPISODIC_SERIES)),
        ("one-piece-episode", classified,
         ("One Piece episode 5", "media_type", MediaType.EPISODIC_SERIES)),
        ("horse-trailer-for-sale", classified,
         ("Horse trailer for sale", "content_form", ContentForm.PRIMARY)),
        ("reaction-time-test", classified,
         ("Reaction Time Test", "content_form", ContentForm.PRIMARY)),
        ("boat-trailer", classified,
         ("Boat Trailer Bearing Replacement", "content_form", ContentForm.PRIMARY)),
        ("utility-trailer", classified,
         ("Utility Trailer Build", "content_form", ContentForm.PRIMARY)),
        ("songwriting-lyrics", equal,
         (lambda: classify_video("Songwriting Basics (Lyrics)").media_type == MediaType.MUSIC_VIDEO, False)),
        ("rap-lyrics", equal,
         (lambda: classify_video("How to Rap Fast (Lyrics)").media_type == MediaType.MUSIC_VIDEO, False)),
        ("minister-reaction", classified,
         ("Første reaktion fra ministeren", "content_form", ContentForm.PRIMARY)),
        ("live-channel-number", equal, (lambda: classify_video("My Channel 5", is_live=True).confidence, 0.7)),
        ("full-album", classified, ("Radiohead - Kid A (Full Album)", "media_type", MediaType.MUSIC)),
    ],
    "#86": [
        ("dj-prefix", equal, (lambda: artists("DJ Kestrel", "Kestrel"), [])),
        ("group-members-short-form", equal,
         (lambda: artists("Harbour Kings Anna & Boris", "HARBOUR KINGS-A&B"), [])),
    ],
    "#104": [
        ("compound-number-after-part", equal,
         (lambda: titles(MediaType.BOOK, "Harbour Lights Part Twenty One", "Harbour Lights Part Twenty Two"),
          ["title"])),
        ("compound-number-and-roman", equal,
         (lambda: titles(MediaType.BOOK, "Harbour Lights Twenty One", "Harbour Lights XXI"), [])),
        ("time-of-many-version-tails", equal, (time_grows_with_length, True)),
    ],
    "#112": [
        ("second-main-title", equal,
         (lambda: merge_signals(Signals(title="Dune"), Signals(title="Der Wüstenplanet")).aka,
          ["Der Wüstenplanet"])),
    ],
    "#156": [
        ("dotted-release-name", parsed, ("Dune.Part.Two.2024.1080p.BluRay.x264-GROUP", "Dune Part Two", 2024)),
    ],
    "#170": [
        ("article-after-a-comma", equal, (lambda: share_a_key("Matrix, The", "The Matrix"), True)),
    ],
}

CASES = [
    pytest.param(check, args, id=name, marks=pytest.mark.xfail(
        strict=True, reason=issue, raises=error[0] if error else AssertionError))
    for issue, rows in ROWS.items()
    for name, check, args, *error in rows
]


@pytest.mark.parametrize("check, args", CASES)
def test_known_defect(check, args):
    check(*args)
