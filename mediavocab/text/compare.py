"""Compare, score, hash and merge records.

The hashes and ``compare`` read the identity fields only. ``merge`` joins the
other fields. It raises when the identity disagrees, except with ``strict=False``.
"""
from __future__ import annotations

import hashlib
import logging
import re
import unicodedata
from bisect import bisect_right
from dataclasses import dataclass
from functools import cached_property, cmp_to_key, lru_cache
from typing import Any, Callable, Dict, List, Optional, Sequence, Set

from pydantic import BaseModel, ConfigDict, Field

from mediavocab.taxonomy import MediaType, PIPELINE_SENTINELS, ReleaseStatus
from mediavocab._iso_date import iso_compare
from mediavocab.models.entity import Credit, EntityRef
from mediavocab.models.work import Work, Release, _window_fault
from mediavocab.models.conflict import Conflict
from mediavocab.text.identity import (  # noqa: F401  (the constants are public here)
    ARTIST_MIN, FIELDS, QUANTUM_SKIP, RUNTIME_HASH_QUANTUM_S,
    TITLE_MIN, YEAR_WINDOW, any_title_agrees, best_ratio, both_numbered, compared_titles, disagree, may_be_one_work,
    other_version, outline, same_name_form, same_written_artist, says_a_title, shared_medium, two_numbers,
)
from mediavocab.text.normalize import (
    normalise_codec, normalise_container, normalise_format, normalize,
)

_LOG = logging.getLogger(__name__)


class IdentityConflict(ValueError):
    """Raised by a merge when two records disagree on an identity field."""

    def __init__(self, field: str, values: List[Any], fields: Optional[List[str]] = None):
        self.field = field
        self.values = values  # the two values of `field`
        self.fields = fields or [field]
        names = ", ".join(map(repr, self.fields))
        super().__init__(f"identity conflict on {names}: {values!r}")


class MergeStrategy(BaseModel):
    """How a merge chooses a value.

    A merge that gets ``providers`` takes the records of the names in
    ``provider_priority`` first, in that order, and then the other records.
    Names compare exactly: case and spaces count. ``title_strategy`` stays
    "longest", so in ``merge`` and ``merge_all`` the preferred title wins only
    with ``title_strategy="first"``. ``merge_releases`` takes the title of the
    preferred work.
    ``title_strategy`` and ``edition_strategy`` are "longest" (default for the
    title), "first" (default for the edition) or "newest", which acts as "first".
    """

    model_config = ConfigDict(extra="forbid")

    provider_priority: List[str] = Field(default_factory=list)
    title_strategy: str = "longest"
    edition_strategy: str = "first"


DEFAULT_STRATEGY = MergeStrategy()

# The list fields that a merge joins.
_WORK_LISTS = ("aka", "localized_titles", "content_genres", "credits", "tracklist", "relations",
               "original_languages")
_RELEASE_LISTS = ("subtitle_languages", "regions_available", "availability_windows", "chapters",
                  "accessibility", "contents", "relations")


_EPISODIC_MEDIA = frozenset({
    MediaType.EPISODIC_SERIES, MediaType.PODCAST, MediaType.RADIO,
    MediaType.AUDIO_DRAMA, MediaType.TV,
})

# (Work field, entry of identity.FIELDS), in the order of the reported conflicts.
_COMPARED = (
    ("title", "title"), ("year", "year"), ("media_type", "media_type"), ("runtime", "runtime"),
    ("country", "country"),
    ("language", "language"), ("season", "season"), ("episode", "episode"),
    ("series_title", "series_title"), ("variant_kind", "variant_kind"), ("edition", "edition"),
    ("source_format", "source_format"), ("content_form", "content_form"),
)

# The work_hash inputs (§6.3): disagreement means two different Works.
IDENTITY_FIELDS: frozenset = frozenset(field for field, _ in _COMPARED)


def country_slot(w: Work) -> str:
    """The country of ``w``, or ""."""
    return w.country


def compare(a: Work, b: Work) -> List[Conflict]:
    """The identity fields on which two works disagree: title, year, media_type,
    runtime, country, language, season, episode, series_title, variant_kind,
    edition, source_format and content_form.

    A value that only one work has is no conflict.
    """
    conflicts: List[Conflict] = []
    titles = compared_titles(a, b, shared_medium(a.media_type, b.media_type))
    for field, rule in _COMPARED:
        ours, theirs = getattr(a, field), getattr(b, field)
        # No rule reports two equal values.
        if ours is None or theirs is None or ours == theirs:
            continue
        medium = (shared_medium(a.media_type, b.media_type),) if rule in ("title", "year", "runtime") else ()
        if (disagree(rule, *(titles if field == "title" else (ours, theirs)), *medium)
                or field == "title" and other_version(a, b, a.media_type, b.media_type)):
            conflicts.append(Conflict(field=field, ours=ours, theirs=theirs))
    return conflicts


_LEADING_ARTICLE = re.compile(r"^(?:the|an?) (?=.)")


def match_keys(record: Any) -> Set[str]:
    """Candidate keys of a ``Work`` or ``Signals``: the medium and the normalised
    title without its leading article, one for each known title. Records of one
    work share a key when they share a title; ``compare_signals`` then decides.
    A missing shared key does not mean another work: fill ``aka`` first, and search
    by an outside id or by the catalogue's title search too."""
    if isinstance(record, Work):
        medium, titles = record.media_type, record._known_titles()
    else:
        medium, titles = record.medium, [record.title or "", *record.aka]
    prefix = medium.value if medium else ""
    return {f"{prefix}:{_LEADING_ARTICLE.sub('', text)}" for text in map(normalize, titles) if text}


def score(query: Work, candidate: Work) -> float:
    """The match quality of two works, from 0.0 to 1.0. A missing field costs nothing."""
    return _factors(query, candidate)[-1]


@dataclass
class ScoreBreakdown:
    """Per-field contributions to the `score()` result.

    Each axis is a multiplier applied to the running score; values < 1.0
    indicate a penalty. `bonus` is the cumulative additive bonus from
    matching optional fields (variant_kind, content_genres, programme_format).
    `total` equals `score(query, candidate)` for the same pair. `runtime` is
    information only: `score` does not use it, so `total` does not either.
    """
    title: float      # best title ratio; 0 for another sequel
    year: float       # 0.5 if mismatch beyond YEAR_WINDOW, else 1.0
    media_type: float # 0.5 if mismatch, else 1.0
    content_form: float
    runtime: float    # 0.5 if the runtimes disagree for the medium, else 1.0
    country: float    # 0.5 if mismatch, else 1.0
    language: float   # 0.5 if mismatch, else 1.0
    series: float     # combined season/episode/series_title penalties
    bonus: float      # additive bonus (capped at 1.0 total)
    total: float      # == score(query, candidate)


def _factor(rule: str, ours: Any, theirs: Any, *medium: MediaType) -> float:
    return 0.5 if disagree(rule, ours, theirs, *medium) else 1.0


def score_breakdown(query: Work, candidate: Work) -> ScoreBreakdown:
    """Decompose `score()` into per-field contributions for debugging."""
    title, year, media_type, content_form, country, language, series, bonus, total = (
        _factors(query, candidate))
    return ScoreBreakdown(
        title=title, year=year, media_type=media_type, content_form=content_form,
        runtime=_factor("runtime", query.runtime, candidate.runtime, shared_medium(query.media_type, candidate.media_type)),
        country=country, language=language, series=series, bonus=bonus, total=total,
    )


def _main_title_ratio(mine: str, main: str, ours: List[str], theirs: List[str]) -> float:
    """The best ratio of a main title and any title of the other side."""
    ratio = best_ratio([mine], [t for t in (main, *theirs) if t])
    return max(ratio, best_ratio([main], [t for t in (mine, *ours) if t])) if ours else ratio


def _factors(query: Work, candidate: Work) -> tuple:
    """(title, year, media_type, content_form, country, language, series, bonus,
    total): what `score` multiplies and adds."""
    mine, main = compared_titles(query, candidate, shared_medium(query.media_type, candidate.media_type))
    ours = list(filter(says_a_title, [*query.aka, *(lt.title for lt in query.localized_titles)]))
    theirs = list(filter(says_a_title, [*candidate.aka, *(lt.title for lt in candidate.localized_titles)]))
    if both_numbered(mine, main):
        ours = theirs = []  # no other title joins two numbers of one title: "Rocky 2" and "Rocky 3"
    title = _main_title_ratio(mine, main, ours, theirs)
    # An other title keeps the form of its source, so try the given main titles too.
    if ((ours or theirs) and title < 1.0 and (mine, main) != (query.title, candidate.title)
            and not two_numbers(mine, main)):
        title = max(title, _main_title_ratio(query.title, candidate.title, ours, theirs))
    if other_version(query, candidate, query.media_type, candidate.media_type):
        title = 0.0

    year = _factor("year", query.year, candidate.year, shared_medium(query.media_type, candidate.media_type))
    media_type = _factor("media_type", query.media_type, candidate.media_type)
    content_form = _factor("content_form", query.content_form, candidate.content_form)
    country = _factor("country", query.country, candidate.country) if query.country and candidate.country else 1.0
    language = _factor("language", query.language, candidate.language)
    series = 1.0
    if query.media_type in _EPISODIC_MEDIA or candidate.media_type in _EPISODIC_MEDIA:
        series *= _factor("series_title", query.series_title, candidate.series_title)
        series *= _factor("season", query.season, candidate.season)
        series *= _factor("episode", query.episode, candidate.episode)

    earned = (
        0.02 if query.variant_kind and query.variant_kind == candidate.variant_kind else 0.0,
        0.01 * len(set(query.content_genres) & set(candidate.content_genres)),
        0.02 if query.programme_format and query.programme_format == candidate.programme_format else 0.0,
    )
    total = title * year * media_type * content_form * country * language * series
    for amount in earned:
        total = min(1.0, total + amount)

    return title, year, media_type, content_form, country, language, series, sum(earned), total


# Release-status confidence ordering for merge() collapse (spec §6.6 rule 5).
_RELEASE_STATUS_RANK: Dict[ReleaseStatus, int] = {
    ReleaseStatus.RELEASED:      6,
    ReleaseStatus.WITHDRAWN:     5,
    ReleaseStatus.ANNOUNCED:     4,
    ReleaseStatus.IN_PRODUCTION: 3,
    ReleaseStatus.CANCELLED:     2,
    ReleaseStatus.UNKNOWN:       1,
}


def _pick_title(base: Optional[str], new: Optional[str], strategy: str) -> Optional[str]:
    """One of two titles or editions, without the spaces at its ends."""
    base, new = base and base.strip(), new and new.strip()
    if not new:
        return base
    if not base:
        return new
    if strategy == "longest":
        return new if len(new) > len(base) else base
    # "first" / "newest" / unknown — first non-empty wins (we already have it).
    return base


# A record that does not state one of these has no value for it, so the default
# does not win against a value that a source gives.
_DEFAULTED = frozenset({"release_status", "match_confidence", "stream_mode"})


@lru_cache(maxsize=1024)
def _log_conflict(titles: str, field: str, detail: str, kept: str = "the first") -> None:
    _LOG.warning("merge: %s: %s %s: kept %s", titles, field, detail, kept)


def _titles(a: Work, b: Work) -> str:
    return f"{a.title[:80]!r} and {b.title[:80]!r}"


def _report(conflicts: List[Conflict], strict: bool, a: Work, b: Work,
            strategy: Optional[MergeStrategy] = None) -> None:
    """Raise on a conflict, or with ``strict=False`` log each one. ``strategy`` is the one by which the merge
    picks a title and an edition of two works that differ; without it the first value stays."""
    if not conflicts:
        return
    if strict:
        first = conflicts[0]
        raise IdentityConflict(first.field, [first.ours, first.theirs],
                               [c.field for c in conflicts])
    orders = {"title": strategy.title_strategy, "edition": strategy.edition_strategy} if strategy else {}
    for c in conflicts:
        kept = "the first"
        if c.field in orders:
            picked = _pick_title(c.ours, c.theirs, orders[c.field])
            if picked != c.ours.strip():
                kept = f"{picked!r:.80}"
        _log_conflict(_titles(a, b), c.field, f"differs, {c.ours!r:.80} and {c.theirs!r:.80}", kept)


def _one_artist(a: Work, b: Work) -> bool:
    """True when a name of one side agrees with a name of the other. Where both
    sides have credits, an external ID decides over a form of a name."""
    ours, theirs = a._artist_names(), b._artist_names()
    people = [(x.entity, y.entity) for x in a._artist_credits() for y in b._artist_credits()]
    if not people:
        return not all(disagree("artist", x, y) for x in ours for y in theirs)
    return (any(same_written_artist(x, y) for x in ours for y in theirs)
            or any(_same_person(x, y) for x, y in people))


def _work_conflicts(a: Work, b: Work) -> List[Conflict]:
    """``compare()``, and two artists of a piece of music that share no name
    and no person."""
    conflicts = compare(a, b)
    if a.media_type is b.media_type is MediaType.MUSIC:
        ours, theirs = a._artist_names(), b._artist_names()
        if ours and theirs and not _one_artist(a, b):
            conflicts.append(Conflict(field="artist", ours=" & ".join(ours), theirs=" & ".join(theirs)))
    return conflicts


def _two_works(conflicts: List[Conflict], a: Work, b: Work) -> bool:
    """False when only the main titles differ and one is an other title of the other work."""
    medium = shared_medium(a.media_type, b.media_type)
    return bool(conflicts) and (
        any(c.field != "title" for c in conflicts) or other_version(a, b, a.media_type, b.media_type)
        or not any_title_agrees(a._known_titles(), b._known_titles(), medium, False))


def _release_conflicts(a: Release, b: Release) -> List[Conflict]:
    conflicts = _work_conflicts(a.work, b.work)
    for f in _RELEASE_HASH_FIELDS:
        ours, theirs = getattr(a, f), getattr(b, f)
        if ours and theirs and _release_key(f, ours) != _release_key(f, theirs):
            conflicts.append(Conflict(field=f, ours=ours, theirs=theirs))
    return conflicts


def _put(record: BaseModel, name: str, value) -> None:
    """Assign without ``validate_assignment``: each value comes from a validated
    record, and ``merge`` itself keeps the rules that span fields."""
    record.__dict__[name] = value
    record.model_fields_set.add(name)


def _join_windows(release: Release, windows: list) -> None:
    """Append each window that leaves the list valid."""
    old = release.availability_windows
    # The list is valid in real time or as written; each order stays sorted.
    orders = []
    for key in (cmp_to_key(iso_compare), str):
        def rank(w, key=key):
            return w.start is not None, key(w.start) if w.start else 0
        if not _window_fault(old, key):
            orders.append((key, rank, sorted(old, key=rank)))
    seen = {(w.start, w.end, w.note) for w in old}
    added = []
    for window in windows:
        if (window.start, window.end, window.note) in seen:
            continue
        fits = []
        for key, rank, ordered in orders:
            at = bisect_right(ordered, rank(window), key=rank)
            if not _window_fault([*ordered[max(at - 1, 0):at], window, *ordered[at:at + 1]], key):
                fits.append((key, rank, ordered, at))
        if not fits:
            _log_conflict(_titles(release.work, release.work), "availability_windows",
                          f"overlap at {window.start} to {window.end}")
            continue
        for *_, ordered, at in fits:
            ordered.insert(at, window)
        orders = [fit[:3] for fit in fits]
        added.append(window)
    if added:
        _put(release, "availability_windows", [*old, *added])


def _extend(record: BaseModel, field: str, added: list, order=None) -> None:
    """Append ``added``; a list that two records fill is sorted by ``order``."""
    if not added:
        return
    old = getattr(record, field)
    joined = [*old, *added]
    if order and old:
        joined.sort(key=order)
    _put(record, field, joined)


def _join(record: BaseModel, field: str, items: list, key=lambda item: item, order=None) -> None:
    """Append each of ``items`` whose key the old list lacks."""
    seen = {key(item) for item in getattr(record, field)}
    _extend(record, field, [item for item in items if key(item) not in seen], order)


def _words_of(text: str) -> str:
    return " ".join(text.split()).casefold()


def _same_person(a: EntityRef, b: EntityRef) -> bool:
    """External IDs of one kind decide; without them, the name or a usual form of it."""
    theirs = b.external_ids
    shared = [k for k, v in a.external_ids.items() if v.strip() and theirs.get(k, "").strip()]
    if shared:
        return all(a.external_ids[k] == b.external_ids[k] for k in shared)
    return _words_of(a.name) == _words_of(b.name) or same_name_form(a.name, b.name)


def _join_ids(ours: Dict[str, str], theirs: Dict[str, str]) -> Dict[str, str]:
    """``ours`` wins, but an empty ID never wins over a filled one."""
    return {**theirs, **ours, **{k: v for k, v in theirs.items() if not ours.get(k, "").strip()}}


def _join_record_ids(record: BaseModel, theirs: Dict[str, str], titles: Optional[str]) -> None:
    """``_join_ids`` for a Work or a Release, which holds one ID of each kind. Without ``titles`` no warning."""
    ours = record.external_ids
    for kind, value in theirs.items():
        if titles and value.strip() and ours.get(kind, "").strip() and ours[kind] != value:
            _log_conflict(titles, f"external_ids[{kind}]", f"differs, {ours[kind]!r:.80} and {value!r:.80}")
    _put(record, "external_ids", _join_ids(ours, theirs))


def _one_credit(a: EntityRef, b: EntityRef) -> bool:
    """True when a merge holds one credit for two persons. Two names that only
    ``same_name_form`` joins stay apart when one has an external ID, so that the
    order of the records cannot move an ID."""
    ids_a, ids_b = a.external_ids, b.external_ids
    if not _same_person(a, b):
        return False
    return (_words_of(a.name) == _words_of(b.name)
            or any(v.strip() and ids_b.get(k, "").strip() for k, v in ids_a.items())
            or not any(v.strip() for v in (*ids_a.values(), *ids_b.values())))


def _same_role(a: Credit, b: Credit) -> bool:
    if a.relation_role and b.relation_role:
        return a.relation_role == b.relation_role
    return _words_of(a.role) == _words_of(b.role)


def _exact_name(a: Credit, b: Credit) -> bool:
    return _same_role(a, b) and _words_of(a.entity.name) == _words_of(b.entity.name)


def _credit_of(old: List[Credit], credit: Credit, credits: List[Credit]) -> Optional[int]:
    """The place in ``old`` of the credit that holds ``credit``. The exact name
    comes first, and a credit is passed over when ``credits`` holds it by its exact
    name."""
    forms = []
    for i, c in enumerate(old):
        if _same_role(c, credit) and _one_credit(c.entity, credit.entity):
            if _exact_name(c, credit):
                return i
            forms.append(i)
    return next((i for i in forms
                 if not any(_exact_name(old[i], c) and _one_credit(old[i].entity, c.entity) for c in credits)), None)


def _said_as(text: str) -> str:
    """The form in which two texts of a join are the same text."""
    return _words_of(unicodedata.normalize("NFC", text))


def _composed(entity: EntityRef) -> EntityRef:
    """``entity`` with its name in NFC, so that two encodings of a name are one person."""
    if unicodedata.is_normalized("NFC", entity.name):
        return entity
    return entity.model_copy(update={"name": unicodedata.normalize("NFC", entity.name)})


def _log_losses(titles: str, field: str, losses: Dict[str, dict]) -> None:
    """One warning for each kind of loss: a single one by name, else the count and the first three."""
    for kind, named in losses.items():
        said = [*named.values()][:3]
        count = f"{len(named)} {kind}: " if len(named) > 1 else ""
        _log_conflict(titles, field, f"drops {count}{'; '.join(said)}")


def _lost_of_credit(held: List[Credit], kept: Credit, credit: Credit) -> List[tuple]:
    """(kind, text, name) of what ``credit`` says and the joined record, which holds ``held``, does not say of
    that person. ``kept`` is the credit that stands for ``credit``."""
    name = credit.entity.name

    def says(holders: List[Credit]) -> List[tuple]:
        alike = [c for c in holders if _same_role(c, credit)
                 or not (c.relation_role and credit.relation_role) and _said_as(c.role) == _said_as(credit.role)]
        lost = [(kind, text, f"{label} {text!r:.80}") for kind, label, text, said in (
                    ("role texts", "role", credit.role, [c.role for c in alike]),
                    ("notes", "note", credit.note, [c.note or "" for c in alike]))
                if text and text.strip() and _said_as(text) not in map(_said_as, said)]
        names = [n for c in holders for n in (c.entity.name, *(n for n, _ in c.entity.localized_names))]
        lost += [("names", n, f"name {n!r:.80}") for n in (name, *(n for n, _ in credit.entity.localized_names))
                 if not any(_said_as(n) == _said_as(other) or same_name_form(n, other) for other in names)]
        return [(kind, text, f"{said} of {kept.entity.name!r:.80}") for kind, text, said in lost]

    # The credit that holds it most often says it all, so the others are read only when it does not.
    if not says([kept]):
        return []
    persons = [_composed(credit.entity)]
    if kept.entity != credit.entity:
        persons.append(_composed(kept.entity))
    return says([c for c in held if any(_one_credit(_composed(c.entity), p) for p in persons)])


def _join_credits(work: Work, credits: List[Credit], titles: str) -> None:
    old = list(work.credits)
    added, matched, learned = [], [], False
    for credit in credits:
        at = _credit_of(old, credit, credits)
        if at is None:
            added.append(credit)
            continue
        matched.append((at, credit))
        entity = old[at].entity
        ids = _join_ids(entity.external_ids, credit.entity.external_ids)
        if ids != entity.external_ids:
            old[at] = old[at].model_copy(update={"entity": entity.model_copy(update={"external_ids": ids})})
            learned = True
    losses: Dict[str, dict] = {}
    for at, credit in matched:
        for kind, text, said in _lost_of_credit(old + added, old[at], credit):
            losses.setdefault(kind, {}).setdefault((at, _said_as(text)), said)
    _log_losses(titles, "credits", losses)
    if added or learned:
        _put(work, "credits", old + added)


def _slot_key(appearance) -> tuple:
    return appearance.disc, appearance.position


# A search with fewer works than this on one of its sides costs less than the outlines that would shorten it.
_OUTLINED_FROM = 2


class _Titled:
    """(item, its work) pairs to search, under the title of each work and outlined on first need."""

    def __init__(self, pairs, places: dict):
        self.pairs = list(pairs)
        self.places = places
        self.same: Dict[str, list] = {}
        for item, work in self.pairs:
            self.same.setdefault(work.title, []).append(item)

    @cached_property
    def outlines(self) -> list:
        return [(work.title, item, outline(work, self.places)) for item, work in self.pairs]

    def has_one(self, work: Work, matches: Callable, queries: int) -> bool:
        """True when ``matches``, the full comparison with ``work``, accepts an item. ``queries`` counts the
        works that search these pairs."""
        # A work of the same title most often ends the search, so it is tried first and needs no outline.
        if any(matches(item) for item in self.same.get(work.title, ())):
            return True
        if min(queries, len(self.pairs)) < _OUTLINED_FROM:
            return any(matches(item) for item, other in self.pairs if other.title != work.title)
        ours = outline(work, self.places)
        return any(title != work.title and may_be_one_work(ours, theirs) and matches(item)
                   for title, item, theirs in self.outlines)


def _join_tracks(record: BaseModel, field: str, tracks: list, titles: str) -> None:
    """Join two track lists that hold the same works in each slot that both fill."""
    old = getattr(record, field)
    if not tracks:
        return
    slots: Dict[tuple, list] = {}
    for a in old:
        slots.setdefault(_slot_key(a), []).append(a.work)
    theirs: Dict[tuple, list] = {}
    for a in tracks:
        theirs.setdefault(_slot_key(a), []).append(a.work)
    places: dict = {}
    for slot in slots.keys() & theirs.keys():
        for ours, others in ((slots[slot], theirs[slot]), (theirs[slot], slots[slot])):
            found = _Titled(((o, o) for o in others), places)
            if not all(found.has_one(w, lambda o: not _work_conflicts(w, o), len(ours)) for w in ours):
                _log_conflict(titles, field, f"differs at disc {slot[0]}, position {slot[1]}")
                return
    shown: Dict[tuple, set] = {}
    for a in old:
        held = (a.title_override or a.work.title, *a.work._known_titles())
        shown.setdefault(_slot_key(a), set()).update(map(_said_as, held))
    seen = _Titled(((b.work, b.work) for b in old), places)
    fresh = sum(_slot_key(a) not in slots for a in tracks)
    added = []
    losses: Dict[str, dict] = {}
    for a in tracks:
        slot, title = _slot_key(a), a.title_override or a.work.title
        if slot not in slots and not seen.has_one(a.work, lambda other: not _work_conflicts(a.work, other), fresh):
            added.append(a)
        # One work is one track, so the other title or the second slot of it goes.
        elif _said_as(title) not in shown.get(slot, ()):
            kind = "titles" if slot in slots else "slots"
            losses.setdefault(kind, {}).setdefault((slot, _said_as(title)),
                                                   f"{title!r:.80} at disc {slot[0]}, position {slot[1]}")
    _log_losses(titles, field, losses)
    _extend(record, field, added, _slot_key)


def _join_relations(record: BaseModel, relations: list, conflicts) -> None:
    if not relations:
        return
    places: dict = {}
    kinds: Dict[Any, list] = {}
    for o in record.relations:
        work = o.target if isinstance(o.target, Work) else o.target.work
        kinds.setdefault(o.kind, []).append((o.target, work))
    seen = {kind: _Titled(pairs, places) for kind, pairs in kinds.items()}
    none = _Titled((), places)
    added = [r for r in relations
             if not seen.get(r.kind, none).has_one(r.target if isinstance(r.target, Work) else r.target.work,
                                                   lambda target: not conflicts(target, r.target), len(relations))]
    _extend(record, "relations", added)


@lru_cache(maxsize=1)
def _warn_unread_priority() -> None:
    _LOG.warning("merge: provider_priority has no effect without providers")


def _overlay(joined: BaseModel, values: BaseModel, keep: tuple) -> None:
    """Put each single value of ``values`` on ``joined``. The fields in ``keep`` stay."""
    for name in type(values).model_fields:
        new, cur = getattr(values, name), getattr(joined, name)
        if name in keep or new in (None, "") or name in _DEFAULTED and name not in values.model_fields_set:
            continue
        if name == "external_ids":
            new = _join_ids(new, cur)  # a blank ID does not replace a filled one
        elif isinstance(new, dict):
            new = {**cur, **new}
        if new != cur:
            _put(joined, name, new)


def _overlay_work(joined: Work, values: Work) -> None:
    title = joined.title
    _overlay(joined, values, _WORK_LISTS)
    if joined.title != title:
        replaced = (title,) if disagree("title", title, joined.title) else ()  # not another writing of it
        _put(joined, "aka", [t for t in dict.fromkeys((*replaced, *joined.aka)) if t != joined.title])


def _by_priority(join: Callable, records: tuple, providers: Optional[Sequence[str]],
                 strategy: Optional[MergeStrategy], strict: bool):
    """``join`` the records in the order of ``strategy.provider_priority``."""
    if providers is not None and len(providers) != len(records):
        raise ValueError(f"providers holds {len(providers)} names for {len(records)} records")
    priority = strategy.provider_priority if strategy else []
    if not priority:
        return join(records, strategy, strict)
    if providers is None:
        _warn_unread_priority()
        return join(records, strategy, strict)
    place = {name: i for i, name in reversed(list(enumerate(priority)))}
    order = sorted(range(len(records)), key=lambda i: place.get(providers[i], len(priority)))
    if order == list(range(len(records))):
        return join(records, strategy, strict)
    ordered = [records[i] for i in order]
    if not strict:
        return join(ordered, strategy, False)
    # In the order of the caller: it raises as without a priority, and its lists are the result.
    joined = join(records, strategy, True, warn_ids=False)
    values = join(ordered, strategy, False, lists=False)
    if isinstance(joined, Work):
        _overlay_work(joined, values)
    else:
        _overlay_work(joined.work, values.work)
        _overlay(joined, values, (*_RELEASE_LISTS, "work", "region_locked"))
        # The lock and its regions are one value, so both come from the priority order.
        for name in ("region_locked", "regions_available"):
            if getattr(joined, name) != getattr(values, name):
                _put(joined, name, getattr(values, name))
    return joined


def merge(*works: Work, strategy: Optional[MergeStrategy] = None,
          strict: bool = True, providers: Optional[Sequence[str]] = None) -> Work:
    """Join partial records of one work.

    Each record is compared with the result so far, by ``compare``. Two artists of
    a piece of music that share no name and no person conflict too. A conflict
    raises ``IdentityConflict``; ``strict=False`` keeps the first value and logs a
    warning. Else the first value that is not ``None`` or "" wins, and 0 and False
    are values. Of two stated ``release_status`` values the higher wins: released,
    withdrawn, announced, in production, cancelled, unknown. Lists are joined only
    when the two records have no conflict.

    ``title`` and ``edition`` follow ``strategy``, and lose the spaces at their
    ends. Without one, the first value stays on a conflict. A ``strategy`` that
    the caller gives applies on a conflict too, so a second merge of the same
    record can then change the result.

    ``providers`` names the source of each record, in the same order. The first
    value in the order of ``strategy.provider_priority`` stays. A strict merge
    raises as without a priority and holds the same lists.

    Main titles that differ are no conflict when nothing else differs, they carry
    no other live or remix mark, and one is a known title of the other record. The
    title that loses goes into ``aka``.

    The result shares nested values, such as the IDs of a credit, with the other
    records: copy it before you change one in place.
    """
    if not works:
        raise ValueError("merge() requires at least one Work")
    return _by_priority(_merge_works, works, providers, strategy, strict)


def _merge_works(works: Sequence[Work], strategy: Optional[MergeStrategy], strict: bool,
                 lists: bool = True, warn_ids: bool = True) -> Work:
    """``merge`` in the order of ``works``. Without ``lists`` it joins the single values only and looks for
    no conflict."""
    named = strategy is not None
    strategy = strategy or DEFAULT_STRATEGY
    base = works[0].model_copy(deep=True)
    for w in works[1:]:
        conflicts = _work_conflicts(base, w) if lists else []
        other_title = bool(conflicts) and not _two_works(conflicts, base, w)
        if other_title:
            conflicts = []  # one work under two main titles
        _report(conflicts, strict, base, w, strategy if named else None)
        ours = base.title.strip()
        for name in type(w).model_fields:
            if name in _WORK_LISTS:
                continue
            cur = getattr(base, name)
            new = getattr(w, name)
            # Strategy-driven tie-breaker for two specific free-text fields.
            if name == "title":
                order = "first" if conflicts and not named else strategy.title_strategy
                _put(base, name, _pick_title(cur, new, order))
                continue
            if name == "edition":
                order = "first" if conflicts and not named else strategy.edition_strategy
                _put(base, name, _pick_title(cur, new, order))
                continue
            if name in _DEFAULTED:
                if name not in w.model_fields_set:
                    continue
                if name not in base.model_fields_set:
                    _put(base, name, new)
                    continue
            # release_status collapse — highest-confidence rank wins (§6.6 rule 5).
            if name == "release_status":
                if _RELEASE_STATUS_RANK.get(new, 0) > _RELEASE_STATUS_RANK.get(cur, 0):
                    _put(base, name, new)
                continue
            # Only None and "" count as "no opinion". 0 / 0.0 / False are real
            # values (e.g. season=0 for specials, episode=0 for pilots,
            # color=False on monochrome film).
            if cur in (None, "") and new not in (None, ""):
                _put(base, name, new)
            elif name == "external_ids":
                _join_record_ids(base, new, _titles(base, w) if warn_ids else None)
            elif isinstance(cur, dict) and isinstance(new, dict):
                merged = dict(new)
                merged.update(cur)  # current wins on key conflict
                _put(base, name, merged)

        if conflicts or not lists:
            continue  # two works: the lists of the second are not of the first
        aka = w.aka
        if other_title:
            aka = [t for t in dict.fromkeys((ours, w.title.strip(), *aka)) if t != base.title]
        _join(base, "aka", aka)
        for list_field in ("content_genres", "original_languages"):
            _join(base, list_field, getattr(w, list_field))
        _join(base, "localized_titles", w.localized_titles,
              lambda lt: (lt.language, normalize(lt.title)))
        _join_credits(base, w.credits, _titles(base, w))
        _join_tracks(base, "tracklist", w.tracklist, _titles(base, w))
        _join_relations(base, w.relations, _work_conflicts)

    return base


def merge_all(works: List[Work], strategy: Optional[MergeStrategy] = None,
              strict: bool = True, providers: Optional[Sequence[str]] = None) -> Work:
    """``merge`` of the Works of an iterable, with the same `strategy`, `strict` and `providers`."""
    works = list(works)
    if not works:
        raise ValueError("merge_all() requires at least one Work")
    return merge(*works, strategy=strategy, strict=strict, providers=providers)


def merge_releases(*releases: Release,
                   strategy: MergeStrategy = DEFAULT_STRATEGY,
                   strict: bool = True, providers: Optional[Sequence[str]] = None) -> Release:
    """Join partial records of one release, by the contract of ``merge``.

    Identity is the work, and region, container, codec, bitrate, platform,
    resolution and audio language. The work of the first record stays. The other
    fields are filled and joined as ``merge`` does it.

    With a priority, the work holds the single values of the preferred work and
    the lists of the first. ``region_locked`` and ``regions_available`` are one
    value, taken in the priority order: the one list that a priority changes.
    """
    if not releases:
        raise ValueError("merge_releases() requires at least one Release")
    return _by_priority(_merge_release_records, releases, providers, strategy, strict)


def _merge_release_records(releases: Sequence[Release], strategy: MergeStrategy, strict: bool,
                           lists: bool = True, warn_ids: bool = True) -> Release:
    base = releases[0].model_copy(deep=True)
    for r in releases[1:]:
        conflicts = _release_conflicts(base, r) if lists else []
        if not _two_works(conflicts, base.work, r.work):
            conflicts = []
        _report(conflicts, strict, base.work, r.work)
        for name in type(r).model_fields:
            if name in _RELEASE_LISTS or name == "work":
                continue
            cur = getattr(base, name)
            new = getattr(r, name)
            if name in _DEFAULTED:
                if name not in r.model_fields_set:
                    continue
                if name not in base.model_fields_set:
                    _put(base, name, new)
                    continue
            if name == "release_status":
                if _RELEASE_STATUS_RANK[new] > _RELEASE_STATUS_RANK[cur]:
                    _put(base, name, new)
                continue
            if name == "region_locked" and new is False and base.regions_available:
                continue  # §5.4: an unlocked release lists no regions
            if cur in (None, "") and new not in (None, ""):
                _put(base, name, new)
            elif name == "external_ids":
                _join_record_ids(base, new, _titles(base.work, r.work) if warn_ids else None)
            elif isinstance(cur, dict) and isinstance(new, dict):
                merged = dict(new)
                merged.update(cur)
                _put(base, name, merged)

        if conflicts:
            continue
        if base.region_locked is not False:
            _join(base, "regions_available", r.regions_available)
        if not lists:
            continue
        _join(base, "subtitle_languages", r.subtitle_languages)
        _join_windows(base, r.availability_windows)
        _join(base, "chapters", r.chapters, lambda c: c.offset, lambda c: c.offset)
        _join(base, "accessibility", r.accessibility,
              lambda a: (a.kind, a.language, a.sdh, a.forced))
        _join_tracks(base, "contents", r.contents, _titles(base.work, r.work))
        _join_relations(base, r.relations, _release_conflicts)

    return base


# The work_hash inputs. The order is part of the stable hash contract.
_HASHED = (
    "title", "media_type", "content_form", "year", "country", "language", "runtime",
    "season", "episode", "series_title", "variant_kind", "edition", "source_format",
)


def _hash_keys(w: Work) -> List[str]:
    keys = [
        FIELDS["title"].key(w.title),
        FIELDS["media_type"].key(w.media_type),
        FIELDS["content_form"].key(w.content_form),
        FIELDS["year"].key(w.year),
        FIELDS["country"].key(w.country),
        FIELDS["language"].key(w.language),
        FIELDS["runtime"].key(w.runtime, w.media_type),
        FIELDS["season"].key(w.season),
        FIELDS["episode"].key(w.episode),
        FIELDS["series_title"].key(w.series_title),
        FIELDS["variant_kind"].key(w.variant_kind),
        FIELDS["edition"].key(w.edition),
        FIELDS["source_format"].key(w.source_format),
    ]
    if w.media_type is MediaType.MUSIC:
        names, key = w._artist_names(), FIELDS["artist"].key
        # Sorted, so that the order of the credits has no effect.
        artists = (key(names[0]) if len(names) == 1
                   else " & ".join(sorted({key(name) for name in names} - {""})))
        if artists:
            keys.append(artists)
    return keys


def work_hash(w: Work) -> str:
    """A SHA-256 of the identity fields of a work, as 64 hex characters.

    It is a fingerprint of what the record says, not an ID: it changes with the
    record. ``GENERIC``, ``NOT_MEDIA`` and ``CONTROL`` raise.
    """
    if w.media_type in PIPELINE_SENTINELS:
        raise ValueError(
            f"work_hash: cannot hash pipeline-sentinel MediaType {w.media_type.value!r}"
        )
    blob = "\x1f".join(_hash_keys(w)).encode("utf-8")
    return hashlib.sha256(blob).hexdigest()


# Release identity fields (§6.4). Packaging is description-family — excluded.
_RELEASE_HASH_FIELDS = (
    "region",          # normalise_country
    "container",       # normalise_container (alias-canonicalised)
    "codec",           # normalise_codec (alias-canonicalised)
    "bitrate",         # normalise_format
    "platform",        # normalise_format
    "resolution",      # normalise_format
    "audio_language",  # normalise_language
)


def _release_key(field: str, value: str) -> str:
    """The form of one release field in ``release_hash``."""
    if field == "region":
        return FIELDS["country"].key(value)
    if field == "audio_language":
        return FIELDS["language"].key(value)
    if field == "codec":
        return str(normalise_codec(value))
    if field == "container":
        return str(normalise_container(value))
    return str(normalise_format(value))


def release_hash(r: Release) -> str:
    """A SHA-256 of the identity of a release, as 64 hex characters: its work hash,
    region, container, codec, bitrate, platform, resolution and audio language.
    """
    parts = [work_hash(r.work)]
    parts += [_release_key(f, getattr(r, f)) for f in _RELEASE_HASH_FIELDS]
    blob = "\x1f".join(parts).encode("utf-8")
    return hashlib.sha256(blob).hexdigest()
