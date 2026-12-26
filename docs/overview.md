# Overview
<!-- agent-hint
covers: the modules of mediavocab, the design rules, the specification and the packages that depend on it
source: mediavocab/__init__.py, mediavocab/taxonomy/, mediavocab/models/, mediavocab/text/, mediavocab/helpers/, docs/mediavocab_spec.md
generated: no
verify: python -c 't=open("docs/overview.md", encoding="utf-8").read().split("\n-" + "->\n", 1)[1]; import enum, re, tomllib, mediavocab.taxonomy as x, mediavocab.models as m, mediavocab.text, mediavocab.helpers as h; d=tomllib.load(open("pyproject.toml", "rb"))["project"]["dependencies"]; assert re.findall(r"`([^`]*)`", re.search(r"The runtime dependencies are (.*?)\. The", t, re.S)[1]) == d, d; row=lambda n: set(re.findall(r"`(\w+)`", re.search(r"^\| `mediavocab\.%s` \| (.*)$" % n, t, re.M)[1])); E={k for k, e in vars(x).items() if isinstance(e, type) and issubclass(e, enum.Enum)}; assert E <= row("taxonomy"), E - row("taxonomy"); assert all(hasattr(m, k) for k in row("models")), row("models"); assert all(hasattr(h, k) for k in row("helpers"))'
see: quickstart.md, mediavocab_spec.md
-->

This page gives the modules of mediavocab, the design rules, and the packages that depend on it.

## What's in the box

The runtime dependencies are `pydantic>=2.12.0` and `ovos-spec-tools>=0.6.0a1`. The
modules in `taxonomy/` import only the standard library and each other. An
import of any subpackage loads the whole package, so it needs both
dependencies.

| Module | Contents |
|---|---|
| `mediavocab.taxonomy` | `MediaType` (+ `PIPELINE_SENTINELS`), `VariantKind`, `ReleasePackaging`, `EntityKind`, `OrganisationKind`, `RelationRole`, `CreditSection`, `MembershipKind`, `TemporalState`, `ReleaseStatus`, `StreamMode`, `WorkRelationKind`, `ReleaseRelationKind`, `ContentForm`, `ProgrammeFormat`, `AccessibilityKind`, `PlaybackType`, `PictureFormat`, `Structure`, plus `GENRE_*` string constants. |
| `mediavocab.models` | `Work`, `Release`, `Appearance`, `Chapter`, `AccessibilityTrack`, `AvailabilityWindow`, `LocalizedTitle`, `WorkRelation`, `ReleaseRelation`, `Entity`, `EntityRef`, `Membership`, `Credit`, `ExternalIds`, `License`, `Signals`. Pydantic v2. |
| `mediavocab.text` | Normalisation, fuzzy matching, work / release comparison and scoring, SHA-256 identity hashes (`work_hash` / `release_hash`), merge with `MergeStrategy` / `IdentityConflict`, title parser, content classifier, ISO 639 / 3166 / 8601 / ISBN helpers. |
| `mediavocab.helpers` | Classifier predicates (`is_not_media`, `is_device_entity`, `is_continuous_release`), credit lookups (`director`, `author`, `performers`, `filmography_of`, `episodes_of`), and release availability / rights predicates (`is_available`, `release_is_open`, `release_allows_commercial`). Non-normative. |
| `mediavocab.io` | `mediavocab.io.schema_org`: `work_to_schema_org` and `release_to_schema_org`, which give a schema.org JSON-LD dictionary. |

## Design highlights

- **A type earns its place by changing the schema (A1).** `SOUND_EFFECT`,
  `PROCEDURAL_AMBIENT`, `AUDIO_DRAMA`, `MUSIC_VIDEO`, etc. each catalogue
  against different external databases or with different runtime tolerances.
- **Devices are entities, not works (A3).** `EntityKind.DEVICE` represents
  physical playback endpoints. The Work is still a RADIO/MOVIE/MUSIC. The
  device is how the consumer routes playback. A receiver-class device
  also has a `Work` counterpart for *"turn on the radio"* invocation.
- **Pipeline sentinels never reach a canonical Work (T8).** `MediaType.GENERIC`,
  `NOT_MEDIA`, and `CONTROL` live on the resolver bag and are rejected at
  `Work` construction.
- **Each cut is its own Work (§3.4).** Theatrical, director's, extended,
  remaster, fanedit: restructurings of the canonical artefact each get a
  new Work linked by `WorkRelation`. `ReleasePackaging` (deluxe / reissue /
  box-set / bootleg) is independent: that's how an edition ships.
- **`PlaybackType` is derived from `MediaType` (A6).** `AUDIO` / `VIDEO` /
  `PAGED` / `INTERACTIVE` routes resolver dispatch by playback intent. Never
  persisted on Work or Release. Declare
  `playback_type: ClassVar[Set[PlaybackType]]` on each provider.
- **Genre is a free `List[str]`** with canonical spellings in
  `mediavocab.taxonomy.genre`. ASMR, ambient, anime, adult, etc. are genre
  tags applied across multiple media types: not types of their own (T1).
  Programme formats (documentary, concert, talk show) live in
  `ProgrammeFormat`, not in genres.

## The specification

The formal specification ([`mediavocab_spec.md`](mediavocab_spec.md), version
`SPEC_VERSION`) is the source of truth, and the code implements it. It gives the
rule behind each axis, enum value, model field and operation. When the code and
the specification disagree, the code has a defect.

## Workspace position

`mediavocab` sits at the bottom of the stack. These packages build on it:

```
                          mediavocab
                              ▲
        ┌───────────┬─────────┼─────────┬───────────┐
        │           │         │         │           │
      tutubo   pyfanedit   pymetal   pyo*…       py_bandcamp / nuvem-de-som
        ▲           ▲         ▲                       ▲
        └────────┬──┴─────────┴───────────────────────┘
                 │
              metadatarr  ◄── canonical resolver
                 ▲
                 │
           media-archivist  ◄── source-DB orchestrator + sidecars + CLI/server
```

- **mediavocab**: vocabulary + structural models (this package).
- **tutubo**, **pyfanedit**, **pymetal**, **py_bandcamp**, **nuvem_de_som**,
  **radiosoma**, **tunein**, **audiobooker**: API clients / scrapers. Each
  gives data for `mediavocab.Work` / `Release` / `Entity` records. pymetal has no
  mediavocab dependency: metadatarr converts its records.
- **metadatarr**: cross-source resolver framework. Its runtime dependencies
  include five of these scrapers: pyfanedit, pymetal, tutubo, py_bandcamp and
  nuvem_de_som. Its providers are in `metadatarr.resolve.providers`.
- **media-archivist**: local source-DB indexer / canonicalizer /
  CLI / web server. Consumes metadatarr's resolver.

---
[← Quickstart](quickstart.md) · [Home](index.md) · [Taxonomy reference →](taxonomy.md)
