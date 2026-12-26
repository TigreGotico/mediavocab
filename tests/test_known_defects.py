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
    Signals, Work, WorkRelation, WorkRelationKind, classify_video,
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


def warns_on_merge(first, second):
    warned = []
    handler = logging.Handler(logging.WARNING)
    handler.emit = warned.append
    logging.getLogger("mediavocab").addHandler(handler)
    try:
        merge(first, second)
    finally:
        logging.getLogger("mediavocab").removeHandler(handler)
    return bool(warned)


def singer(name, role="Singer", note="", **ids):
    who = EntityRef(name=name, kind=EntityKind.PERSON, external_ids=ids)
    return movie(credits=[Credit(entity=who, role=role, relation_role=RelationRole.PERFORMER, note=note)])


def singers_kept(first, second):
    return len(merge(singer(first), singer(second)).credits)


def album(*slots):
    return Work(title="Album", media_type=MediaType.MUSIC, tracklist=[
        Appearance(work=Work(title=title, media_type=MediaType.MUSIC), disc=disc, position=position)
        for title, disc, position in slots])


def comparisons_grow_with_length():
    """True when a merge of 40 relations with "&" makes at most four comparisons for each."""
    calls = []
    real = compare_module._work_conflicts
    ours, theirs = (
        Work(title="Album", media_type=MediaType.MUSIC, relations=[
            WorkRelation(kind=WorkRelationKind.COVERS, target=Work(
                title=f"{name} & {chr(97 + i % 26) * (i // 26 + 3)}", media_type=MediaType.MUSIC))
            for i in range(40)])
        for name in ("North", "Quiet"))
    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(compare_module, "_work_conflicts", lambda *a: calls.append(1) or real(*a))
        merge(ours, theirs)
    return len(calls) <= 4 * 40


ROWS = {
    "#39": [
        # The other repair of #39, a merge that reads the field, needs a test of its own here.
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
        ("season-in-words-of-another-title", equal,
         (lambda: conflicts(MediaType.MUSIC, {"title": "Rocky Season 2"},
                            {"title": "Harbour", "aka": ["Rockey Season Two"]}), [])),
        ("compound-number-after-part", equal,
         (lambda: titles(MediaType.BOOK, "Harbour Lights Part Twenty One", "Harbour Lights Part Twenty Two"),
          ["title"])),
        ("compound-number-and-roman", equal,
         (lambda: titles(MediaType.BOOK, "Harbour Lights Twenty One", "Harbour Lights XXI"), [])),
        ("number-on-one-side-behind-a-guest-credit", equal,
         (lambda: conflicts(MediaType.MUSIC, {"title": "Song"}, {"title": "Song feat. X Part 2"}), ["title"])),
        ("parts-before-and-after-a-guest-credit", equal,
         (lambda: conflicts(MediaType.MUSIC, {"title": "Song Part 1 feat. X"}, {"title": "Song feat. X Part 2"}),
          ["title"])),
        ("part-behind-a-guest-credit-of-another-title", equal,
         (lambda: conflicts(MediaType.MUSIC, {"title": "Song feat. X Part 1"},
                            {"title": "Harbour", "aka": ["Song feat. X Part 2"]}), ["title"])),
    ],
    "#112": [
        ("second-main-title", equal,
         (lambda: merge_signals(Signals(title="Dune"), Signals(title="Der Wüstenplanet")).aka,
          ["Der Wüstenplanet"])),
    ],
    "#118": [
        ("comparisons-of-titles-with-an-ampersand", equal, (comparisons_grow_with_length, True)),
        ("another-role-text-without-a-warning", equal,
         (lambda: warns_on_merge(singer("Jonny Greenwood", "Guitar"), singer("Jonny Greenwood", "Keyboards")), True)),
        ("another-note-without-a-warning", equal,
         (lambda: warns_on_merge(singer("Jonny Greenwood", note="Homer"), singer("Jonny Greenwood", note="Bart")),
          True)),
        ("group-with-and-without-the", equal, (lambda: singers_kept("The Beatles", "Beatles"), 1)),
        ("lost-name-without-a-warning", equal,
         (lambda: warns_on_merge(singer("Prince", imdb="nm1"), singer("Cher", imdb="nm1")), True)),
        ("same-title-in-another-slot-without-a-warning", equal,
         (lambda: warns_on_merge(album(("Interlude", 1, 2)), album(("Interlude", 1, 4))), True)),
        ("demo-beside-the-track-without-a-warning", equal,
         (lambda: warns_on_merge(album(("Alpha", 1, 1)), album(("Alpha (Demo)", 1, 5))), True)),
    ],
    "#170": [
        ("two-parts-behind-a-guest-credit-one-hash", equal,
         (lambda: len({work_hash(Work(title=f"Song feat. X Part {n}", media_type=MediaType.MUSIC)) for n in (1, 2)}), 2)),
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
