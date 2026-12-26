# mediavocab: Formal Specification
<!-- agent-hint
covers: the rules of the models, the value sets and the operations
source: mediavocab/
generated: the blocks between `table:` comments, by scripts/spec_tables.py
verify: python scripts/spec_tables.py --check && python -m pytest -q tests/test_spec_tables.py tests/test_spec_axioms.py
see: index.md
-->

**Version:** 2.0 (the `SPEC_VERSION` constant. Stability: §8)
**Status:** Stable.

This page holds the rules that the code implements. A script writes the tables of values from the code.

`SPEC_VERSION` numbers this document. It advances only when a normative clause is added, changed or removed. Its major
number follows the stability line of §8 (identity hashes, enum values, model fields). The package version is
independent: it follows semantic versioning of the API, so the package major can advance while the spec major stays, and
a spec minor can arrive in a package patch. Pin behaviour by `SPEC_VERSION` and imports by the package version.

**Scope:** a vocabulary and data-model library for software that catalogues, resolves, plays or recommends media
content.

## 1. First principles

### 1.1 The problem, 1.2 two views

mediavocab defines one shared vocabulary for media: the kinds of media, who takes part, how editions relate to works and
how group members change. Consuming packages hold the application logic. A media object has a machine identity (a schema
row with an ID) and a human one (a memory, a category). The model separates, on every field, what is machine-stable from
what a human can change, and does not mix the two.

### 1.3 Three independent things, 1.4 six models

The creative artefact, its physical manifestation and a participant vary independently, so each has its own identity. A
**Work** is the canonical creative artefact (a song, a film, an episode, a radio station, a book, a game). A **Release**
is one manifestation of a Work (a pressing, a remaster, a stream, a disc), and one Work has many. An **Entity** takes
part in a Work and is not one (a person, a band, a label, a series, a smart speaker). Three more models connect them:
**Appearance** (the position of a Work inside a container Release), **Credit** (the contribution of an Entity to one
Work) and **Membership** (the presence of an Entity in a group Entity for a time). These six are the whole object graph.
The enums and text utilities exist to describe, identify, route or compare instances of them.

### 1.5 Identity, routing, description

Each field of each model is in exactly one family.

- **Identity**: a difference means a different thing (title, year, runtime, type, edition). These feed `work_hash` and
  `release_hash` and do not change after canonicalisation.
- **Routing**: it selects providers, pipelines and UI surfaces (playback type, genres, programme format). The hashes do
  not read it, and it can change freely.
- **Description**: it accumulates as more sources contribute (credits, tracklist, accessibility tracks, `external_ids`,
  `extra`). A new value is enrichment, not a conflict.

### 1.6 Intended consumers, 1.7 non-goals

Consumers are metadata resolution libraries, scrapers, archivers, players, streaming clients, recommendation engines,
deduplication pipelines and library managers. Non-goals: provider API clients, playback routing or intent
classification, persistence, deduplication or ID allocation, NLU or voice-assistant logic, and business logic of one
consumer.

## 2. Axioms and theorems

### 2.1 Axioms

**A1: Schema-or-database admission for `MediaType`.** A value is admitted when no orthogonal axis fits and at least one
of these holds: (a) its mandatory fields differ from every other type; (b) its authoritative external databases (ISRC,
ISBN, IFDB and the like) are disjoint from every other type's; (c) its comparison tolerances differ from every other
type's. Two kinds that share schema, databases and tolerances are one type: genre tags separate them.

**A2: Absence is not a value.** A standard edition is `variant_kind = None`. An ongoing membership is `date_to = None`
with `temporal = ACTIVE`. No enum value marks the absence of a distinction.

**A3: Delivery is not identity.** A livestream of a radio station is a Release with a streaming URI, not another kind of
content. `MediaType` says what a work is, not how it is delivered. Devices, codecs, containers, resolutions and bitrates
belong to the Release, never to the Work.

**A4: One Work, one `MediaType` for life.** A Work commits its `MediaType` at construction. Two distribution channels of
one artefact are two Releases of one Work. When one recording has materially different schemas in two channels (an ASMR
ISRC release and the same recording in an RSS feed), it is two Works with `WorkRelation(DERIVED_FROM)`. The classifier
commits to a type before a Work exists.

**A5: Membership is temporal and has a status.** `date_to = None` does not mean a current member: the last known member
of a defunct band has `date_to = None` and `temporal = INACTIVE_GROUP`. Temporal state and membership kind are
orthogonal, and both are stored.

**A6: Routing axes are orthogonal to identity.** A concern that does not change the schema is a typed field (usually a
ClassVar of a provider and an optional hint of the resolver bag), not a `MediaType` value. Routing axes are absent from
`work_hash` and `release_hash`. Identity is the media type and the identity fields. The resolver gate has three axes:
media type, `playback_type` and `genre_filter`. `content_form` is not in the gate, but it is a typed field of `Work` and
`Signals` and a hash input by A8b.

**A7: One source of truth per fact.** A value with a typed home goes there. The same value is not repeated as a
relation, an `extra` key or a free string in the same record.

**A8: A human distinction gets a typed field, on a threshold.** When people treat two records as different things and no
identity field separates them, the distinction gets a typed field. "People sometimes call it differently" is not enough
(that is `aka`).

- **A8a**: the distinction gets a typed field. Its family depends on whether two records would collide without it.
- **A8b**: the field enters the identity hash only when, without it, two records with disjoint meaning would share a
  digest. Otherwise it is routing or description.

`ContentForm` is admitted by A8a, and enters `work_hash` by A8b: title, year and media type do not separate a trailer
from the primary work.

**A9: A relation kind earns its place.** A `RelationRole`, `WorkRelationKind` or `ReleaseRelationKind` value is admitted
only when both hold: (a) no identity field already implies the link (`season`, `episode` and `series_title` place an
episode in its series); (b) no relation kind of the same family already covers it, and consumers traverse it as a
distinct edge. Relations are navigation, never identity (A6). `EPISODE_OF` is rejected by A9(a). A channel is not a
`RelationRole` (T9).

### 2.2 Theorems

- **T1: Genre is not type** (A1). Documentary, anime and noir change no schema, database or tolerance. `content_genres`
  carries them.
- **T2: Work, Release and Appearance differ** (§1.3). A song, an album and the position of the song on it are three
  things.
- **T3: A band roster is not a release lineup** (A3). Producers, session musicians and guests contribute to a Release
  and are not members of the band.
- **T4: A station is a Work** (A3). A radio station or TV channel has a stable catalogue identity, several stream URLs
  and cross-references. The URLs are Releases.
- **T5: Credit structure is schema** (A1). A cast, a director and a sound designer is another schema than one narrator,
  so `AUDIO_DRAMA` stands beside `AUDIOBOOK`.
- **T6: Technical attributes are Release fields** (A3). Colour, aspect ratio, frame rate, audio channels, codec,
  container, bitrate and resolution describe the manifestation. Two editions can differ on each of them with the same
  identity.
- **T7: `MediaType` follows the distribution schema** (A1). A rap track is `MUSIC` because it has an ISRC. An ASMR
  recording is `MUSIC` from a label and `PODCAST` from RSS.
- **T8: Pipeline sentinels never reach a Work** (A4). The classifier can report `GENERIC`, `NOT_MEDIA` or `CONTROL`. A
  `Work` with one of them raises at validation.
- **T9: A channel or feed is an Entity or a Work, never a relation role** (T4, A9). A channel, podcast feed or station
  with a stable identity and playable streams is a Work. Otherwise it is an Entity with an `OrganisationKind` such as
  `BROADCASTER` or `NETWORK`. Content links to it by a `RelationRole` such as `PUBLISHER` or `CREATOR`, or by a Work or
  Entity reference. There is no `CHANNEL` role.

## 3. Axes

### 3.1 The layered axis table

| Layer | Axes | Family |
| :--- | :--- | :--- |
| Work identity | `MediaType`, `ContentForm`, `VariantKind` | identity |
| Work routing | `content_genres`, `programme_format`, `picture_format` | routing |
| Release identity | `region`, `container`, `codec`, `bitrate`, `platform`, `resolution`, `audio_language` | identity |
| Release routing | `StreamMode` | routing |
| Release packaging | `ReleasePackaging` | description |
| Release rights | `license` (SPDX string) | description |
| Derived | `PlaybackType`, `Structure` (functions of `MediaType`) | routing |
| Signals hint | `playback_type`, `picture_format`, `programme_format`, `accessibility`, `include_variants` | routing |

Identity axes hash. Routing axes gate dispatch. Description axes accumulate. No axis is in two layers. Sections 3.2 to
3.12 are the rows below.

| § | Axis | Rule |
| :--- | :--- | :--- |
| 3.2 | `MediaType` (schema) | What schema, databases and tolerances. It is `Work.media_type` for the life of the Work (A4). |
| 3.3 | `ContentForm` (experiential) | Whether a Work is primary or supplementary. A trailer is `MOVIE` with `TRAILER` and `WorkRelation(TRAILER_FOR=parent)`; a reaction video on an episode is `EPISODIC_SERIES` with `REACTION` and `REACTION_TO`. Orthogonal to schema and genre (a podcast can have a trailer). The one perception axis in identity (A8): without it a film and its trailer would share a hash. |
| 3.4 | `VariantKind` (restructuring, Work only) | Why a Work differs from a canonical sibling. Official and fan cuts are treated alike. Each cut is its own `Work`, linked to its siblings by `FANEDIT_OF`, `DERIVED_FROM` or `ADAPTED_FROM`. A box set of cuts is one `Release` whose `contents` lists each cut. `Release` has no `variant_kind`. `None` is the canonical form (A2). |
| 3.5 | `ReleasePackaging` (packaging) | How a Release is packaged, whatever Works it carries: `Release.packaging`, description family. |
| 3.6 | `content_genres` (aesthetic) | What the experience is like, never what kind of thing it is (T1). Routing (A6): a provider can declare `genre_filter`. The hashes do not read genres. |
| 3.7 | `ProgrammeFormat` | The format of a programme, not its flavour: `Work.programme_format`, routing, apart from `content_genres` because databases treat format as a structural facet. |
| 3.8 | `PlaybackType` (derived) | The player surface a Work needs, from `infer_playback_type(media_type)`. Never stored on `Work` or `Release` (A6, A7). A consumer can override it with `playback_type` on the resolver bag. |
| 3.9 | `StreamMode` (delivery) | On demand, live or continuous: a property of the Release, never of the Work (A3). |
| 3.10 | `license` (rights) | An SPDX-style identifier (`"CC-BY-SA-4.0"`, `"all_rights_reserved"`, `""` unknown) that the predicates of §7.2 read. `Release.license_model` is a read-only typed view, never stored (A7). |
| 3.11 | `PictureFormat` (presentation) | Colour, dimension and resolution of a presentation: a technical attribute of the manifestation (T6), routing (A6), read by no hash and not by `compare_signals`. It differs from the free text `source_format`, the distribution container or capture medium ("Blu-ray", "Vinyl", "35mm"). It is `Work.picture_format` and `Release.picture_format` (default `None`, A2) and the `Signals.picture_format` hint. |
| 3.12 | `Structure` (derived) | A single unit, a series of instalments, an unbounded stream or an ordered set, from `infer_structure(media_type)`. Never stored (A6, A7). A classifier can override the default for one utterance. |

## 4. Labels

Each enum value is admitted by an axiom or theorem. The [values in the code](taxonomy.md#values-in-the-code) are a list
that a script writes, with the genre constants.

### 4.1 `MediaType`

**Inclusion (A1):** another mandatory field set, disjoint authoritative databases or other comparison tolerances than
every other type.

The lines below give the derived `PlaybackType` (§4.11), `Structure` (§4.16) and runtime quantum of the hash (§6.2)
of each value.

<!-- table: media-types -->
**PlaybackType.** `VIDEO`: `MOVIE`, `SHORT_FILM`, `EPISODIC_SERIES`, `TV`, `MUSIC_VIDEO`. `AUDIO`: `MUSIC`,
`PODCAST`, `AUDIOBOOK`, `AUDIO_DRAMA`, `RADIO`, `SOUND_EFFECT`, `PROCEDURAL_AMBIENT`. `PAGED`: `BOOK`, `COMIC`.
`INTERACTIVE`: `GAME`, `INTERACTIVE_FICTION`. `UNKNOWN`: `PLAYLIST`.

**Structure.** `SINGLE`: `MOVIE`, `SHORT_FILM`, `MUSIC`, `MUSIC_VIDEO`, `AUDIOBOOK`, `BOOK`, `COMIC`, `GAME`,
`INTERACTIVE_FICTION`, `SOUND_EFFECT`. `EPISODIC`: `EPISODIC_SERIES`, `PODCAST`, `AUDIO_DRAMA`. `CONTINUOUS`: `TV`,
`RADIO`, `PROCEDURAL_AMBIENT`. `COLLECTION`: `PLAYLIST`.

**Quantum.** 120 s: `MOVIE`. 5 s: `SHORT_FILM`. 30 s: `EPISODIC_SERIES`, `MUSIC_VIDEO`. 0 s: `TV`, `RADIO`, `BOOK`,
`COMIC`, `GAME`, `INTERACTIVE_FICTION`, `SOUND_EFFECT`, `PROCEDURAL_AMBIENT`. 3 s: `MUSIC`. 60 s: `PODCAST`,
`AUDIOBOOK`, `AUDIO_DRAMA`. `QUANTUM_SKIP`: `PLAYLIST`.
<!-- /table -->

| Value | Admitted by | Definition and schema |
| :--- | :--- | :--- |
| `MOVIE` | A1(a)(b) | Feature-length narrative film with a theatrical-class release: title, director, cast, runtime (40 min or more by convention), release date, IMDB/TMDB IDs, production country. Documentaries, animated films and adult films are here, with a genre tag. |
| `SHORT_FILM` | A1(b)(c) | Festival-circuit short film: own databases and award lists, a festival premiere date, 40 min or less by convention, a quantum of 5 s. |
| `EPISODIC_SERIES` | A1(a)(b) | On-demand episodic video (anime, drama, sitcom, web series): series title, season, episode, network, first air date, TVmaze/TVDB IDs. |
| `TV` | A1(b)(c), T4 | Live linear or IPTV channel. The channel is the Work, known by its broadcaster and not by its programmes. No skip: the publisher sets the schedule. Databases are M3U, EPG and DVB identifiers. |
| `MUSIC` | A1(a)(b)(c), T7 | Audio recording distributed through music pipelines: artist, album, track number, ISRC, duration, MusicBrainz ID, label. |
| `MUSIC_VIDEO` | A1(a)(b)(c) | Promotional or performance video of a musical work: director, other providers. |
| `PODCAST` | A1(b) | Episodic non-music audio from RSS or a podcast platform: host, show title, episode GUID, feed URL. |
| `AUDIOBOOK` | A1(a)(b), T5 | A complete literary work read by one narrator: author, narrator, chapter count, ISBN-derived IDs. |
| `AUDIO_DRAMA` | A1(a)(b), T5 | Performed audio with a cast, a director and sound design. |
| `RADIO` | A1(b)(c), T4 | Live linear audio, stations and channels: the audio counterpart of `TV`. The station is a Work with `episode = None` and `runtime = None`. Its stream URLs are Releases. |
| `BOOK` | A1(a)(b) | A written work: fiction, non-fiction, poetry, essays, anthologies: ISBN, author, publisher, page count, edition. An ebook is a Release with `container` "EPUB" or "PDF". Comics and graphic novels are `COMIC`. |
| `COMIC` | A1(a)(b) | Sequential art: issues, graphic novels, manga, webcomics, strips. `episode` holds the issue or chapter, `season` the volume, `series_title` the run title. |
| `GAME` | A1(a)(b) | Interactive software: platform, developer, publisher, IGDB/RAWG IDs. It lets a resolver route "play". |
| `INTERACTIVE_FICTION` | A1(a)(b) | Text or voice driven branching narrative: parser, choice and voice games. Its databases (IFDB, ifiction) differ from those of `GAME`. |
| `SOUND_EFFECT` | A1(a)(b)(c) | A discrete catalogued clip whose identity is a category taxonomy, not an artist: category, precise runtime (0 s tolerance), source library IDs. No artist and no ISRC. |
| `PROCEDURAL_AMBIENT` | A1(a)(b) | Generated, parameterised or looping-preset ambient audio. The test: membership of a generator platform registry (myNoise, Moodist, Noisli, Endel) and no ISRC. The preset is the identity, and the user sets the runtime. A single loop counts. `StreamMode.CONTINUOUS` is a playback choice, not a type. |
| `PLAYLIST` | A1(a)(b) | A user-curated collection across types: `tracklist` of appearances, a curator `Credit` with `RelationRole.CURATOR`. Its Works keep their own type. |

`PLAYLIST` is the exception to "a Work is a canonical artefact". Its identity is at the source: the `external_ids` entry
of the upstream playlist. Reorder, add and remove do not make another Work. A standalone `.m3u` without a source takes
its identity from the file path. A consumer that needs content-based deduplication hashes the title and the
`external_ids` of the appearances itself.

**MUSIC, SOUND_EFFECT or PROCEDURAL_AMBIENT.** The first match wins:

1. An ISRC or a MusicBrainz or Discogs ID: `MUSIC`.
2. In a generator platform database: `PROCEDURAL_AMBIENT`.
3. A finite recording in a sound-effect library (Freesound, BBC Sound Effects, Soundsnap, ZapSplash): `SOUND_EFFECT`.
4. Otherwise, 60 s or less and tagged by category: `SOUND_EFFECT`.

**Pipeline sentinels** share the enum so that dispatch tables stay exhaustive. A `Work` with one of them raises (T8).

`GENERIC`: media of an unresolved kind. Transient. `NOT_MEDIA`: the query is not a media intent (facts, device control
of non-media devices, reminders, "who starred in X"). Terminal. `CONTROL`: a playback verb (pause, skip, volume, seek)
that acts on the session. Terminal, and apart from `NOT_MEDIA` because players send it to a session controller.

**Rejected values:**

`DOCUMENTARY`, `NEWS`, `CONCERT` and `STAND_UP` are `ProgrammeFormat`. `ANIME` and `CARTOON` are a genre or a technique
of `MOVIE` or `TV`. `AUDIO` and `VIDEO` are signal types, not content. `LIVESTREAM` is a Release with `StreamMode.LIVE`
(A3). `ADULT` is `content_genres=["adult"]`, and `HENTAI` is two genre tags, anime and adult. `ASMR` is a genre tag on
`MUSIC` or `PODCAST`. `TRAILER`, `BEHIND_THE_SCENES` and `SOCIAL_CLIP` are `ContentForm`; `REACTION` is
`ContentForm.REACTION` with a `WorkRelation`. `AUDIO_DESCRIPTION` is an `AccessibilityTrack`. `SILENT_MOVIE` and
`BLACK_WHITE_MOVIE` are `MOVIE` with `audio_present=False` or `color=False` on the Release (T6). `RADIO_THEATRE` is
`AUDIO_DRAMA` with `content_genres=["radio_drama"]`.

### 4.2 `ContentForm`

A Work is `PRIMARY` unless it exists to supplement another Work. Then it has another form and a `WorkRelation` to its
parent: `TRAILER` with `TRAILER_FOR`, `REACTION` with `REACTION_TO`, `EXCERPT` or `SOCIAL_CLIP` with `CLIP_OF`, else
`BONUS_FOR` (§4.13). The form says what the Work is, the relation which primary. A form is admitted only for a
fundamentally different relation to the primary: short or full is not a form (runtime), live or recorded is not
(`StreamMode`), kid-friendly is not (audience). The form enters `work_hash` and does not change after canonicalisation
(§8.2).

### 4.3 `VariantKind`

**Inclusion:** the variant changes something detectable in the artefact (runtime, narrative, scene order, mix, visual
treatment), is a distinct entry of a major database or comes from a recognised editorial or restoration process, and
makes a new Work (§3.4).

`THEATRICAL`: the theatrical cut when a director's cut also exists. Without one, use `None` (A2). `FANEDIT`: the
foundation catch-all of fan restructurings. Downstream packages can subdivide it. `TV_TO_MOVIE`, `MOVIE_TO_TV`: cross
the `MediaType` boundary, so the result is a new Work (A4), linked by `ADAPTED_FROM` or `FANEDIT_OF`. `PRESERVATION`:
rebuilds content from degraded or lost material, and can stay incomplete. It is not `REMASTERED`. `REMASTERED`: a new
mastering from existing elements. `UPSCALED`: no new source elements, computation only. `COMPILATION`: a derived Work
from the content of other Works (a "best of" Work, an anthology). A repackaged single Release is `ReleasePackaging`.

**Rejected:** `STANDARD` and `ORIGINAL` (absence, A2). `DELUXE`, `REISSUE`, `REGIONAL`, `BOOTLEG` (packaging, §4.4).
`FANFIX`, `FANMIX` (too narrow). `BONUS_TRACKS` (a property of deluxe packaging).

### 4.4 `ReleasePackaging`

Description family: `release_hash` does not read it, because one product can have another label in another catalogue.
`None` is the unmarked default. `DELUXE` is bonus material added to a standard edition, `REISSUE` a later pressing,
`REGIONAL` a region-specific edition, `BOOTLEG` an unofficial pressing of a real performance (the performance is the
Work), `BOX_SET` a container of several Releases and `PROMO` not for sale.

### 4.5 `EntityKind` and `OrganisationKind`

An `EntityKind` is admitted when it needs another schema (A1): a `PERSON` has birth and death years, a `GROUP`
memberships, an `ORGANISATION` an `org_kind`. A musician and a director are both `PERSON`: their contributions are
`RelationRole` credits. `org_kind` separates legal entities of one schema by their role. The validator rejects
`org_kind` on another kind and warns on an `ORGANISATION` without one: a contradiction is wrong, a value not yet known
is incomplete, and incomplete records must survive ingestion. `NETWORK` is an umbrella brand of several broadcasters.

A `SERIES` is an Entity, not a Work (A3): a franchise, a book series, a podcast show. It has metadata and is not played
or read itself. A Work names its series in `series_title`, and an Entity links to a larger one by
`part_of`. A `DEVICE` (smart speaker, cast target, set-top box, console) is a
delivery channel and not a Work. The content is still a Work. A receiver also has a `Work` to invoke (§5.6).

### 4.6 `RelationRole`

The type of the Entity to Work edge (`Credit.relation_role`). A role is admitted when consumers route on it as a
distinct contribution and no other value covers it. `CREATOR` is the generic fallback: a creator of unspecified kind,
not an absence (A2). `PRODUCER` is the music producer. A film producer is `CREATOR` with a `role` note. A `CONDUCTOR` is
not the composer, an `ARRANGER` re-orchestrates, a `DJ` selects and mixes a continuous set, a `CURATOR` selects the
parts of a playlist or anthology.

### 4.7 `CreditSection`

Admitted by A8: people treat billed principals, guests and back-of-house staff as three kinds of credit, and no role and
kind separate them. `PRINCIPAL` is band members, main cast, core authors. `GUEST` is featured artists, session
musicians, cameos. `STAFF` is producers, engineers, editors, cover artists, publishers, distributors. A section is
editorial billing, never identity.

### 4.8 `MembershipKind` and `TemporalState`

The two facets are orthogonal (A5). `TOURING` is a live member only, `SESSION` a session or guest contributor. A current
touring member is `TOURING` with `ACTIVE` and `date_to=None`. The last guitarist of a defunct band is `MEMBER` with
`INACTIVE_GROUP` and `date_to=None`. `ENDED` can have a known or unknown `date_to`. A musician can have several records
for one band. `SESSION` is at the roster level. A guest on one recording is `CreditSection.GUEST`.

### 4.9 `ReleaseStatus`

Description family: it accumulates, is corrected as sources report, is in no hash, and `merge` keeps the highest (§6.6).
Each value is a distinct catalogue state that a consumer routes on (A8). `ANNOUNCED` can have an unknown date,
`IN_PRODUCTION` is under way. `WITHDRAWN` was released and then pulled, `CANCELLED` never shipped. `RUMOURED` is
rejected (A1): a rumoured work has no verifiable record, so it is not a Work.

### 4.10 `StreamMode`

`ON_DEMAND` is finite and seekable (default), `LIVE` a real-time broadcast that can become on demand, `CONTINUOUS`
without a defined end. A radio station stream is always `CONTINUOUS`. A downloaded track is `ON_DEMAND`. The Work does
not change (A3).

### 4.11 `PlaybackType`

The mapping from `MediaType` is in §4.1. `PAGED` advances on user action without a playback clock (books, comics, photo
books, slideshows). `INTERACTIVE` is input driven. `PLAYLIST` and the sentinels are `UNKNOWN`. A request verb is a hint,
not a gate. An explicit `playback_type` of the caller is honoured. Without one, the resolver uses
`infer_playback_type(media_type)`. No `Work` or `Release` field stores it (A6, A7).

### 4.12 `ProgrammeFormat`

Structural format, apart from genre (T1): `Work.programme_format` and the `Signals.programme_format` hint, which
`Work.from_signals` maps. Routing family: not in `work_hash`, `release_hash` or `compare_signals`, so two records that
differ only in it are one Work. A concert film in cinemas is `MOVIE` with `CONCERT`, a stand-up special `MOVIE` or
`EPISODIC_SERIES` with `STAND_UP`, a documentary film `MOVIE` and a documentary series `EPISODIC_SERIES` with
`DOCUMENTARY`.

### 4.13 `WorkRelationKind` and `ReleaseRelationKind`

Each value passes A9: an edge to another Work or Release that consumers traverse on its own.

`COVERS`, `SAMPLES`, `REMIX_OF`, `MIX_OF`, `LIVE_VERSION` connect recordings. `MIX_OF` is the DJ set that sequences a
source Work. `SEQUEL_TO`, `PREQUEL_TO`, `ADAPTED_FROM`, `DERIVED_FROM` connect distinct narrative or cross-channel
Works. `DERIVED_FROM` is the generic catch-all, for reissues and remasters. `SOUNDTRACK_FOR`, `DLC_FOR`, `EXPANSION_OF`,
`FANEDIT_OF` connect a supplement or derivative to its primary. `BONUS_FOR` is the generic supplement edge.
`TRAILER_FOR`, `REACTION_TO` and `CLIP_OF` stand beside it because consumers query them apart (A9(b)). `PART_OF` is an
ad-hoc thematic group that is not a series (use `series_title` and a `SERIES` Entity) and not a tracklist (use
`Appearance`), by A9(a). `EPISODE_OF` and `CHANNEL` do not exist (A9(a), T9).

Relations are in no hash (A6). `SUPERSEDES` says that a release replaces an older one, which can be hidden.
`REMASTER_OF` and `REISSUE_OF` relate to a source that stays valid. `PORT_OF` is a platform port and `MIRROR_OF` another
stream of one broadcast (§7.1). The set is small because the format fields and `release_hash` encode most differences.

### 4.14 `content_genres`

Genre is what the experience is like (T1), so it is barred from `MediaType`. Routing family, in no hash. A provider can
declare `genre_filter`. The vocabulary is an open list of strings, and a consumer can use any string. The constants of
`mediavocab/taxonomy/genre.py` are the canonical spellings, so that providers agree. The constant is `GENRE_` and the
value in capitals. The list is flat: a sub-genre stands beside its parent.

### 4.15 `PictureFormat`

See §3.11. Excluded from `work_hash`, `release_hash` and `compare_signals`. `SILENT` and `BLACK_AND_WHITE` can also be
`audio_present=False` and `color=False` on a Release (T6). This enum is the view that travels on `Signals` and that
classifiers give. `Work.from_signals` maps it.

### 4.16 `Structure`

The mapping from `MediaType` is in §4.1, and is exhaustive over each concrete type. Sentinels are `UNKNOWN`. It is never
stored (A6, A7). A classifier can override the default.

## 5. Models

The six models and the references that link them. No other model exists: §5.5 and §5.6 apply the six. A model refuses a
field name that it does not know. The [fields in the code](models.md#fields-in-the-code), with types, defaults and
required fields, and the well-known ID keys are lists that a script writes.

### 5.1 References

`Entity` has a light pointer, `EntityRef`. A pointer to a `Work` or `Release` is a `Work` or `Release` with identity
fields only (`title`, `media_type`, `external_ids`). In a `WorkRelation.target`, do not fill the target's `relations`,
`tracklist` or `credits`, so that the wire format stays bounded. A `Work` reference resolves when `external_ids` holds a
well-known key, or when title, media type and year are enough for the consumer. A `Release` reference resolves with a
release-level key, or with the parent Work's identity and format or region. `Work.relations` and `Release.relations`
hold relations, and `credits` holds Entity to Work edges. An external relation table uses `(work_hash, kind)` or
`(release_hash, kind)`. `EntityRef.localized_names` holds `(name, ISO 639-1)` pairs, description only: the same name in
another script is not another entity. `LocalizedTitle.language` is a lowercase ISO 639-1 code that the model does not
check.

### 5.2 People and groups

`birth_year` and `death_year` are for a `PERSON` only. `org_kind` is for an `ORGANISATION` only (§4.5). `memberships`
lists the members of a `GROUP` over time, or the parts of a `SERIES`. A `Membership` with `ACTIVE` has `date_to=None`.
`date_to` is not before `date_from`. A date is a year ("1986") or an ISO date ("1986-03-01"). Membership `roles` are
lowercase free text. The order of `credits` is the editorial order: `credits[0]` is billed first. A merge keeps the
order of first sight. `Credit.role` is the raw source string. `relation_role` is the typed value for routing. Without a
raw role, set `role` to `relation_role.value`. A role not yet mapped is `None`. A normaliser sets it later, to `OTHER`
when no value fits. A validator warns, and does not reject, on `role` without `relation_role` and on a visible
disagreement between the two.

### 5.3 Works

`Appearance` places a Work in a container: `position` is the track, chapter or episode number, `disc` the disc, `offset`
the start in seconds (continuous mixes), `title_override` a new title on this release, `length_override` a length in
seconds (`None`: use `work.runtime`), `attributed_to` the band of a track on a split release.

| Work field | Rule |
| :--- | :--- |
| `media_type` | Required. A sentinel raises (T8). |
| `year` | The original release or broadcast year. |
| `runtime` | Seconds. `None` means unknown. It means indeterminate for `BOOK`, `COMIC`, `GAME`, `INTERACTIVE_FICTION`, `TV`, `RADIO`, `PLAYLIST` and for a Work with a `CONTINUOUS` release. |
| `language` | The primary ISO 639-1 or 639-2 code, `""` when unknown or none. For a multi-lingual Work, the production-side primary. |
| `original_languages` | The ordered list of originals, empty for one language. |
| `country` | Where a film was produced, a book or record published or a station broadcasts from. `""` when unknown or several (co-productions). It is the one country field: `production_country`, `publication_country` and `broadcaster_country` raise and name it. |
| `season`, `episode`, `series_title` | The same for all episodic media. `series_title` repeats the name of the `SERIES` Entity. |
| `episode_orderings` | An ordering name to a number. |
| `edition` | Free text for the label that makes a cut unique ("Unrated"). |
| `source_format` | The capture or broadcast medium ("35mm", "DAB"). |
| `aka`, `localized_titles` | For discovery, not identity. |

**Work or Release.** `Work.variant_kind` (the type of restructuring) and `Work.edition` are in the hash.
`Release.packaging` (how the release ships) and `Release.edition` (a pressing label such as "Limited Red Vinyl") are
not. A difference in creative content (scenes, runtime, artistic choice) makes another Work. A difference only in
shipping (bonus disc, packaging, region) makes another Release of one Work.

**Series and episode.** A series, show, channel or collection Work has `episode = None` (usually `season = None`). An
episode, chapter or issue Work has `episode`, with or without `season`, and `series_title`. For `COMIC`, `episode` is
the issue and `season` the volume.

**Channels.** A `RADIO`, `TV` or `PODCAST` show Work has `episode = None` and `runtime = None`, with provider IDs in
`external_ids`. Stream URLs, feeds, mirrors, bitrates and transmitters are Releases of it. A programme is its own Work
with `episode`, linked by `series_title` or by a `Credit` to the station Entity with `DISTRIBUTOR`.

### 5.4 Releases

Each technical attribute is a Release field (T6) and never goes back into the Work. Chapters, accessibility tracks and
availability windows are assets of one manifestation, not Works (T2), and are not in `release_hash` (A6). A `Release`
has no title, year, runtime, language, country, credits or genres of its own: read them through `release.work`.

| Field or part | Rule |
| :--- | :--- |
| `Chapter` | A marker in seconds from the start (audiobook chapter, scene break), not a Work. `end=None` runs to the next chapter or the end. |
| `AccessibilityTrack` | `language` is ISO 639-1. `forced` and `sdh` are subtitle flags. `DUBBED` is a replacement audio track. A Work gets accessibility by its Releases. |
| `AvailabilityWindow` | `start` and `end` are the `IsoDate` type (§6.7): a date, or a datetime with offset. `None` is open on that side (A2). `end` is not before `start`. |
| `availability_windows` | They do not overlap, and only the last one can be open-ended. They are compared as moments. A clash that shows only in real time and not as written warns and keeps the windows. |
| `region_locked`, `regions_available` | `True` restricts to `regions_available` (alpha-2 codes). `False` is worldwide and needs an empty list. `None` is unknown. |
| `region` | The release market (ISO 3166-1 alpha-2). |
| `audio_language` | Identity: the dub defines the version. |
| `subtitle_languages` | Description. |
| `container` | The medium or format ("Blu-ray", "Vinyl", "EPUB", "Z-machine"). |
| `codec`, `bitrate`, `resolution` | The codec; for example "320kbps" or "lossless"; for example "1080p". |
| `platform` | The runtime target of a game. |
| `license` | §3.10. |
| `match_confidence` | 0.0 to 1.0. A resolver sets it, not data entry. |

A caller can give the wanted kinds of accessibility as `Signals.accessibility`, a routing hint that `signal_hash` and
`compare_signals` do not read and that `Work.from_signals` drops. `Work.tracklist` is the canonical order of one Work
(identity level). `Release.contents` is the set of Works in one box set, anthology or multi-cut disc (manifestation
level).

### 5.5 Scheduled broadcast

A scheduled airing adds no model: a `Schedule` or `Programme` model would be a seventh, which §1.4, A7 and A9 forbid.

A channel is a `Work` (`TV` or `RADIO`, T4) and its stream URLs are its `Release`s. A programme is a `Work`, the same
whether aired, streamed or pressed (A4). One airing is a `Release` of the programme Work with an
`AvailabilityWindow(start, end)`, the slot `[start, end)`. `Release.relations` links the airing to a Release of the
channel, or the programme Work has a `Credit` to the station Entity. A repeat or a live airing is `StreamMode.LIVE` (A3)
and a later window.

No method gives the programme on air: select the Release whose window holds the clock of the consumer. A refreshed
schedule replaces the affected Releases, which validate at construction.

### 5.6 Device as Work

A receiver-class device (radio, TV, console, sound machine, streaming receiver) can be invoked without a content query
("turn on the radio"). It has two records that share an `external_ids` key (`home_assistant_entity_id`, `sonos_udn`,
`chromecast_device_id` or `alexa_device_id`): an `Entity` of kind `DEVICE` for routing, and a `Work` to invoke, whose
`MediaType` is the medium it serves (`RADIO`, `TV`, `GAME`, `PROCEDURAL_AMBIENT`). A device is receiver-class when a
call without content gives a coherent media experience. Lights, locks, thermostats and plugs are not (`NOT_MEDIA`). For
"turn on the radio" a consumer finds the Works that match a known receiver in the household, returns the one, asks by
room or name for several, and falls back to a generic `RADIO` query for none. The player plays the current Release of
the device (A3).

### 5.7 Work or Release: decision guide

| Question | Answer |
| :--- | :--- |
| A film and its director's cut | different Works (§3.4), linked by `FANEDIT_OF` |
| A song on its album and on a compilation | one Work, two Appearances in two Releases |
| The main stream URL and the backup of one station | one Work, two Releases |
| An album and its remaster | different Works, linked by `DERIVED_FROM` |
| One pressing in Japan and in the US | one Work, two Releases (`region`, `packaging`) |
| A cover of a song | different Works, a `COVERS` relation can link them |

## 6. Operations

A hash digests exactly the identity fields (A6). `compare` diffs the identity fields, and absence is never a conflict
(A2). `merge` unions the description fields and holds identity constant (A7): a different identity is another record.
The primitives of §6.1 make provider spellings collapse before the digest.

<!-- table: constants -->
- Thresholds: `TITLE_MIN` = 0.92, `ARTIST_MIN` = 0.9, `YEAR_WINDOW` = 1, `QUANTUM_SKIP` = -1.
- Versions: `SPEC_VERSION` = 2.0, `NORMALISE_TITLE_VERSION` = 3.
- Fields that `compare` reads: `title`, `year`, `media_type`, `runtime`, `country`, `language`, `season`, `episode`,
  `series_title`, `variant_kind`, `edition`, `source_format`, `content_form`.
- Release fields of `release_hash`, in order: `region`, `container`, `codec`, `bitrate`, `platform`, `resolution`,
  `audio_language`.
- `release_status` in `merge`, highest first: `RELEASED`, `WITHDRAWN`, `ANNOUNCED`, `IN_PRODUCTION`, `CANCELLED`,
  `UNKNOWN`.
<!-- /table -->

### 6.1 Normalisation primitives

All are pure and deterministic, with no input or output.

| Function | Result |
| :--- | :--- |
| `strip_diacritics(text)` | NFKD, combining marks dropped: "café" gives "cafe". |
| `normalize(text)` | the pipeline below, for fuzzy comparison |
| `fuzzy_ratio(a, b)` | `SequenceMatcher` ratio of the normalised texts, 0.0 to 1.0, the same in both orders |
| `best_match(query, candidates)` | the best candidate and its score |
| `title_words(text)` | words without common stopwords and articles |
| `normalise_title(s)` | `normalize`; empty gives empty |
| `normalise_edition(s)` | no case, marks, spaces or punctuation; text in brackets, a dot between digits and "+" after a digit stay ("Director's Cut" gives "directorscut"). For `edition` and `source_format`, in the hashes and comparisons. |
| `normalise_format(s)` | lowercase letters and digits only ("Blu-ray" gives "bluray", "H.265" gives "h265") |
| `normalise_codec(s)` | `normalise_format`, then one name for each codec: "HEVC" gives "h265", "audio/mpeg" gives "mp3" |
| `normalise_container(s)` | `normalise_format`, then one name for each container: ".m3u8" gives "hls" |
| `normalise_country(s)` | ISO 3166-1 alpha-2 uppercase; empty gives empty; unknown raises `ValueError` |
| `normalise_language(s)` | ISO 639-1 lowercase; empty gives empty; unknown raises `ValueError` |

`normalize` does these steps:

1. NFKD decomposition.
2. Lowercase, strip the surrounding space.
3. Remove featured-artist credits (`feat`, `ft`, `featuring`) to the next closing bracket or the end. After an opening
   bracket the word is always a credit. Elsewhere it is a credit only if all of these hold:
   - Other text comes before it.
   - The character before it, without marks, is not a Latin letter or digit.
   - For "ft", "ft." and "feat" without a dot, the word before is not at, from, of, near, the, a or little.
   - For "ft" and "ft.", the next word is no fort, or what comes before is neither a comma nor one of an, around, for,
     in, into, on, outside, to or via.
   - "ft" after a number is never a credit (a length).
   - "ft." after a number is a credit only if the number has one digit or is a year, a word comes before the number that
     is not a, an, at, ft, from, little, near, of or the, and no word of a length follows.
4. Remove parenthetical and bracketed suffixes.
5. Drop the combining marks of Latin, Greek, Cyrillic, Arabic and Hebrew. Keep the marks that follow a letter of another
   script.
6. Collapse other non-word characters to spaces.
7. Strip and collapse the space.

If steps 3 to 7 give nothing, the output is steps 5 to 7 without step 4, and then also without step 3. If they give only
numbers for a text that starts with a bracket, brackets that hold only quality tags (1080p, HD, BluRay and the like) are
removed; if the text still starts with a bracket, the output is steps 5 to 7 without step 4. A title of signs only gives
the text of step 2 without variation selectors, with its space collapsed.

### 6.2 Runtime quantum table

`work_hash` rounds `runtime` to the quantum of the media type (§4.1) before the digest. Two durations that round to one
multiple give one digest. Two close durations on two sides of a boundary give two, so a hash does not say that two
records are one work: `compare` decides. A quantum of `0` includes the runtime to the second, `N > 0` rounds to the
nearest N seconds, and `QUANTUM_SKIP` excludes it (a playlist's runtime is the sum of a mutable tracklist).

### 6.3 `work_hash`

A lowercase hex SHA-256 of 64 characters over these inputs, in order, joined by `\x1f`: `normalise_title(title)`,
`media_type.value` (raises for a sentinel), `content_form.value` (default `PRIMARY`), year,
`country`, `language` (both read as below), the rounded runtime (empty for `QUANTUM_SKIP`), season,
episode, `normalise_title(series_title)`, `variant_kind.value`, `normalise_edition(edition)`,
`normalise_edition(source_format)`, and, for `MUSIC` with an artist only, `normalise_title(artist)`.

The hash is a fingerprint of what a record says, **not an ID**: it changes when the record learns a field. Do not use it
as a stored key.

The artist is the one of `signals_from`: the names of the director, performer, author, host or creator credits (by
`relation_role`), the first of these roles that the Work has, else `extra["signals_meta"]["artist"]`. The order of the
names has no effect. Two songs with one title by two artists differ.

Excluded: `content_genres`, `programme_format`, `picture_format`, other credits, `aka`, `localized_titles`,
`original_languages`, `episode_orderings`, `tracklist`, `relations`, `external_ids`, `extra`, `release_status`.

Every hash and `compare` read language and country alike. A known language code (two or three letters) or English name
is the ISO 639-1 code, else the value in lower case. A known alpha-2 or alpha-3 code or English name of a current
country, an everyday spelling in `COUNTRY_KEYS` ("UK", "Holland", "St. Lucia") or one of a closed list of own names
("Deutschland", "España", "日本") is the alpha-2 code, else the value in upper case (such as "USSR"). `Work` and `Signals`
keep "England" as `GB`, so only a release `region` "England" stays in upper case.

`content_form` is in by A8. `country_slot(w)` is `w.country`. `series_title` is in because two shows can share season,
episode and title ("Pilot").

**Stability.** The inputs and `normalise_title` are frozen for a major version line. `NORMALISE_TITLE_VERSION` pins the
pipeline, and is 3. A semantic change of `normalise_title` increments it and needs a major version. The function keeps
its name across majors.

### 6.4 `release_hash`

A lowercase hex SHA-256 of 64 characters over `work_hash(r.work)` (always computed, so the Work has a concrete type) and
then the release fields, joined by `\x1f`: `region` and `audio_language` (read as `country` and `language` in §6.3),
`container` (`normalise_container`), `codec` (`normalise_codec`), and `bitrate`, `platform` and `resolution`
(`normalise_format`), in the order of the constants table.

Excluded: `packaging`, `edition`, `uri`, `image`, `license`, `region_locked`, `regions_available`,
`availability_windows`, `release_date`, `release_status`, `chapters`, `accessibility`, `contents`, `label`,
`distributor`, `frame_rate`, `aspect_ratio`, `color`, `audio_present`, `picture_format`, `hdr`, `audio_channels`,
`sample_rate`, `subtitle_languages`, `match_confidence`, `external_ids`, `extra`. A Release gets tracks, markers and
windows over its life, and none changes its identity. The input list is frozen for a major version line.

### 6.5 `compare` and `score`

`compare(a, b)` gives the fields that disagree, as `Conflict(field, ours, theirs)`. It reads the fields of the constants
table, only when both sides have a value. It does not read `aka`, `localized_titles`, `content_genres`,
`programme_format`, `picture_format`, `credits`, `tracklist`, `relations`, `external_ids`, `extra`, `release_status` or
`episode_orderings`. An empty list is no contradiction, and can still be a weak match.

`score(query, candidate)` is 0.0 to 1.0. The title ratio drives it: the main title of each work against each title of
the other, `aka` and `localized_titles` included. A title with another sequel number has a ratio of zero, and no other
title counts when the two main titles are two numbers of one title and both have a number: "Rocky 2" and "Rocky 3".

- Each of these halves the score: a year beyond `YEAR_WINDOW`, another `media_type`, another `content_form`, and, when
  both sides give one, another country or language.
- For episodic media, another `series_title` halves, and season or episode halve again.
- Bonuses add, capped at 1.0: `variant_kind` agreement +0.02, each shared genre +0.01, `programme_format` agreement
  +0.02.

Two values agree as this table says. A value that one side lacks never disagrees.

| Field | Two values agree when |
| :--- | :--- |
| `title`, `series_title` | the fuzzy or token-sort ratio is `TITLE_MIN` or more, the sequel numbers are equal and no rule below refuses |
| `artist` (`Signals`) | each name of one side is a name of the other, or the fuzzy ratio is `ARTIST_MIN` or more |
| `year` | they differ by `YEAR_WINDOW` at most; always between two books, which have one year per edition |
| `runtime`, film | they differ by 10 % of the longer at most |
| `runtime`, no medium on either side | they differ by 5 s at most |
| `runtime`, series or playlist | always |
| `runtime`, other media | they differ by the quantum of §4.1 at most |
| `edition`, `source_format` | equal when case, accents, spaces and punctuation are ignored; a dot between digits and a "+" after a digit count |
| `fanedit_subtype` | equal when case is ignored |

**Sequel numbers.** A sequel number is a number at the end of a title, Arabic (1 to 999) or Roman (up to XXXIX, or C).

| Rule | Example |
| :--- | :--- |
| Titles equal apart from one number at the same place differ. | "Rocky III", "Rocky IV" differ |
| Titles equal apart from one number, in digits and in Roman up to XXXIX, after the first word agree. | "Rocky II: Redemption", "Rocky 2: Redemption" agree |
| An ordinal next to a word such as "part" is a number. | "Rocky Part 2nd", "Rocky Part 3rd" differ |
| An English ordinal in digits is a number wherever it stands. | "Friday the 13th", "Friday the 14th" differ |
| No number is the same as 1 only after a word such as "part". | "Rocky Part 1", "Rocky" agree |
| For a bare 1 the title ratio decides. | "Halloween 1", "Halloween" differ |
| One Roman letter counts only when the rest of the titles is equal. | "Rocky V", "Rocky X" differ |
| A number on one side only is a conflict only when the other title is the rest of the numbered one. | "Rocky 2", "Rocky" differ |
| One to ten are numbers after "part", "volume", "chapter", "book" or "season" (en, da, pt, es, fr, de, it). | "Dune Part Two", "Dune Part 2" agree |
| Titles equal without spaces and signs agree. | "Spider-Man", "Spiderman" agree |
| Titles equal apart from a different year at the end differ. | "Summer Gala 2019", "Summer Gala 2020" differ |

A year, a number with a leading zero and a number in brackets are no sequel numbers. Apart from the last row, the title
ratio alone reads them.

**Volumes and parts.** Titles that both end in a number after a word for a volume ("volume", "vol.", "v.", "tome",
"band", "nº", "#"), or both after a word for a part ("part", "pt."), agree only when the numbers are equal and what
stands before agrees. Here 0 and a leading zero count, and so does the word with its number in brackets when no later
bracket holds a digit: "(Vol 02)" is "Vol. 2", "(Part One)" is "Part 1". In brackets the number is digits, a Roman
number, "zero", a number word or an ordinal word ("(Part Second)"). "(Book 2)", "(Vol 2.5)", "(Vol. 1-3)" and
"(Volume 2 of 5)" are not read. A part and a volume are not one.

**Brackets.** A bracket that holds only a year or only a country is read when both titles, or both series titles,
have one. Two years more than `YEAR_WINDOW` apart are a conflict, with two exceptions. They are no difference in a
title when the medium of the pair is BOOK, because each edition of a book has its own year. They are no difference in
a title when the `year` fields of the two records agree, or when the `year` of one record agrees with the bracket of
the other. Two countries that differ are a conflict for series titles, and for titles only when both records are of a
series kind (`Structure.EPISODIC`): elsewhere a country is the region of a release. A country is one of the codes US,
USA, UK, GB, AU, NZ and CA, in capitals, or the name in full of any other country. "U.S.", "U.S.A." and "U.K." are
read too. "Reunion" is not read, because it is an episode word far more often than the island. No other title joins
two titles that conflict. No hash and no key reads the rule.

**Parts behind a guest credit.** `normalize` drops a guest credit ("feat.", "ft.", "featuring") with the text behind
it. When both titles end in a part or a volume behind such a credit, two numbers are two titles: "Song feat. X Part 1"
and "Song feat. X Part 2". Brackets and tails with no number can follow. `work_hash` reads the normalised title, so it
is one for the two parts. A chapter or a bare number behind a credit is not read.

**Subtitles.** For a book, a subtitle on one side only disagrees, unless `compare_signals` has year and artist on both
sides and they agree. Music, films and series have no subtitle rule: the title ratio and the sequel numbers decide, and
for music also the live and remix marks. A tail that names a release or binding ("A Novel", "EP", "TB") is no subtitle,
and a tail that is no subtitle ("Educated: A Memoir") is left to the title ratio. `score` and `match_quality` do not
know the subtitle rule.

**Artists.** The field can list several names (`,`, `;`, `&`, `+`, "and", "feat.").

- A name that is only a part of another name is another artist.
- A title of a person ("Dr", "Sir") and letters after a name ("CBE") do not count.
- Forms of one name agree: a "!" between two letters and an "i" ("P!nk", "Pink"); two names that differ in spaces and
  signs only, if each word has two letters or more ("AC/DC" and "ACDC", not "May-a" and "Maya"); and "Family, Given" and
  "Given Family", word for word. An initial is not a form of a given name.
- `compare_signals` alone reads initials: two names with the same number of given names and the same family name agree
  when each initial is the first letter of the given name at its place, and either both give the same first name in full
  or one of them gives two or more initials and no name ("J. R. R. Tolkien", "John Ronald Reuel Tolkien"). One single
  initial is not enough ("M. Jackson"), and letters without dots or spaces are one name ("JRR"). `merge`, credits,
  external IDs and hashes do not read initials.
- "Various Artists", "Various Artist", "Various", "VA" and "V.A." name no artist and agree with each other only. "V & A"
  is a name.
- Two names with no script in common cannot be compared: they agree only when a year or runtime agrees.

**One spelling.** In main titles only, not in `aka`, these are one spelling: "&" and "and"; "A Novel" after a book
title; an English number word up to ninety-nine and its digits, in a title of two or more words. A main title as given
also agrees with the same text in `aka`.

- For an episode, a word such as "Episode" or "Chapter" with the episode number in front is dropped when ":", "." or a
  dash follows, or a quoted title ("Episode 3: Pilot" is "Pilot"; "Ep 3 Pilot" stays). A number without the word stays
  ("3. Pilot").
- For an episode, "(1)", ", Part I" and "(Part One)" at the end are one spelling.
- For music, a "live" or "remix" mark in a trailing bracket or " - " tail of one title only is a title conflict, unless
  the `edition` of the other record says the same. No other title removes it. "live" after "I", "we", "they", "to" or
  "long" is part of a phrase, as in "(Where We Live)". "I" after a word such as "part", "disc" or "act" is a number,
  so "(Part I Live)" is a live mark; with "the", "every" or "this" before that word it is not. Only the last 8 brackets
  and tails of a title are read for a mark, and only the first 8 subtitle marks of a book title.

**Other titles.** `Signals.aka` holds them. In `compare_signals` the title agrees when a main title of one side agrees
with any title of the other, by the same rules. Two other titles are never compared. An other title with no letter or
digit, or of one Latin letter, does not count (also in `score`): "V" does not agree with an other title "V". When the
two main titles are two numbers of one title, no other title joins them and `match_quality` gives 0. Else its title part
takes an equal title, or the best ratio over `title` and the first five of `aka` on each side, so the order of `aka`
counts. `signals_from(work)` fills `aka` from `Work.aka` and `Work.localized_titles`. No hash reads `aka`.

**Series.** `Signals.series_title` is the series of an episode. `compare_signals` reports `series_title` when both
sides give it and the two do not agree by the `series_title` rule of the table above, and `match_quality` halves. A
series on one side only is no conflict. `signal_hash` does not read it. A dump without it has no `series_title` key.

**Candidate keys.** `match_keys(record)` gives a key per known title of a `Work` or `Signals`: the medium and the
normalised title without a leading English article ("the", "a", "an"). A shared key names a candidate and
`compare_signals` decides. A record without a medium shares no key with one that has it: search each medium, or fill it
first.

The runtime tolerance of `compare` is not the rounding of `work_hash`: films of 5400 s and 6000 s agree and have two
hashes.

### 6.6 `merge` and `merge_releases`

`MergeStrategy` has `provider_priority` (empty), `title_strategy` ("longest") and `edition_strategy` ("first"). The
strategies of `title_strategy` and `edition_strategy` are "first", "longest" and "newest".

`merge`, `merge_all` and `merge_releases` take `providers`, one name for each record in the same order. A length that
differs raises `ValueError`. The merge then takes the records in the order of `provider_priority`, with a stable sort:
a name that the list does not hold comes after the named ones and keeps its place among them. The rules below read the
records in that order, so "first" means the preferred source. Names compare exactly, and case and spaces count.
`title_strategy` stays "longest", so in `merge` and `merge_all` the preferred title wins only with
`title_strategy="first"`. `merge_releases` takes the title of the preferred work.

With `strict=True` the merge raises for the same records as without a priority, and the error names its values in the
order of the caller. A priority changes single values only: the lists are those of the merge without a priority, and
`aka` keeps the title that the preferred one replaces. The one exception is in `merge_releases`: `region_locked` and
`regions_available` are one value, taken in the priority order, so a preferred `region_locked=False` drops the regions
of the other releases. With `strict=False` the whole merge takes the priority order, so
the lists of a record that differs from the preferred one are left out. A `provider_priority` without `providers` has no
effect and logs one warning. An empty list changes nothing.
`merge(*works, strategy=None, strict=True)`:

1. Each input is compared with the result so far by `compare`, and two artists (§6.3) of a piece of music that share no
   name and no external ID are a conflict too. A form of a name (§6.5) is the same name, except where both Works have
   artist credits and external IDs of one kind differ: those are two artists. They share an ID when both hold a filled
   ID of one kind and no such ID differs. A value on one side only is no conflict. Main titles that differ are no
   conflict when nothing else differs, they carry no other live or remix mark and one is a known title of the other; the
   loser goes into `aka`. A conflict raises `IdentityConflict(field, values, fields)`. `strict=False` keeps the first
   value and logs one warning for each different conflict.
2. `title` and `edition` use the tie-breaker of the strategy, without the spaces at their ends. "longest" takes the
   second value only when it is longer. Without a `strategy`, `DEFAULT_STRATEGY` applies and a
   conflict keeps the first value. A strategy that the caller gives is followed on a conflict too, so a second merge of
   one record can change the result. Other scalar fields keep the first value. `""` and `None` are no opinion. An
   unstated `release_status`, `match_confidence` or `stream_mode` is no opinion. A record states a field when its
   constructor or an assignment gives it; after a dump and load, each dumped field is stated.
3. Lists are joined, first record first, only when the step has no conflict. An item is added when the first list has no
   equal one:
   - `aka`, `content_genres`, `original_languages`: the string
   - `localized_titles`: language and normalised title
   - `credits`: person and role. A person is equal by external ID, two IDs of one kind are two persons, and without an
     ID by name without case. A form of a name (§6.5) makes one person only when neither credit has an ID. An exact name
     joins its own credit before a form of it does: "Lina" and "Li Na" stay two credits when one record has both and the
     other has one of them. "Pink" with an ID and "P!nk" without one stay two credits, so the `work_hash` of the result
     is not that of "Pink". A role is equal by `relation_role`, or by the role text when one side has none. An ID that
     only the second credit has is taken.
   - `tracklist`: the work by `compare`. Two lists join only when each filled (disc, position) in both holds the same
     works, and a join of two filled lists is sorted by it.
   - `relations`: the kind and `compare` of the targets

   A credit or a track that is not added can hold something that the first list does not say. For each list the merge
   then logs one warning for each kind of loss (role texts, notes, names, slots, titles), in strict mode too. The
   warning names a single loss, else it gives the count and the first three. The kinds are:
   - a credit: a role text or a note that no credit of that person and role holds, or a name (`localized_names`
     included) that no credit of that person holds. Case, spaces, the encoding of an accent and a form of a name (§6.5)
     are no difference.
   - a track: its title (`title_override`, else the title of the work) or its (disc, position). A title is not dropped
     when the track that stays holds it in `title_override`, or in the title, `aka` or `localized_titles` of its work.
     One work is one track, so a second slot of it is not added. A dropped slot is named with its title. Case, spaces
     and the encoding of an accent are no difference in a title.

   A loss of `relation_role`, of the `kind` of the entity, of `section`, `offset`, `length_override`, `is_bonus`,
   `attributed_to`, or of another field of the work of a dropped track, gives no warning.
4. `extra` and `external_ids` are unioned by key; on a collision the first writer wins. Two filled IDs of one kind that
   differ are logged as a warning, in strict mode also: the record holds one ID of each kind.
5. Of two stated `release_status` values the higher rank wins (constants table).

`merge_releases(*releases, strategy=DEFAULT_STRATEGY, strict=True)` has the same contract. The `work` of the first
release stays; with a priority it holds the single values of the preferred work and the lists of the first. Identity is the work and `region`, `container`, `codec`, `bitrate`, `platform`, `resolution` and
`audio_language`, each as `release_hash` reads it. Joined lists and keys: `subtitle_languages` and `regions_available`
(the string), `chapters` (offset, sorted by it), `accessibility` (kind, language, sdh, forced), `contents` (as
`tracklist`), `relations` (kind and identity of both releases). An availability window is added when the list stays
valid (§5.4). `region_locked=False` and regions are never joined into one release.

A caller that cannot rule out identity conflicts MUST call `compare` before `merge`. `merge` commits, it does not diff.

### 6.7 ISO helpers

`IsoDate` carries `release_date` and window `start` and `end`. It is a string, not a `datetime`: sources give partial
dates ("2025", "2025-09"), and the string is the stable form for cross-source matching. The validator checks that it
parses (date, year-month, year or datetime with offset) and never rewrites it. Empty and `None` are admitted (A2).
`iso_compare(a, b)` orders two strings by meaning (a year is its first day).

`validate_language(code)` takes an ISO 639-1 or 639-2 code and gives the 639-1 code in lowercase, or the 639-2 code of a
language that has none ("ast", "grc", "mul", "und", "zxx"), the range "qaa" to "qtz" for local use included. `validate_country(code)` gives ISO 3166-1 alpha-2 in
uppercase. Both raise `ValueError`. `normalize_language(v)` takes a name or a 2 or 3 letter code and gives ISO 639-1
("English", "eng" give "en"), `normalize_country(v)` a name or alpha-2 and gives alpha-2 ("United States" gives "US").

## 7. Identifiers and rights

### 7.1 `external_ids`

Each model carries `external_ids: Dict[str, str]` as its stored form. The well-known keys are constants of
`mediavocab.models.external_ids`. A provider key follows `<provider>_<entity>_id`. The spellings of the well-known keys
are frozen for a major line.

A fact with a typed field (such as `Release.bitrate`) goes there, not into `external_ids` (A7).
`mediavocab.models.ExternalIds` is an optional typed companion with ISBN-10 and -13 pairing and a first-writer-wins
`merge()`. The dictionary is the stored form, and `ExternalIds(...).to_dict()` builds it. `mediavocab.models.Stream`
derives playable `(platform, url, media_type)` triples from provider keys in `ExternalIds.extra` (`youtube_video_id` to
`youtube`). It is a view, not a stored record.

**Station mirrors.** A station publishes several stream URLs (DAB, web high and low bitrate, transmitter, backup). The
station is one Work (T4) and each URL a Release, separated by `codec`, `bitrate`, `container` or `region`. A
`ReleaseRelation(MIRROR_OF)` can link mirrors to a primary stream. A stream needs no sub-model: `Release` carries `uri`,
`codec`, `bitrate`, `container`, `region` and `stream_mode`.

### 7.2 License helpers

The predicates read the `license` string.

| Predicate | True for |
| :--- | :--- |
| `is_open` | CC0, each CC-BY variant (with NC, ND or SA too), GPL family, Apache, MIT, BSD, MPL, ISC, Unlicense, `public_domain`, `PDM` |
| `is_public_domain` | `public_domain`, `PDM`, `CC0-1.0` |
| `requires_attribution` | each license except `public_domain`, `PDM` and `CC0-1.0` |
| `allows_commercial` | an open license that is not an NC variant |
| `allows_derivatives` | an open license that is not an ND variant |
| `allows_share_alike` | an SA variant or copyleft (GPL family) |

For an unknown identifier each gives the most restrictive answer: all are false, and `requires_attribution` is true.
`mediavocab.models.License` is an optional typed companion: `License.from_spdx(spdx)`, or the read-only
`Release.license_model` (`None` for an empty license). The string is the only stored truth (A7).

## 8. Versioning and stability

- **`taxonomy/`**: stable from 1.0. Enum values are never removed. New values can arrive in a minor version. A rename is
  breaking.
- **`models/`**: stable from 1.0. Fields are removed only in a major version. Optional fields can arrive in a minor
  version. A type change is breaking.
- **`text/`**: signatures are stable from 1.0. Tolerance defaults can change in a minor version with a changelog note.
- **`genre.py`**: additive only. A changed string value is breaking.
- **`external_ids` keys**: additive only. A rename is breaking.

### 8.1 Field mutability after canonicalisation

Once a Work has a `work_hash`:

**Immutable** (a change is another Work, the inputs of §6.3): `title`, `media_type`, `content_form`, `year`, `runtime`
(except for `PLAYLIST`), `country`, `language`, `season`, `episode`, `series_title`, `variant_kind`, `edition`,
`source_format`, and for `MUSIC` the artist.

**Mutable** (more sources add, not conflict): `content_genres`, `programme_format`, `aka`, `localized_titles`,
`credits`, `tracklist`, `relations`, `original_languages`, `episode_orderings`, `external_ids`, `extra`,
`release_status`. For `MUSIC`, the credits that name the artist are identity.

The `tracklist` of a `PLAYLIST` is mutable: a reordered or edited playlist is the same one in its source (same playlist
ID), and the hash agrees.

### 8.2 Release mutability

The inputs of `release_hash` are immutable. Packaging, edition, format quality fields, windows, accessibility tracks,
chapters and `contents` are mutable. A different `contents` of a box set is refined metadata, not another Release.

### 8.3 The `extra` escape hatch

`extra` is a `Dict[str, Any]` for provider values that have no typed field yet.

1. Strings are the portable form. Other JSON-serialisable values are tolerated, but mediavocab never reads `extra`,
   except `signals_meta.artist` (§6.3), so they are inert.
2. Promotion is the goal: a key that two providers use, or that consumers branch on, is a candidate for a typed field in
   the next minor release.
3. No `extra` key is in `work_hash` or `release_hash`, except `signals_meta.artist`.
4. Prefix an ambiguous key with the provider (`url`, `image`, `source` collide).
5. A value that mediavocab ships behaviour around is a typed field. `ExternalIds.extra` holds ID keys, which
   `ExternalIds` reads.

## 9. Application patterns

mediavocab gives vocabulary and structure, and application logic is downstream. Patterns use the existing types and
fields, with no new schema. The guides are listed on the [start page](index.md).

---
[← Playback type: the derived player-surface axis](patterns/playback-type.md) · [Home](index.md) · [Stability policy →](stability.md)
