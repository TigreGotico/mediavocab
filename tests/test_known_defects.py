"""Known defects, one row each, under the issue that holds it. A row is strict:
when its defect is repaired, it turns red until the test moves to the file of the
repaired code."""
import logging
import sys

import pytest
from pydantic import ValidationError

from mediavocab import (
    Appearance, ContentForm, Credit, EntityKind, EntityRef,
    MediaType, RelationRole, Release,
    Signals, Work, classify_video,
)
from mediavocab.models.signals import compare_signals, merge_signals, signal_hash
from mediavocab.text import (
    compare, match_keys, merge, merge_releases,
    parse_title, work_hash,
)
from mediavocab.text.compare import IdentityConflict, MergeStrategy

compare_module = sys.modules["mediavocab.text.compare"]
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


def performer(role, note=""):
    return Credit(entity=EntityRef(name="Jonny Greenwood", kind=EntityKind.PERSON), role=role,
                  relation_role=RelationRole.PERFORMER, note=note)


def credits_kept(first, second):
    return len(merge(movie(credits=[first]), movie(credits=[second])).credits)


def singers_kept(first, second):
    credits = [Credit(entity=EntityRef(name=n, kind=EntityKind.GROUP), role="Singer") for n in (first, second)]
    return credits_kept(*credits)


def warns_of_a_lost_name():
    records = [movie(credits=[Credit(entity=EntityRef(name=name, kind=EntityKind.PERSON, external_ids={"imdb": "nm1"}),
                                     role="Singer")]) for name in ("Prince", "Cher")]
    warned = []
    handler = logging.Handler(logging.WARNING)
    handler.emit = warned.append
    logging.getLogger("mediavocab").addHandler(handler)
    try:
        merge(*records)
    finally:
        logging.getLogger("mediavocab").removeHandler(handler)
    return bool(warned)


def album(*slots):
    return Work(title="Album", media_type=MediaType.MUSIC, tracklist=[
        Appearance(work=Work(title=title, media_type=MediaType.MUSIC), disc=disc, position=position)
        for title, disc, position in slots])


def tracks_kept(first, second):
    return len(merge(album(first), album(second)).tracklist)


def comparisons_grow_with_length():
    """True when a merge of two lists of 40 other tracks makes at most four comparisons for each track."""
    calls = []
    real = compare_module._work_conflicts
    ours, theirs = (album(*((f"{name} {chr(97 + i % 26) * (i // 26 + 3)}", disc, i + 1) for i in range(40)))
                    for disc, name in ((1, "North"), (2, "Quiet")))
    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(compare_module, "_work_conflicts", lambda *a: calls.append(1) or real(*a))
        merge(ours, theirs)
    return len(calls) <= 4 * 40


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
    "#95": [
        ("season-before-a-trailer-mark", equal,
         (lambda: (parse_title("Severance Season 2 | Official Trailer #1").title,
                   parse_title("Severance Season 2 | Official Trailer #1").season), ("Severance", 2))),
    ],
    "#104": [
        ("compound-number-after-part", equal,
         (lambda: titles(MediaType.BOOK, "Harbour Lights Part Twenty One", "Harbour Lights Part Twenty Two"),
          ["title"])),
        ("compound-number-and-roman", equal,
         (lambda: titles(MediaType.BOOK, "Harbour Lights Twenty One", "Harbour Lights XXI"), [])),
    ],
    "#112": [
        ("second-main-title", equal,
         (lambda: merge_signals(Signals(title="Dune"), Signals(title="Der Wüstenplanet")).aka,
          ["Der Wüstenplanet"])),
    ],
    "#118": [
        ("credit-of-another-role", equal, (lambda: credits_kept(performer("Guitar"), performer("Keyboards")), 2)),
        ("credit-of-another-note", equal,
         (lambda: credits_kept(performer("Voice", "Homer"), performer("Voice", "Bart")), 2)),
        ("group-with-and-without-the", equal, (lambda: singers_kept("The Beatles", "Beatles"), 1)),
        ("lost-name-without-a-warning", equal, (warns_of_a_lost_name, True)),
        ("same-title-in-another-slot", equal, (lambda: tracks_kept(("Interlude", 1, 2), ("Interlude", 1, 4)), 2)),
        ("demo-beside-the-track", equal, (lambda: tracks_kept(("Alpha", 1, 1), ("Alpha (Demo)", 1, 5)), 2)),
        ("comparisons-of-long-track-lists", equal, (comparisons_grow_with_length, True)),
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
