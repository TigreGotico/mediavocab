"""Signals — the resolver query / observation / consensus model.

``Signals`` exists *only* in the resolver pipeline. The taxonomy and
``Work`` / ``Release`` / ``Entity`` models do not use it; persisted
records are ``Work``s. See spec §1.7 (non-goals) and the
provider-protocol pattern doc for the full scope rules.

The same shape carries three roles, distinguished by *direction of flow*:

1. **Query** (caller → resolver). Filled with what the caller knows;
   passed to ``MetadataProvider.matches(signals)`` to gate dispatch
   and ``MetadataProvider.lookup(signals)`` to fetch.
2. **Observation** (provider → consolidator). The provider re-emits a
   ``Signals`` on its ``ProviderMatch.signals`` describing what *it*
   believes the work is. The consolidator compares observations
   across providers via :func:`compare_signals` and discards
   conflicts.
3. **Result** (consolidator → caller). The merged consensus on
   ``ResolveResult.signals`` produced by :func:`merge_signals` — the
   closest the resolver pipeline gets to a ``Work``, but not a
   ``Work``: no canonical hash, no credits, no tracklist, no
   accessibility profile. A consumer that needs a ``Work`` calls a
   separate constructor (e.g.
   ``metadatarr.canonicalize.work_from_resolve_result``).

Why the field overlap with ``Work`` is intentional: cross-provider
comparison needs identical comparable structure. The duplication is
the reason the comparator can be written once. The orthogonality
axiom (A6) keeps ``Signals``-only fields off ``Work``:
``include_variants``, ``fanedit_subtype``, ``playback_type``,
``content_form``, ``picture_format``, ``programme_format`` and
``accessibility`` are all routing hints, not identity claims.

Comparison rules (encoded in :func:`compare_signals`):

- A field absent on either side is **not** a disagreement.
- All overlapping fields must agree → matched.
- Any single overlapping field disagrees → conflict (caller decides
  whether to quarantine, demote confidence, or accept).
- ``playback_type`` is a query hint and is **never** a conflict-eligible
  field; providers don't observe it, the comparator skips it.
"""
from __future__ import annotations

import hashlib
import logging
from enum import Enum
from typing import Any, Dict, List, Optional, Tuple

from pydantic import BaseModel, ConfigDict, Field, field_validator

from mediavocab.models.work import Work
from mediavocab.taxonomy import (
    RelationRole,
    MediaType, VariantKind, ContentForm, PictureFormat,
    ProgrammeFormat, AccessibilityKind, PIPELINE_SENTINELS,
)
from mediavocab.taxonomy.modality import PlaybackType
from mediavocab.text.iso import country_or_empty
from mediavocab.text.identity import (  # noqa: F401  (RUNTIME_TOLERANCE_S is public here)
    FIELDS, SIGNAL_RUNTIME_TOLERANCE_S as RUNTIME_TOLERANCE_S, any_title_agrees, best_title_score,
    compared_titles, disagree,
    in_other_scripts, one_sided_subtitle, other_version, shared_medium, title_score, two_numbers, vouches_for_name,
)

# (Signals field, entry of identity.FIELDS), in the order of the reported conflicts.
_COMPARED = (
    ("title", "title"), ("artist", "artist"), ("year", "year"), ("country", "country"),
    ("runtime", "runtime_signals"), ("season", "season"), ("episode", "episode"),
    ("medium", "media_type"), ("language", "language"), ("variant_kind", "variant_kind"),
    ("region", "country"), ("source_format", "source_format"),
    ("edition", "edition"), ("fanedit_subtype", "fanedit_subtype"),
)


class SignalsRole(str, Enum):
    """Lifecycle role of a Signals bag in the resolver pipeline
    (spec: §1.7 — resolver-only, not a persisted model).

    A single ``Signals`` type carries three roles distinguished by direction
    of flow (see module docstring §1–3). The ``role`` field makes the current
    lifecycle phase explicit so callers don't have to infer it from context.

    - ``QUERY``: filled by the caller before dispatch; passed to providers.
    - ``OBSERVATION``: filled by a provider after lookup; describes what the
      provider believes the work is.
    - ``RESULT``: produced by the consolidator; the merged consensus.
    """

    QUERY = "query"
    OBSERVATION = "observation"
    RESULT = "result"


_ARTIST_ROLES = (RelationRole.DIRECTOR, RelationRole.PERFORMER, RelationRole.AUTHOR,
                 RelationRole.HOST, RelationRole.CREATOR)


_LOG = logging.getLogger(__name__)


class Signals(BaseModel):
    """Resolver-pipeline bag, normalised for cross-provider comparison
    (spec: A6/§1.7 — resolver-only, not a persisted model).

    Field overlap with Work is deliberate (one comparator); A6 keeps
    Signals-only routing hints (``include_variants``, ``playback_type``,
    ``content_form``, ``picture_format``, ``programme_format``,
    ``accessibility``, ``fanedit_subtype``) off Work — they are routing claims,
    not identity, so they never enter ``signal_hash`` or ``compare_signals``.

    Sub-classifications of ``VariantKind`` that the foundation
    deliberately omits (FANFIX, FANMIX, FANEDIT_SHORT, BONUS_TRACKS)
    live in ``edition`` / ``fanedit_subtype`` as free strings.
    """

    model_config = ConfigDict(extra="forbid", validate_assignment=True)

    title: Optional[str] = None
    # Other titles of the same work. A title agrees when a main title agrees with
    # one of them; no hash reads them.
    # A dump without other titles stays readable for models with no such field.
    aka: List[str] = Field(default_factory=list, exclude_if=lambda titles: not titles)
    artist: Optional[str] = None       # for music/podcast: artist; for video: director
    year: Optional[int] = None
    country: Optional[str] = None      # ISO 3166-1 alpha-2
    runtime: Optional[float] = None    # seconds
    medium: Optional[MediaType] = None
    language: Optional[str] = None     # ISO 639-1
    season: Optional[int] = None       # episodic media
    episode: Optional[int] = None
    content_genres: List[str] = Field(default_factory=list)

    # Release-variant signals
    variant_kind: Optional[VariantKind] = None
    edition: Optional[str] = None
    region: Optional[str] = None       # release region (distinct from origin country)
    source_format: Optional[str] = None

    # Sub-classifications excluded from the foundation VariantKind enum
    # (e.g. "fanfix", "fanmix", "fanedit_short").
    fanedit_subtype: Optional[str] = None

    @field_validator("runtime")
    @classmethod
    def _clean_runtime(cls, v):
        # A source can give a negative one: it must not stop a stored file from loading.
        if v is not None and v < 0:
            _LOG.warning("%r is not a runtime: left empty", v)
            return None
        return v

    @field_validator("country")
    @classmethod
    def _clean_country(cls, v):
        return (country_or_empty(v) or None) if v else v

    # --- Routing hints: never conflict-eligible, never persisted ---

    # Resolver hint — should the cross-source resolver fan out to
    # variant-aware providers? Defaults to False.
    include_variants: bool = False

    # ContentForm hint (§3.3) — primary vs trailer / supplement / reaction.
    # Routing field; the consolidator filters providers when set.
    content_form: Optional[ContentForm] = None

    # Routing-axis hint, orthogonal to ``medium``. The resolver gate
    # filters providers by ``provider.playback_type`` ∋ ``signals.playback_type``;
    # ``None`` means "no preference". Never participates in identity or
    # in :func:`compare_signals` — it is a query field, never observed.
    playback_type: Optional[PlaybackType] = None

    # PictureFormat hint (§4.15) — presentation attribute (colour / dimension /
    # resolution). Technical Release attribute (T6); routing-family (A6), so it
    # never participates in identity (:func:`signal_hash`) or in
    # :func:`compare_signals`. Distinct from the free-text ``source_format``.
    picture_format: Optional[PictureFormat] = None

    # ProgrammeFormat hint (§4.12) — documentary / news / concert / stand_up /
    # talk_show / sports / reality / quiz. Routing-family (A6): orthogonal to
    # ``medium`` (the carrier), never identity, never observed/compared.
    programme_format: Optional[ProgrammeFormat] = None

    # AccessibilityKind hints (§5.4) — subtitles / captions / audio_description /
    # sign_language / transcript / lyrics / dubbed. A routing hint at the Signals
    # layer (a Work acquires per-Release accessibility *tracks*); routing-family
    # (A6), so it never participates in identity or :func:`compare_signals`.
    accessibility: List[AccessibilityKind] = Field(default_factory=list)

    # Lifecycle role — which phase of the resolver pipeline this bag is in.
    # Excluded from compare_signals and merge_signals (it is metadata, not data).
    role: SignalsRole = SignalsRole.QUERY

    # --- Lifecycle constructors ---

    @classmethod
    def as_query(cls, **kwargs) -> "Signals":
        """Construct a query-role Signals (caller → resolver)."""
        kwargs.setdefault("role", SignalsRole.QUERY)
        return cls(**kwargs)

    @classmethod
    def as_observation(cls, **kwargs) -> "Signals":
        """Construct an observation-role Signals (provider → consolidator)."""
        kwargs.setdefault("role", SignalsRole.OBSERVATION)
        return cls(**kwargs)

    def as_result(self) -> "Signals":
        """Return a copy of this Signals marked as the consolidated result."""
        return self.model_copy(update={"role": SignalsRole.RESULT})


class SignalConflict(BaseModel):
    """One signal field on which two ``Signals`` bags disagree
    (spec: §6.5 — the Signals-layer analogue of Conflict; absence is unknown, A2)."""

    model_config = ConfigDict(extra="forbid")

    signal: str
    ours: Any
    theirs: Any


def _as_compared(ours: Signals, theirs: Signals) -> Tuple[Signals, Signals]:
    """Both records with the titles that are compared."""
    titles = compared_titles(ours, theirs, shared_medium(ours.medium, theirs.medium))
    if titles == (ours.title, theirs.title):
        return ours, theirs
    return (ours.model_copy(update={"title": titles[0]}),
            theirs.model_copy(update={"title": titles[1]}))


def _vouched(ours: Signals, theirs: Signals) -> bool:
    """The year and the creator are on both sides and agree. Only then is a
    subtitle on one side of a book no difference."""
    if not (ours.year and theirs.year and ours.artist and theirs.artist):
        return False
    return (not disagree("year", ours.year, theirs.year)
            and not disagree("artist", ours.artist, theirs.artist)
            and not in_other_scripts(ours.artist, theirs.artist))


def _same_work_title(ours: Signals, theirs: Signals, given: Tuple[Optional[str], Optional[str]]) -> bool:
    """For two main titles that disagree: a vouched subtitle, or another title."""
    medium = shared_medium(ours.medium, theirs.medium)
    if one_sided_subtitle(ours.title, theirs.title, medium) and _vouched(ours, theirs):
        return True
    if not ours.aka and not theirs.aka:
        return False
    vouched = _vouched(ours, theirs)
    if any_title_agrees([ours.title, *ours.aka], [theirs.title, *theirs.aka], medium, vouched):
        return True
    # An other title keeps the form of its source, so try the given main titles too.
    return (given != (ours.title, theirs.title) and not two_numbers(ours.title, theirs.title)
            and any_title_agrees([given[0], *ours.aka], [given[1], *theirs.aka], medium, vouched))


def compare_signals(ours: Signals, theirs: Signals) -> List[SignalConflict]:
    """Return overlapping fields that disagree. Empty list ⇒ matched.

    No-overlap is treated as agreement (a missing value is unknown,
    not contradictory).
    """
    conflicts: List[SignalConflict] = []
    given = ours.title, theirs.title
    shared = shared_medium(ours.medium, theirs.medium)
    # From the given titles: a compared title can lose the bracket with the mark.
    marked = other_version(ours, theirs, shared)
    ours, theirs = _as_compared(ours, theirs)
    values, others = ours.__dict__, theirs.__dict__
    for field, rule in _COMPARED:
        a, b = values[field], others[field]
        # No rule reports two equal values.
        if a is None or b is None or a == b and not (marked and field == "title"):
            continue
        medium = (shared,) if field in ("title", "year", "runtime") else ()
        # Before the title rule: normalize drops the brackets that hold a mark.
        version = marked and field == "title"
        unsure = (field == "artist" and bool(a and b) and in_other_scripts(a, b)
                  and not vouches_for_name(ours, theirs, shared))
        if version or unsure or disagree(rule, a, b, *medium):
            if not version and field == "title" and _same_work_title(ours, theirs, given):
                continue
            if field == "title":
                a, b = given
            if isinstance(a, Enum):
                a, b = a.value, b.value
            conflicts.append(SignalConflict(signal=field, ours=a, theirs=b))
    return conflicts


def merge_signals(*bags: Signals) -> Signals:
    """First non-empty value wins per field. ``content_genres`` and ``aka``
    are unioned (insertion order preserved). ``role`` is excluded (metadata,
    not data) — the caller sets it via ``.as_result()``."""
    fields = ("title", "artist", "year", "country", "runtime", "medium",
              "language", "season", "episode",
              "variant_kind", "edition", "region", "source_format",
              "fanedit_subtype", "content_form")
    out: Dict[str, Any] = {}
    for f in fields:
        for b in bags:
            v = getattr(b, f, None)
            if v not in (None, ""):
                out[f] = v
                break
    seen: set = set()
    genres: List[str] = []
    for b in bags:
        for g in getattr(b, "content_genres", None) or []:
            if g not in seen:
                seen.add(g)
                genres.append(g)
    out["content_genres"] = genres
    if any([b.aka for b in bags]):
        out["aka"] = list(dict.fromkeys(title for b in bags for title in b.aka))
    out["include_variants"] = any(getattr(b, "include_variants", False) for b in bags)
    return Signals(**out)


def signals_from(work: Work) -> Signals:
    """The signals of a stored ``Work``, for ``compare_signals``, ``match_keys``
    and ``signal_hash``. ``artist`` is the first of the director, performer,
    author, host and creator credits that the Work has."""
    artist = None
    for role in _ARTIST_ROLES:
        names = [c.entity.name for c in work.credits if c.relation_role is role]
        if names:
            artist = " & ".join(names)
            break
    # What Work.from_signals stored, for a Work with no such credit.
    meta = work.extra.get("signals_meta")
    stored = meta.get("artist") if isinstance(meta, dict) else None
    if not artist and isinstance(stored, str):
        artist = stored
    return Signals(
        title=work.title,
        aka=list(dict.fromkeys(t for t in work._known_titles()[1:] if t != work.title)),
        artist=artist,
        year=work.year,
        runtime=work.runtime,
        country=work.country or None,
        medium=work.media_type,
        language=work.language or None,
        season=work.season,
        episode=work.episode,
        content_genres=list(work.content_genres),
        content_form=work.content_form,
        variant_kind=work.variant_kind,
        edition=work.edition or None,
        source_format=work.source_format or None,
        picture_format=work.picture_format,
        programme_format=work.programme_format,
    )


def match_quality(local: Signals, candidate: Signals) -> float:
    """Score how well ``candidate`` matches ``local`` on ``[0.0, 1.0]``.

    The best fuzzy ratio of the titles and other titles drives the score.
    Another sequel number of the main titles gives 0; year and medium mismatches
    halve it. Returns 1.0 when one side has no overlapping fields to
    compare against.
    """
    score = 1.0
    marked = other_version(local, candidate, shared_medium(local.medium, candidate.medium))
    given = local.title, candidate.title
    local, candidate = _as_compared(local, candidate)
    if local.title and candidate.title:
        if marked:
            score = 0.0
        elif local.aka or candidate.aka:
            best = best_title_score([local.title, *local.aka], [candidate.title, *candidate.aka])
            if given != (local.title, candidate.title) and not two_numbers(local.title, candidate.title):
                best = max(best, best_title_score([given[0], *local.aka], [given[1], *candidate.aka]))
            score *= best
        else:
            score *= title_score(local.title, candidate.title)
    if disagree("year", local.year, candidate.year, shared_medium(local.medium, candidate.medium)):
        score *= 0.5
    if disagree("media_type", local.medium, candidate.medium):
        score *= 0.5
    return max(0.0, min(score, 1.0))


# Bound once: signal_hash is called for each record.
_title_key = FIELDS["title"].key
_artist_key = FIELDS["artist"].key
_year_key = FIELDS["year"].key
_country_key = FIELDS["country"].key
_runtime_key = FIELDS["runtime_signals"].key
_medium_key = FIELDS["media_type"].key
_language_key = FIELDS["language"].key
_variant_key = FIELDS["variant_kind"].key
_edition_key = FIELDS["edition"].key
_source_key = FIELDS["source_format"].key
_fanedit_key = FIELDS["fanedit_subtype"].key


def signal_hash(s: Signals) -> str:
    """A stable hash over the immutable signals — used as a canonical-id
    seed by resolvers."""
    # The order is part of the stable hash contract.
    parts = [
        _title_key(s.title),
        _artist_key(s.artist),
        _year_key(s.year),
        _country_key(s.country),
        _runtime_key(s.runtime),
        _medium_key(s.medium),
        _language_key(s.language),
        f"S{s.season}" if s.season is not None else "",
        f"E{s.episode}" if s.episode is not None else "",
        _variant_key(s.variant_kind),
        _edition_key(s.edition),
        _country_key(s.region),
        _source_key(s.source_format),
        _fanedit_key(s.fanedit_subtype),
    ]
    # Added only when set, so a primary work has one hash with or without it.
    if s.content_form and s.content_form != ContentForm.PRIMARY:
        parts.append(s.content_form.value)
    return hashlib.sha1("|".join(parts).encode("utf-8")).hexdigest()
