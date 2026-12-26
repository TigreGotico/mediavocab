# Models reference
<!-- agent-hint
covers: every model field and the decision guides
source: mediavocab/models/
generated: no
verify: python -c 't=open("docs/models.md", encoding="utf-8").read().split("\n-" + "->\n", 1)[1]; import re, mediavocab as m, mediavocab.models.work as w; S={s.split("`")[1]: s for s in re.split(r"^## ", t, flags=re.M)[1:] if s.startswith("`")}; C={n: getattr(m, n, None) or getattr(w, n) for n in ("Work", "Release", "Chapter", "AccessibilityTrack", "AvailabilityWindow", "Appearance", "Entity", "EntityRef", "Membership", "Signals")}; bad=[(n, f) for n, c in C.items() for f in c.model_fields if not re.search("`%s[`:]" % f, S[n])]; ty=lambda a: a.__name__ if isinstance(a, type) else re.sub(r"^(.*) \| None$", r"Optional[\1]", re.sub(r"[a-z_.]+\.(?=[A-Z])", "", str(a))); bad+=[(n, f, a) for n in ("Work", "Entity", "Membership", "Appearance") for f, a in re.findall(r"^\| (`[^|]*`) \| `([^`]*)`", S[n], re.M) for f in re.findall(r"`(\w+)`", f) if a[0].isupper() or a in ("str", "int", "float", "bool") if a != ty(C[n].model_fields[f].annotation) and "Annotated" not in ty(C[n].model_fields[f].annotation)]; bad+=[k for k in m.ReleaseRelationKind.__members__ if "| `%s` |" % k not in S["ReleaseRelation"]]; assert not bad, bad; ns={}; [exec(b, ns) for b in re.findall(r"^```python\n(from .*?)^```$", t, re.S | re.M)]' && python -m pytest -q tests/models
see: text-utilities.md
-->

All models are pydantic v2. An unknown field name raises a validation error.
Data that has no field goes into `extra`. A negative `runtime` of a `Work`
raises; `Signals` drops it and logs a warning, because it holds what a source
says. `Work`,
`Release`, `Entity`, `Credit` and `Signals` also check a later assignment.

## `Work`: the canonical creative work

| Field | Type | Notes |
|---|---|---|
| `title` | `str` | Required |
| `media_type` | `MediaType` | Required. Pipeline sentinels rejected (T8) |
| `content_form` | `ContentForm` | Default `PRIMARY`. Enters `work_hash` (A8b) |
| `year` | `Optional[int]` | Original release/broadcast year of *this* Work |
| `runtime` | `Optional[float]` | Seconds. `None` for stations / paged / interactive |
| `language` | `str` | The original language of the work, ISO 639-1 / 639-2. `""` = unknown. The language of a dub goes in `Release.audio_language`. No model checks a language code: `validate_language` does |
| `original_languages` | `List[str]` | For multi-lingual originals (e.g. Quebec FR+EN) |
| `country` | `str` | Where a film was produced, a book or a record published, a station broadcasts from. `""` = unknown or several |
| `season`, `episode` | `Optional[int]` | TV / episodic podcast / comic |
| `series_title` | `Optional[str]` | Container series name (denormalised) |
| `episode_orderings` | `Dict[str, int]` | Alternative orderings (`production`, `broadcast`, …) |
| `variant_kind` | `Optional[VariantKind]` | Work-level restructuring. `None` = canonical (A2) |
| `edition` | `str` | Free text |
| `source_format` | `str` | Original capture: `"35mm"`, `"DAB"`, `"Analogue tape"` |
| `content_genres` | `List[str]` | Free. Use `GENRE_*` constants when known |
| `programme_format` | `Optional[ProgrammeFormat]` | Structural format (documentary, concert, stand-up …) |
| `picture_format` | `Optional[PictureFormat]` | Black and white, silent, 3D … Excluded from `work_hash` (A6) |
| `release_status` | `ReleaseStatus` | Defaults to `RELEASED` |
| `aka` | `List[str]` | Alternative spellings. Not part of identity hash |
| `localized_titles` | `List[LocalizedTitle]` | Language-tagged titles |
| `credits` | `List[Credit]` | Who contributed |
| `tracklist` | `List[Appearance]` | Canonical track / chapter order |
| `relations` | `List[WorkRelation]` | Work→Work lineage (COVERS, DERIVED_FROM, …) |
| `external_ids` | `Dict[str, str]` | `{"imdb": "tt..."}` |
| `extra` | `Dict[str, Any]` | Escape hatch for JSON-serialisable values |

The model validator rejects pipeline sentinels.

`Work` and `Signals` keep a country as its ISO 3166-1 alpha-2 code. A name, an
alpha-3 code or an everyday spelling becomes the code. `England`, `Scotland`,
`Wales`, `Britain` and `Northern Ireland` are `GB`. A closed list of own names,
for example `Deutschland`, `España` or `日本`, is read too. Kosovo has no ISO code,
and `XK` is its code here. A closed list of former states, for example `USSR`,
`SU` or `DDR`, stays as written. The MusicBrainz codes `XC` and `XG` become `Czechoslovakia` and
`East Germany`. Any other value, for example `Europe` or `XW`, becomes empty and
logs one warning. `region` is a release region and stays as written.

`Work` has no `production_country`,
`publication_country` or `broadcaster_country`: a filled one raises, and the
error names `country`. An empty one, or one that repeats `country`, is dropped.
A dump of version 3 with a country raises:
[move the value](migration-4.0.md#dumps-of-3x) before you load it.

```python
from mediavocab import MediaType, Work

work = Work(title="Battery", media_type=MediaType.MUSIC, country="US")
print(work.country)  # US
```

## `Release`: a specific manifestation

| Block | Fields |
|---|---|
| Reference | `work: Work` |
| Packaging | `packaging: Optional[ReleasePackaging]`, `edition: str`, `region: str` |
| Format identity (T6) | `container`, `codec`, `bitrate`, `platform`, `resolution` |
| Quality (description) | `hdr`, `audio_channels`, `sample_rate`, `frame_rate`, `aspect_ratio`, `color`, `audio_present`, `picture_format` |
| Delivery | `stream_mode: StreamMode` |
| Localisation | `audio_language` (identity), `subtitle_languages` (description) |
| Lifecycle | `release_status`, `release_date` |
| Rights | `license: str`, `region_locked: Optional[bool]`, `regions_available: List[str]` |
| Availability | `availability_windows: List[AvailabilityWindow]` |
| Playback | `uri`, `image` |
| Navigation / a11y | `chapters: List[Chapter]`, `accessibility: List[AccessibilityTrack]` |
| Composite | `contents: List[Appearance]` |
| Infrastructure | `label`, `distributor`, `relations: List[ReleaseRelation]` |
| Resolver | `match_confidence: float`, `external_ids`, `extra` |

The model validator enforces (a) ordered, non-overlapping
`availability_windows` with at most one open-ended (must be last). Windows that
clash only in real time (mixed time zones) load with a warning. And
(b) `region_locked=False → regions_available` must be empty.

Each cut (theatrical / director's / extended / remaster) is its own
Work (§3.4). `Release.variant_kind` does not exist. The Release-side
distinctions are `packaging` (deluxe / reissue / box-set / bootleg /
regional / promo) and the format-identity block.

`Work.tracklist` is canonical-Work-level (an album's intended track
order). `Release.contents` is manifestation-level (multiple Works
shipped together in a box set / anthology / multi-cut disc).

## `Chapter`: mid-Release marker

`offset` (seconds), `title`, `image`, optional `end`. Chapters are markers, not
Works.

## `AccessibilityTrack`: per-Release a11y asset

`kind: AccessibilityKind`, `language: str` (ISO 639-1), `uri`, `forced`,
`sdh`, `note`. Per-Release because the same Work commonly ships
different a11y profiles across editions.

## `AvailabilityWindow`: single (start, end) availability span

`start: Optional[str]`, `end: Optional[str]` (ISO date), `note: str`.
Ordered, non-overlapping. The trailing window may have `end=None`
(open-ended current availability).

## `Appearance`: Work in a container

| Field | Type | Notes |
|---|---|---|
| `work` | `Work` | The contained Work (identity-fields-only stub OK) |
| `position`, `disc` | `int` | Track / chapter / episode within container |
| `offset` | `Optional[float]` | Seconds into the parent Release where this member starts (DJ mixes, megamixes) |
| `title_override` | `Optional[str]` | If re-titled on this Release |
| `length_override` | `Optional[float]` | If runtime differs from `work.runtime` |
| `is_bonus` | `bool` | Bonus track / chapter flag |
| `attributed_to` | `Optional[EntityRef]` | Required on every Appearance of a split release |

## `Entity`: person / group / organisation / series / device

| Field | Notes |
|---|---|
| `name` | Canonical / search spelling |
| `kind` | `EntityKind` |
| `org_kind` | `Optional[OrganisationKind]`: ORGANISATION-only |
| `aliases` | `List[str]`: other names |
| `birth_year`, `death_year` | `Optional[int]`: PERSON-only |
| `memberships` | `List[Membership]`: for GROUP / SERIES |
| `part_of` | `Optional[EntityRef]`: imprint, sub-label, franchise membership |
| `formed`, `disbanded` | `Optional[str]` |
| `years_active` | `List[str]` |
| `external_ids` | `Dict[str, str]` |
| `extra` | `Dict[str, Any]` |

The model validator enforces:
- `org_kind` only on `kind=ORGANISATION`. An organisation with no `org_kind` is
  valid and logs a warning;
- `birth_year` / `death_year` only on `kind=PERSON`;
- `death_year >= birth_year` when both set.

## `Credit`: entity participation in a Work

`role` keeps the raw source string ("Bass Guitar"). `relation_role`
maps to the closed `RelationRole` enum for programmatic routing.
Section: `PRINCIPAL` / `GUEST` / `STAFF`.

## `EntityRef`: a lightweight pointer

`name`, `kind`, `external_ids`, `localized_names: List[Tuple[str, str]]`.

**When to use `EntityRef` vs `Entity`:**

- `EntityRef`: lightweight reference embedded inside a Work's `credits`
  list, `Appearance.attributed_to`, or `Membership.entity`. Use it when
  you know the name and possibly an external ID, but don't have the full
  entity record. `Work.credits` always contains `EntityRef`, never `Entity`.
- `Entity`: the full persistent record (aliases, memberships, birth/death
  years, lifecycle dates). Stored separately in your entity store. Linked by
  matching `external_ids` or name when you need the full record.

Resolve `EntityRef` against the consumer's entity store using
`external_ids` overlap (authoritative) or `name` equality (fallback).

## `Membership`: temporal group membership (§5.2)

Two orthogonal facets (A5):

| Field | Notes |
|---|---|
| `entity` | `EntityRef` |
| `roles` | `List[str]`: lowercase free text |
| `kind` | `MembershipKind`: `MEMBER` / `TOURING` / `SESSION` |
| `temporal` | `TemporalState`: `ACTIVE` / `ENDED` / `INACTIVE_GROUP` |
| `date_from`, `date_to` | `Optional[str]`: year or ISO date |
| `note` | `Optional[str]` |

**`date_to=None` does NOT mean "current"**: check `temporal`. A defunct
band's last member has `temporal=INACTIVE_GROUP, date_to=None`. Validator
enforces `ACTIVE → date_to=None`.

## Helpers: `mediavocab.helpers.queries`

```text
# Credit traversal
credits_with_role(work, relation_role) -> List[Credit]
primary_credit(work, relation_role=None) -> Optional[Credit]
director(work) -> Optional[Credit]
author(work)   -> Optional[Credit]
performers(work) -> List[Credit]

# Episode / filmography
episodes_of(series_work, all_works) -> List[Work]
filmography_of(entity_ref, all_works, relation_role=None) -> List[Work]

# WorkRelation / ReleaseRelation traversal
relations_of_kind(work, kind: WorkRelationKind) -> List[WorkRelation]
is_sequel_of(work) -> bool           # True if any SEQUEL_TO relation
is_part_of_series(work) -> bool      # True if any PART_OF relation
derived_from(work) -> List[WorkRelation] # all DERIVED_FROM relations
release_variants(release) -> List[ReleaseRelation]  # all SUPERSEDES relations
```

`filmography_of` compares external IDs first. A shared kind of ID decides. Without one the exact name decides, so a
record with an ID of another source is found by the name. A series without a title has no episode in `episodes_of`.

```python
from mediavocab import Credit, EntityKind, EntityRef, MediaType, RelationRole, Work
from mediavocab.helpers import director, episodes_of, filmography_of, performers

scott = EntityRef(name="Ridley Scott", kind=EntityKind.PERSON, external_ids={"imdb": "nm0000631"})
alien = Work(title="Alien", media_type=MediaType.MOVIE,
             credits=[Credit(entity=scott, relation_role=RelationRole.DIRECTOR)])
print(director(alien).entity.name)                      # Ridley Scott
print(performers(alien))                                # []
print([w.title for w in filmography_of(scott, [alien])])  # ['Alien']

lost = Work(title="Lost", media_type=MediaType.EPISODIC_SERIES)
episodes = [Work(title=f"Part {n}", media_type=MediaType.EPISODIC_SERIES, series_title="Lost", season=1, episode=n)
            for n in (2, 1)]
print([w.episode for w in episodes_of(lost, episodes)])   # [1, 2]
```

These are non-normative convenience wrappers: every consumer could write
them in two lines. Their signatures do not change in a minor release. "Non-normative" means they add no new semantics beyond
what the models already express. They do not introduce new constraints or
side effects. Use them for convenience. Don't depend on them for correctness
assertions in your own spec.

## schema.org export: `mediavocab.io`

`work_to_schema_org(work)` and `release_to_schema_org(release)` give a JSON-LD dictionary for `json.dumps`.
A keyword argument adds a property or replaces one.

```python
from mediavocab import AvailabilityWindow, MediaType, Release, Work
from mediavocab.io import release_to_schema_org, work_to_schema_org

pilot = Work(title="Pilot", media_type=MediaType.EPISODIC_SERIES, series_title="Lost", season=1, episode=1)
print(work_to_schema_org(pilot)["@type"])                                     # TVEpisode
print(work_to_schema_org(pilot)["partOfSeason"])                              # {'@type': 'CreativeWorkSeason', 'seasonNumber': 1}
stream = Release(work=pilot, regions_available=["US"], region_locked=True,
                 availability_windows=[AvailabilityWindow(start="2024")])
print(release_to_schema_org(stream)["offers"])                                # {'@type': 'Offer', 'availabilityStarts': '2024', 'eligibleRegion': ['US']}
```

The type comes from the media type. An episode of a series, a podcast or an audio drama is a `TVEpisode`, a
`PodcastEpisode` or a `RadioEpisode`, and a season without an episode is a `TVSeason`, a `PodcastSeason` or a
`RadioSeason`. A record of another media type keeps its own type, such as `ComicStory` or `MusicRecording`. For an
episode or a season, the TMDB page of the series is in `partOfSeries.sameAs`. The IMDb page of a season record is
there too, because IMDb gives a season no ID of its own.

`offers` holds the earliest start and the latest end of the availability windows, and the regions. A radio station
has `makesOffer` in its place. A window without a start or an end is open on that side, so the export writes no date
there.

Some properties stand beside the work on types that schema.org does not give them to, and `availableInCountry` is no
schema.org property: `availabilityEnds`, `availabilityStarts`, `contentUrl`, `countryOfOrigin`, `datePublished`,
`duration`, `encodingFormat`, `episodeNumber`, `genre`, `inLanguage`, `license`, `partOfSeries` and `seasonNumber`.
`contentUrl` belongs to `AudioObject`, `Audiobook` and `MusicVideoObject`. For availability and regions, read
`offers`.

## `WorkRelation`: Work→Work links

```text
class WorkRelation(BaseModel):
    kind: WorkRelationKind
    target: Work
    note: Optional[str] = None
```

**When to use `WorkRelation` vs `variant_kind`:**

- `Work.variant_kind`: describes what *this record* is ("this is the
  Director's Cut"). Set it on the record that holds the variant.
- `WorkRelation(kind=DERIVED_FROM, target=original)`: links two records
  together ("this Director's Cut was derived from the Theatrical Cut").
  Set it when you have both records and want to trace the lineage.
- Both can and should coexist: a Director's Cut Work has `variant_kind=DIRECTORS`
  AND a `WorkRelation(DERIVED_FROM, target=theatrical_work)`.

The `target` is a `Work` populated with only identity fields: don't
recurse into the target's own `relations`, `tracklist`, or `credits`.

## `ReleaseRelation`: Release→Release links

```text
class ReleaseRelation(BaseModel):
    kind: ReleaseRelationKind
    target: Release
    note: Optional[str] = None
```

**WorkRelation vs ReleaseRelation:**

- `WorkRelation`: conceptual link between *creative works* (this film is a
  sequel of that film. This cover is derived from the original recording).
- `ReleaseRelation`: format-level link between *manifested releases* (this
  4K remaster supersedes the original DVD release. This stream is a mirror of
  the broadcast).

| `ReleaseRelationKind` | Semantics |
|---|---|
| `SUPERSEDES` | Newer release replaces an earlier one |
| `PORT_OF` | Platform port of the same base game / IF |
| `MIRROR_OF` | Alternate stream of the same broadcast |
| `REMASTER_OF` | Remastered edition of an earlier release, which stays valid |
| `REISSUE_OF` | New issue of an earlier edition, which stays valid |
| `DERIVED_FROM` | Generic catch-all |

Use sparingly: most distinctions are encoded by format / packaging
plus `release_hash`.

## `License`: typed rights

`Release.license` is an SPDX-style string, and `""` means unknown.
`Release.license_model` is a read-only `License` view of the string, or `None`
when the string is empty:

```python
from mediavocab import Release, Work, MediaType

r = Release(work=Work(title="x", media_type=MediaType.MOVIE),
            license="CC-BY-SA-4.0")
print(r.license_model.attribution)  # True
print(r.license_model.share_alike)  # True
print(r.license_model.commercial)  # True
print(r.license_model.is_open())  # True
```

Well-known constants in `mediavocab.models.license`:
`ALL_RIGHTS_RESERVED`, `PUBLIC_DOMAIN`, `CC0`, `CC_BY`, `CC_BY_SA`,
`CC_BY_NC`, `CC_BY_NC_SA`, `CC_BY_ND`, `CC_BY_NC_ND`. Free-function
predicates (`is_open`, `requires_attribution`, `allows_commercial`, etc.)
operate directly on SPDX strings: see spec §7.2.

## `ExternalIds`: optional typed external identifiers

`mediavocab.ExternalIds` is a typed companion to the canonical
`Dict[str, str]` form. Known fields plus an `extra: Dict[str, Any]`
escape hatch for provider-specific IDs.

```python
from mediavocab import ExternalIds

ids = ExternalIds(isbn_10="0-261-10328-8")
other = ExternalIds(isbn_13="9780261103283")
print(ids.isbn_13)  # 9780261103283
ids.merge(other)  # first-writer-wins
ids.streams       # → List[Stream] expanded from URL/ID keys in `extra`
ids.to_dict()     # plain Dict[str, str]
```

`from_dict(data, media_type=None)` reads the dict form. A known key that names
the ID of a typed field fills that field, if the field has no good value:
`anilist`, `anidb`, `myanimelist`, `igdb`, `librivox`, `podcast_index`,
`apple_podcasts`, `audible`, `openlibrary`, `tmdb` and `isbn`. The dict then
holds the ID once: `to_dict` gives the field name and not the other key. The
other key stays in `extra` when the field holds another ID or takes none.

`media_type` is the type of the work that holds the dict. `anilist`,
`myanimelist` and `openlibrary` can also name a person or a company, so they
fill a field only when `media_type` is given. `tmdb` fills `tmdb_movie` for a
movie or a short film and `tmdb_tv` for an episodic series. `isbn` fills
nothing when `isbn_10` or `isbn_13` has a value, because it can name another
edition.

A bad value in a typed field, for example `tvdb="abc"`, does not raise. It logs
one warning and stays in `extra` under the field name. It is not kept when
`extra` already has that key, or when `from_dict` fills the field from another
key, or when a set field has that name in `to_dict`. The warning is then the
only record of it. `extra` must be a dict, and an unknown field name raises.

On `Work` and `Release` models, use the `external_ids_model` property
to dynamically access or update `external_ids` using this typed model
instance:

```python
from mediavocab import MediaType, Work

my_work = Work(title="The Hobbit", media_type=MediaType.BOOK)

# Access
typed_ids = my_work.external_ids_model
# Update
my_work.external_ids_model = typed_ids
```

`extra` accepts any JSON-serialisable type (str, int, float, bool, list,
dict). Common keys: `"cover_url"`, `"feed_url"`, `"image_url"`, `"slug"`,
`"soundcloud_track_url"`, `"bandcamp_track_url"`, `"youtube_video_id"`.

Note: when using `Work.from_signals()` to construct a Work, non-standard
signal hints (like display-level artist names) are stored in the `extra`
field under a structured `signals_meta` dictionary (e.g.,
`extra["signals_meta"]["artist"]`).

`KNOWN_EXTERNAL_IDS` (exported from `mediavocab`) is a frozenset of every
well-known key string, for O(1) membership testing. It holds the items of
`external_ids.ALL_KNOWN_KEYS`: the key constants and every typed
`ExternalIds` field name.

## `Stream`: playable media stream

`platform` (e.g. `"youtube"`, `"bandcamp"`, `"radio"`), `url`, `kind`
(`"track"` / `"album"` / `"video"` / `"playlist"` / `"stream"`: the
platform's *asset category*, distinct from mediavocab `MediaType`),
optional raw `id`. Aggregated by `ExternalIds.streams`.

## `Signals`: resolver pipeline bag

`mediavocab.Signals` exists only in the resolver pipeline: it is not a
persisted record. Persisted records are `Work`s. Use lifecycle constructors
to make the role explicit:

```python
from mediavocab import MediaType, Signals, SignalsRole
from mediavocab.models.signals import merge_signals

query = Signals.as_query(title="Inception", year=2010, medium=MediaType.MOVIE)
obs   = Signals.as_observation(title="Inception", year=2010, runtime=8880.0)
result = merge_signals(query, obs).as_result()

assert query.role  == SignalsRole.QUERY
assert obs.role    == SignalsRole.OBSERVATION
assert result.role == SignalsRole.RESULT
```

Fields: `title`, `aka`, `artist`, `year`, `country`, `runtime`, `medium`,
`language`, `season`, `episode`, `content_genres`, `variant_kind`,
`edition`, `region`, `source_format`, `fanedit_subtype`,
`include_variants`, `content_form`, `playback_type`, `picture_format`,
`programme_format`, `accessibility`, `role`.

`series_title` is the series of an episode. A provider that answers for an episode filters its source
by it and sets it on the signals that it returns. A query with the series name as `title` finds the
series record, not the episode. `compare_signals` reports a conflict when both sides give a series and
the names differ by the rule of `compare`, and `match_quality` halves. `signal_hash` does not read it, so two episodes that
differ only in the series have one hash. A dump without a series has no `series_title` key. A dump with
one does not load in a mediavocab without the field.

`Signals.country` is a single field (resolver-side hint). `Work.from_signals`
puts it in `Work.country`.

`compare_signals` reads `content_form`: a trailer and the film conflict. Signals
with no `content_form` are the primary work.

Comparison helpers:

```text
compare_signals(a, b) -> List[SignalConflict]   # overlapping disagreements
merge_signals(*bags)  -> Signals                # first-non-empty wins; genres, aka and accessibility unioned
match_quality(local, candidate) -> float        # [0, 1]; 0 for another sequel
signal_hash(s) -> str                           # canonical-id seed
```

`signal_hash` rounds `runtime` to a whole second, so two sources that differ by
one second give two hashes. Only `compare_signals` judges whether two run times
agree.

### Other titles, stored Works and candidate keys

`aka` holds the other titles of the same work. In `compare_signals` a title
agrees when a main title of one side agrees with any title of the other. An
other title with no letter or digit, or of one Latin letter, does not count. Two main titles that are two numbers of one title ("Taxi", "Taxi 2")
never agree. No hash reads `aka`.

`signals_from` gives the signals of a stored `Work`, so that a Work can go into
`compare_signals`, `match_keys` and `signal_hash`. `aka` holds its `aka` and
`localized_titles`. `artist` is the first of the director, performer, author,
host and creator credits, or else the name that `Work.from_signals` stored.
`Work.from_signals` copies `aka` to the Work.

`match_keys` takes a `Work` or `Signals` and gives one key for each known title:
the medium and the normalised title without a leading English article. Use the keys to
find candidates in an index, and `compare_signals` to decide: a pair can share a
key and still conflict.

```python
from mediavocab import MediaType, Signals, Work, compare_signals, signals_from
from mediavocab.text import match_keys

stored = Work(title="The Punisher", media_type=MediaType.EPISODIC_SERIES,
              aka=["Marvel's The Punisher"])
found = Signals(title="Marvel's The Punisher", medium=MediaType.EPISODIC_SERIES)

assert match_keys(stored) & match_keys(found)
assert compare_signals(signals_from(stored), found) == []
```

## `MetadataProvider` ABC

`mediavocab.MetadataProvider` is the abstract base every concrete
provider inherits from. Three routing `ClassVar` axes (A6):

```python
from typing import ClassVar, Optional, Set

from mediavocab import MediaType, PlaybackType, Signals
from mediavocab.models import MetadataProvider, ProviderMatch

class MyProvider(MetadataProvider):
    name: ClassVar[str] = "my_provider"
    media: ClassVar[Set[MediaType]] = {MediaType.MOVIE}
    playback_type: ClassVar[Set[PlaybackType]] = set()
    genre_filter: ClassVar[Set[str]] = set()   # values from KNOWN_GENRES

    def is_available(self) -> bool: ...
    def lookup(self, signals: Signals) -> Optional[ProviderMatch]: ...
```

`provider_matches(provider, signals)` is the three-axis gate. A provider
with `playback_type = {PlaybackType.AUDIO}` is skipped when
`signals.playback_type == PlaybackType.VIDEO`. Empty sets are universal
on that axis. Genre strings in `genre_filter` should be values from
`KNOWN_GENRES`. Unknown strings emit a `WARNING` at class-definition time.

Full walkthrough: [Write a metadata provider](./patterns/writing-a-provider.md).

## Decision guide: Work vs Release

See spec §5.7: the canonical table is maintained there.

## Fields in the code

A script writes this section from the code.

<!-- table: fields:EntityRef -->
**`EntityRef`** `name: str (required)`, `kind: EntityKind (required)`, `external_ids: Dict[str, str] = {}`,
`localized_names: List[Tuple[str, str]] = []`
<!-- /table -->

<!-- table: fields:LocalizedTitle -->
**`LocalizedTitle`** `language: str (required)`, `title: str (required)`, `is_original: bool = False`
<!-- /table -->

<!-- table: fields:WorkRelation -->
**`WorkRelation`** `kind: WorkRelationKind (required)`, `target: Work (required)`, `note: Optional[str] = None`
<!-- /table -->

<!-- table: fields:ReleaseRelation -->
**`ReleaseRelation`** `kind: ReleaseRelationKind (required)`, `target: Release (required)`,
`note: Optional[str] = None`
<!-- /table -->

<!-- table: fields:Entity -->
**`Entity`** `name: str (required)`, `kind: EntityKind (required)`, `org_kind: Optional[OrganisationKind] = None`,
`aliases: List[str] = []`, `birth_year: Optional[int] = None`, `death_year: Optional[int] = None`,
`memberships: List[Membership] = []`, `part_of: Optional[EntityRef] = None`, `years_active: List[str] = []`,
`formed: Optional[str] = None`, `disbanded: Optional[str] = None`, `external_ids: Dict[str, str] = {}`,
`extra: Dict[str, Any] = {}`
<!-- /table -->

<!-- table: fields:Membership -->
**`Membership`** `entity: EntityRef (required)`, `roles: List[str] = []`, `kind: MembershipKind = MEMBER`,
`temporal: TemporalState = ACTIVE`, `date_from: Optional[str] = None`, `date_to: Optional[str] = None`,
`note: Optional[str] = None`
<!-- /table -->

<!-- table: fields:Credit -->
**`Credit`** `entity: EntityRef (required)`, `role: str = ""`, `relation_role: Optional[RelationRole] = None`,
`section: CreditSection = PRINCIPAL`, `note: Optional[str] = None`
<!-- /table -->

<!-- table: fields:Work -->
**`Work`** `title: str (required)`, `media_type: MediaType (required)`, `content_form: ContentForm = PRIMARY`,
`year: Optional[int] = None`, `runtime: Optional[float] = None`, `language: str = ""`,
`original_languages: List[str] = []`, `country: str = ""`, `season: Optional[int] = None`,
`episode: Optional[int] = None`, `series_title: Optional[str] = None`, `episode_orderings: Dict[str, int] = {}`,
`variant_kind: Optional[VariantKind] = None`, `edition: str = ""`, `source_format: str = ""`,
`content_genres: List[str] = []`, `programme_format: Optional[ProgrammeFormat] = None`,
`picture_format: Optional[PictureFormat] = None`, `release_status: ReleaseStatus = RELEASED`, `aka: List[str] = []`,
`localized_titles: List[LocalizedTitle] = []`, `credits: List[Credit] = []`, `tracklist: List[Appearance] = []`,
`relations: List[WorkRelation] = []`, `external_ids: Dict[str, str] = {}`, `extra: Dict[str, Any] = {}`
<!-- /table -->

<!-- table: fields:Appearance -->
**`Appearance`** `work: Work (required)`, `position: int (required)`, `disc: int = 1`,
`offset: Optional[float] = None`, `title_override: Optional[str] = None`, `length_override: Optional[float] = None`,
`is_bonus: bool = False`, `attributed_to: Optional[EntityRef] = None`
<!-- /table -->

<!-- table: fields:Release -->
**`Release`** `work: Work (required)`, `packaging: Optional[ReleasePackaging] = None`, `edition: str = ""`,
`region: str = ""`, `container: str = ""`, `codec: str = ""`, `bitrate: str = ""`, `platform: str = ""`,
`resolution: str = ""`, `hdr: str = ""`, `audio_channels: str = ""`, `sample_rate: Optional[int] = None`,
`frame_rate: Optional[float] = None`, `aspect_ratio: str = ""`, `color: Optional[bool] = None`,
`audio_present: Optional[bool] = None`, `picture_format: Optional[PictureFormat] = None`,
`stream_mode: StreamMode = ON_DEMAND`, `audio_language: str = ""`, `subtitle_languages: List[str] = []`,
`release_status: ReleaseStatus = RELEASED`, `release_date: Optional[str] = None`, `license: str = ""`,
`region_locked: Optional[bool] = None`, `regions_available: List[str] = []`,
`availability_windows: List[AvailabilityWindow] = []`, `uri: str = ""`, `image: str = ""`,
`chapters: List[Chapter] = []`, `accessibility: List[AccessibilityTrack] = []`, `contents: List[Appearance] = []`,
`label: Optional[EntityRef] = None`, `distributor: Optional[EntityRef] = None`,
`relations: List[ReleaseRelation] = []`, `match_confidence: float = 0.0`, `external_ids: Dict[str, str] = {}`,
`extra: Dict[str, Any] = {}`
<!-- /table -->

<!-- table: fields:Chapter -->
**`Chapter`** `offset: float (required)`, `title: str = ""`, `image: str = ""`, `end: Optional[float] = None`
<!-- /table -->

<!-- table: fields:AccessibilityTrack -->
**`AccessibilityTrack`** `kind: AccessibilityKind (required)`, `language: str = ""`, `uri: str = ""`,
`forced: bool = False`, `sdh: bool = False`, `note: Optional[str] = None`
<!-- /table -->

<!-- table: fields:AvailabilityWindow -->
**`AvailabilityWindow`** `start: Optional[str] = None`, `end: Optional[str] = None`, `note: str = ""`
<!-- /table -->

<!-- table: fields:Conflict -->
**`Conflict`** `field: str (required)`, `ours: Any = None`, `theirs: Any = None`
<!-- /table -->

<!-- table: fields:ExternalIds -->
**`ExternalIds`** `musicbrainz_recording: Optional[str] = None`, `musicbrainz_release: Optional[str] = None`,
`musicbrainz_release_group: Optional[str] = None`, `musicbrainz_work: Optional[str] = None`,
`musicbrainz_artist: Optional[str] = None`, `musicbrainz_label: Optional[str] = None`, `imdb: Optional[str] = None`,
`tmdb_movie: Optional[int] = None`, `tmdb_tv: Optional[int] = None`, `tvdb: Optional[int] = None`,
`tvmaze: Optional[int] = None`, `trakt_id: Optional[int] = None`, `isbn_10: Optional[str] = None`,
`isbn_13: Optional[str] = None`, `olid: Optional[str] = None`, `goodreads: Optional[str] = None`,
`google_books_id: Optional[str] = None`, `wikidata: Optional[str] = None`, `tmdb_person: Optional[int] = None`,
`imdb_person: Optional[str] = None`, `discogs_artist: Optional[int] = None`,
`audiodb_artist_id: Optional[int] = None`, `audiodb_album_id: Optional[int] = None`,
`audiodb_track_id: Optional[int] = None`, `bandcamp_band_id: Optional[int] = None`,
`soundcloud_user_id: Optional[str] = None`, `youtube_channel_id: Optional[str] = None`,
`youtube_music_artist_browse_id: Optional[str] = None`, `metal_archives_band: Optional[int] = None`,
`metal_archives_release: Optional[int] = None`, `metal_archives_song: Optional[int] = None`,
`metal_archives_label: Optional[int] = None`, `metal_archives_artist: Optional[int] = None`,
`fanedit_id: Optional[int] = None`, `derived_from_imdb: Optional[str] = None`,
`discogs_release: Optional[int] = None`, `bluray_com_id: Optional[int] = None`,
`dvdcompare_id: Optional[str] = None`, `podcast_index_id: Optional[int] = None`,
`audible_asin: Optional[str] = None`, `librivox_id: Optional[int] = None`, `apple_podcast_id: Optional[int] = None`,
`listen_notes_id: Optional[str] = None`, `anilist_id: Optional[int] = None`, `mal_id: Optional[int] = None`,
`anidb_id: Optional[int] = None`, `anilist_staff_id: Optional[int] = None`,
`anilist_studio_id: Optional[int] = None`, `anilist_character_id: Optional[int] = None`,
`mal_person_id: Optional[int] = None`, `mal_studio_id: Optional[int] = None`,
`mal_character_id: Optional[int] = None`, `opencritic_id: Optional[int] = None`, `rawg_id: Optional[int] = None`,
`igdb_id: Optional[int] = None`, `iheart_station_id: Optional[str] = None`,
`iheart_podcast_id: Optional[str] = None`, `iheart_episode_id: Optional[str] = None`,
`iheart_artist_id: Optional[str] = None`, `iheart_track_id: Optional[str] = None`,
`iheart_playlist_id: Optional[str] = None`, `extra: Dict[str, Any] = {}`
<!-- /table -->

<!-- table: fields:Stream -->
**`Stream`** `platform: str (required)`, `url: str (required)`, `kind: str (required)`, `id: Optional[str] = None`
<!-- /table -->

<!-- table: fields:License -->
**`License`** `identifier: str = ""`, `name: str = ""`, `url: str = ""`, `attribution: bool = True`,
`share_alike: bool = False`, `commercial: bool = True`, `derivatives: bool = True`, `is_public_domain: bool = False`
<!-- /table -->

<!-- table: fields:Signals -->
**`Signals`** `title: Optional[str] = None`, `aka: List[str] = []`, `artist: Optional[str] = None`,
`year: Optional[int] = None`, `country: Optional[str] = None`, `runtime: Optional[float] = None`,
`medium: Optional[MediaType] = None`, `language: Optional[str] = None`, `season: Optional[int] = None`,
`episode: Optional[int] = None`, `series_title: Optional[str] = None`, `content_genres: List[str] = []`,
`variant_kind: Optional[VariantKind] = None`, `edition: Optional[str] = None`, `region: Optional[str] = None`,
`source_format: Optional[str] = None`, `fanedit_subtype: Optional[str] = None`, `include_variants: bool = False`,
`content_form: Optional[ContentForm] = None`, `playback_type: Optional[PlaybackType] = None`,
`picture_format: Optional[PictureFormat] = None`, `programme_format: Optional[ProgrammeFormat] = None`,
`accessibility: List[AccessibilityKind] = []`, `role: SignalsRole = QUERY`
<!-- /table -->

<!-- table: fields:SignalConflict -->
**`SignalConflict`** `signal: str (required)`, `ours: Any (required)`, `theirs: Any (required)`
<!-- /table -->

<!-- table: fields:ProviderMatch -->
**`ProviderMatch`** `provider: str (required)`, `confidence: float (required)`, `signals: Signals = Signals()`,
`external_ids: ExternalIds = ExternalIds()`
<!-- /table -->

<!-- table: fields:ResolutionConflict -->
**`ResolutionConflict`** `provider: str (required)`, `against: str (required)`, `fields: List[SignalConflict] = []`
<!-- /table -->

<!-- table: fields:MergeStrategy -->
**`MergeStrategy`** `provider_priority: List[str] = []`, `title_strategy: str = "longest"`,
`edition_strategy: str = "first"`
<!-- /table -->

<!-- table: id-keys -->
| Constant | Constant | Constant |
| --- | --- | --- |
| `IMDB` = `imdb` | `TMDB` = `tmdb` | `TVMAZE` = `tvmaze` |
| `TVDB` = `tvdb` | `MUSICBRAINZ_ARTIST` = `musicbrainz_artist` | `MUSICBRAINZ_RECORDING` = `musicbrainz_recording` |
| `MUSICBRAINZ_RELEASE` = `musicbrainz_release` | `MUSICBRAINZ_RELEASE_GROUP` = `musicbrainz_release_group` | `MUSICBRAINZ_LABEL` = `musicbrainz_label` |
| `DISCOGS_ARTIST` = `discogs_artist` | `DISCOGS_RELEASE` = `discogs_release` | `SPOTIFY` = `spotify` |
| `ISRC` = `isrc` | `LASTFM` = `lastfm` | `AUDIODB_ARTIST` = `audiodb_artist_id` |
| `AUDIODB_ALBUM` = `audiodb_album_id` | `AUDIODB_TRACK` = `audiodb_track_id` | `BANDCAMP_ARTIST` = `bandcamp_band_id` |
| `SOUNDCLOUD_USER` = `soundcloud_user_id` | `YOUTUBE_MUSIC_ARTIST_BROWSE` = `youtube_music_artist_browse_id` | `ISBN` = `isbn` |
| `OPENLIBRARY` = `openlibrary` | `GOODREADS` = `goodreads` | `AUDIBLE` = `audible` |
| `LIBRIVOX` = `librivox` | `PODCAST_INDEX` = `podcast_index` | `APPLE_PODCASTS` = `apple_podcasts` |
| `TUNEIN` = `tunein` | `RADIO_BROWSER` = `radio_browser` | `RDS_PI` = `rds_pi` |
| `BIG_FINISH` = `big_finish` | `IGDB` = `igdb` | `MOBYGAMES` = `mobygames` |
| `STEAM` = `steam` | `GOG` = `gog` | `IFDB` = `ifdb` |
| `FANEDIT_IFDB` = `fanedit_ifdb` | `FANEDIT_ORG` = `fanedit_org` | `IFICTION` = `ifiction` |
| `ALEXA_SKILL` = `alexa_skill` | `GOOGLE_ACTION` = `google_action` | `MYCROFT_SKILL` = `mycroft_skill` |
| `IAFD` = `iafd` | `ADULTFILMDATABASE` = `adultfilmdatabase` | `COMIXOLOGY` = `comixology` |
| `ANILIST` = `anilist` | `MYANIMELIST` = `myanimelist` | `ANIDB` = `anidb` |
| `LETTERBOXD` = `letterboxd` | `BANDCAMP` = `bandcamp` | `SOUNDCLOUD` = `soundcloud` |
| `YOUTUBE_CHANNEL` = `youtube_channel` | `YOUTUBE_CHANNEL_ID` = `youtube_channel_id` | `YOUTUBE_VIDEO` = `youtube_video` |
| `YOUTUBE_MUSIC_ARTIST` = `youtube_music_artist` | `HARDCOVER` = `hardcover` | `READING_GLASSES` = `reading_glasses` |
| `PODCAST_INDEX_FEED` = `podcast_index_feed` | `RADIO_BROWSER_UUID` = `radio_browser_uuid` | `IHEART_STATION` = `iheart_station_id` |
| `IHEART_PODCAST` = `iheart_podcast_id` | `IHEART_EPISODE` = `iheart_episode_id` | `IHEART_ARTIST` = `iheart_artist_id` |
| `IHEART_TRACK` = `iheart_track_id` | `IHEART_PLAYLIST` = `iheart_playlist_id` | `SOUNDCLOUD_TRACK` = `soundcloud_track_id` |
| `SOUNDCLOUD_PLAYLIST` = `soundcloud_playlist_id` | `BANDCAMP_TRACK` = `bandcamp_track_id` | `BANDCAMP_ALBUM` = `bandcamp_album_id` |
| `YOUTUBE_PLAYLIST` = `youtube_playlist` | `YOUTUBE_BROWSE` = `youtube_browse` | `YOUTUBE_ALBUM_BROWSE` = `youtube_album_browse` |
| `TUNEIN_STATION` = `tunein_station_id` | `SOMA_FM_CHANNEL` = `soma_fm_channel_id` | `AUDIOBOOKER_ID` = `audiobooker_id` |
| `FANEDIT_SLUG` = `fanedit_slug` | `HOME_ASSISTANT` = `home_assistant` | `MQTT_TOPIC` = `mqtt_topic` |
| `WIKIDATA` = `wikidata` | `YOUTUBE` = `youtube` |  |
<!-- /table -->

---
[← Taxonomy reference](taxonomy.md) · [Home](index.md) · [Text utilities →](text-utilities.md)
