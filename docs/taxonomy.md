# Taxonomy reference
<!-- agent-hint
covers: every enum value and genre constant
source: mediavocab/taxonomy/
generated: no
verify: python -c 't=open("docs/taxonomy.md", encoding="utf-8").read().split("\n-" + "->\n", 1)[1]; import enum, re, mediavocab.taxonomy as x; S=re.split(r"^## ", t, flags=re.M)[1:]; E=[e for e in vars(x).values() if isinstance(e, type) and issubclass(e, enum.Enum)]; sec=lambda n: [s for s in S if "`%s`" % n in s.split("\n")[0]]; bad=[(e.__name__, m) for e in E for m in e.__members__ if not any("`%s`" % m in s for s in sec(e.__name__))]; G={k[6:] for k in vars(x.genre) if k.startswith("GENRE_")}; g=set(re.findall(r"`([A-Z_0-9]+)`", " ".join(re.findall(r"^\| [A-Z].*? \| (.*) \|$", sec("genre.py")[0], re.M)))); known=G | {m for e in E for m in e.__members__} | {n for n in vars(x) if n.isupper()} | {"KNOWN_GENRES", "STANDARD"}; bad+=list(g ^ G) + list(set(re.findall(r"`([A-Z][A-Z_0-9]+)`", "".join(S))) - known); R=lambda n: {a: set(re.findall(r"`([A-Z_]+)`", b)) for a, b in re.findall(r"^\| `([A-Z]+)` \| (.*) \|$", sec(n)[0], re.M)}; bad+=[(k.name, p.name) for n, f in (("Structure", x.MEDIA_TYPE_TO_STRUCTURE), ("PlaybackType", x.MEDIA_TYPE_TO_PLAYBACK_TYPE)) for k, p in f.items() if k not in x.PIPELINE_SENTINELS and k.name not in R(n)[p.name]]; assert not bad, bad' && python -m pytest -q tests/taxonomy
see: models.md
-->

All enums inherit `(str, Enum)` so values compare equal to their string
representation: `MediaType.MOVIE == "movie"`. Safe to use in JSON, env
vars, and dict keys without conversion.

## `MediaType` (20 values: 17 concrete + 3 pipeline sentinels)

The top-level classification of a Work. Determines schema, external
databases, and comparison tolerances (A1).

| Value | Use for |
|---|---|
| `MOVIE` | Feature films (with `ProgrammeFormat.DOCUMENTARY` for feature documentaries) |
| `SHORT_FILM` | Festival-circuit short film (≤40 min). Disjoint databases per A1(b) |
| `EPISODIC_SERIES` | On-demand episodic video: anime, drama, sitcom, web series |
| `TV` | Live linear / IPTV broadcast channel (parallel to `RADIO`. Channel-as-Work) |
| `MUSIC` | Audio with music-pipeline identity (artist, ISRC, MusicBrainz) |
| `MUSIC_VIDEO` | Promotional / performance video for a musical work |
| `PODCAST` | Episodic non-music audio via RSS or podcast platforms |
| `AUDIOBOOK` | Complete narrated literary work, single narrator |
| `AUDIO_DRAMA` | Performed audio with cast, director, sound design |
| `RADIO` | Live linear audio broadcast channel |
| `BOOK` | Text-based written works |
| `COMIC` | Sequential art (singles, GNs, manga, manhwa, manhua, webcomics) |
| `GAME` | Video games (any platform) |
| `INTERACTIVE_FICTION` | Text-/voice-driven branching narrative (Inform, Twine, Alexa Skills) |
| `SOUND_EFFECT` | Short triggered audio clips (one-shots) |
| `PROCEDURAL_AMBIENT` | Generator-platform ambient audio (myNoise, Moodist, Noisli, Endel) |
| `PLAYLIST` | Cross-media-type curated collection (Spotify / YouTube playlist, M3U) |
| `GENERIC` | Pipeline sentinel: type unknown. Rejected at Work construction (T8) |
| `NOT_MEDIA` | Pipeline sentinel: definitely not a media request. Rejected on Work |
| `CONTROL` | Pipeline sentinel: playback-control verb. Rejected on Work |

`PIPELINE_SENTINELS = {GENERIC, NOT_MEDIA, CONTROL}` is exported as a
frozenset for membership checks.

## `VariantKind` (Work-only: §3.4)

Restructurings of the canonical artefact. Each cut is its own Work
linked by `WorkRelation`.

Cuts: `THEATRICAL`, `DIRECTORS`, `EXTENDED`, `FANEDIT`.
Cross-MediaType transformations: `TV_TO_MOVIE`, `MOVIE_TO_TV`.
Restoration: `PRESERVATION`, `COLORIZED`, `REMASTERED`, `UPSCALED`.
Derived aggregations: `COMPILATION`.
Catch-all: `OTHER`.

A canonical/default edition uses `variant_kind=None`: `STANDARD` is
intentionally absent (A2).

## `ReleasePackaging`: Release-level packaging (§3.5)

How a Release is packaged independently of the Works it carries.

`DELUXE`, `REISSUE`, `REGIONAL`, `BOOTLEG`, `BOX_SET`, `PROMO`, `OTHER`.

Description-family (A6). Excluded from `release_hash`.

## `ContentForm`: experiential kind (§3.3)

`PRIMARY` (default), `TRAILER`, `TEASER`, `EXCERPT`, `BEHIND_SCENES`,
`REACTION`, `SOCIAL_CLIP`, `SUPPLEMENT`, `OTHER`.

`SUPPLEMENT` holds commentary tracks, audio descriptions and lyric videos.

The one human-perception axis admitted to `work_hash` (A8b): a trailer
for *Inception* and the film *Inception* would otherwise collide on
`(title, year, media_type)`.

## `ProgrammeFormat`: structural format (§3.7)

`CONCERT`, `STAND_UP`, `TALK_SHOW`, `REALITY`, `NEWS`, `SPORTS`, `QUIZ`,
`DOCUMENTARY`, `OTHER`.

Routing axis on `Work.programme_format`. Excluded from `work_hash` (A6).

## `EntityKind` and `OrganisationKind`

`PERSON`, `GROUP`, `ORGANISATION`, `SERIES`, `DEVICE`, `OTHER`.

When `kind == ORGANISATION`, set `Entity.org_kind` to one of
`LABEL`, `PUBLISHER`, `STUDIO`, `BROADCASTER`, `NETWORK`, `DEVELOPER`,
`STREAMING_SERVICE`, `DISTRIBUTOR`, `OTHER`. An organisation with no
`org_kind` is valid and logs a warning. The validator rejects `org_kind` on
each other kind. `NETWORK` is an umbrella brand of several broadcasters.

`PERSON` entities may set `birth_year` / `death_year`. Rejected on other
kinds.

## `RelationRole`

Music: `PERFORMER`, `COMPOSER`, `LYRICIST`, `PRODUCER`, `FEATURING`,
`REMIXER`, `CONDUCTOR`, `ARRANGER`, `DJ`.
Film/TV: `DIRECTOR`, `SCREENWRITER`, `ACTOR`, `CINEMATOGRAPHER`, `EDITOR`.
Books/comics: `AUTHOR`, `ILLUSTRATOR`, `TRANSLATOR`, `NARRATOR`.
Podcast/radio: `HOST`, `GUEST`, `CURATOR`.
Game: `DEVELOPER`, `PORTER`.
Release infrastructure: `PUBLISHER`, `LABEL`, `DISTRIBUTOR`.
Fallback: `CREATOR`, `OTHER`.

`PRODUCER` means *music producer*. A film producer is `CREATOR` with a
free-text `role` note.

## `CreditSection`

`PRINCIPAL` / `GUEST` / `STAFF`. Same three-way split applies to band
members vs. session players vs. studio crew, and to film cast vs.
cameos vs. crew.

## `MembershipKind` × `TemporalState` (§4.8)

Two orthogonal facets (A5). **`date_to=None` does not mean "current"**:
check `temporal`.

`MembershipKind`: `MEMBER`, `TOURING`, `SESSION`.
`TemporalState`: `ACTIVE`, `ENDED`, `INACTIVE_GROUP`.

A current touring member is `(kind=TOURING, temporal=ACTIVE,
date_to=None)`. A defunct band's last guitarist is `(kind=MEMBER,
temporal=INACTIVE_GROUP, date_to=None)`.

## `ReleaseStatus`

`RELEASED`, `ANNOUNCED`, `IN_PRODUCTION`, `CANCELLED`, `WITHDRAWN`,
`UNKNOWN`.

`WITHDRAWN` = "shipped, then pulled" (out of print, removed from
streaming, rights reverted). Distinct from `CANCELLED` (never shipped).

## `StreamMode`

`ON_DEMAND` (default) / `LIVE` / `CONTINUOUS`. Looping a track is
`StreamMode` on the Release: *not* an identity property of the Work
(A3).

## `WorkRelationKind`

`COVERS`, `SAMPLES`, `ADAPTED_FROM`, `SEQUEL_TO`, `PREQUEL_TO`,
`PART_OF`, `LIVE_VERSION`, `REMIX_OF`, `MIX_OF`, `SOUNDTRACK_FOR`,
`BONUS_FOR`, `TRAILER_FOR`, `REACTION_TO`, `CLIP_OF`, `FANEDIT_OF`, `DLC_FOR`, `EXPANSION_OF`, `DERIVED_FROM`.

`BONUS_FOR` is the catch-all for supplementary content attached to
another Work. `MIX_OF` links a DJ set to a Work that it plays. `TRAILER_FOR`,
`REACTION_TO` and `CLIP_OF` link a trailer, a reaction and an excerpt to their
source Work. `FANEDIT_OF` links a fanedit Work back to its source.
`DERIVED_FROM` is the generic catch-all for cross-channel reissues and
remasters that produce new Works (§3.4).

## `ReleaseRelationKind`

`SUPERSEDES`, `PORT_OF`, `MIRROR_OF`, `REMASTER_OF`, `REISSUE_OF`,
`DERIVED_FROM`. `REMASTER_OF` and `REISSUE_OF` do not make the earlier
Release obsolete, but `SUPERSEDES` does. Use sparingly:
most distinctions are encoded by format / packaging fields plus
`release_hash`.

## `AccessibilityKind`

`SUBTITLES`, `CAPTIONS`, `AUDIO_DESCRIPTION`, `SIGN_LANGUAGE`,
`TRANSCRIPT`, `LYRICS`, `DUBBED`. Used on `AccessibilityTrack.kind`.

## `PlaybackType`: derived routing axis (§3.8, §4.11)

`mediavocab/taxonomy/modality.py`: derived from `MediaType` (A6);
never persisted on Work or Release.

| Value | Intent |
|---|---|
| `AUDIO` | `MUSIC`, `PODCAST`, `AUDIOBOOK`, `AUDIO_DRAMA`, `RADIO`, `SOUND_EFFECT`, `PROCEDURAL_AMBIENT` |
| `VIDEO` | `MOVIE`, `SHORT_FILM`, `EPISODIC_SERIES`, `TV`, `MUSIC_VIDEO` |
| `PAGED` | `BOOK`, `COMIC` |
| `INTERACTIVE` | `GAME`, `INTERACTIVE_FICTION` |
| `UNKNOWN` | `PLAYLIST`, pipeline sentinels, or no playback intent |

`infer_playback_type(media_type) -> PlaybackType` reads
`MEDIA_TYPE_TO_PLAYBACK_TYPE`. Pass to `Signals.playback_type` when the
caller has no explicit verb hint and wants to constrain the resolver
gate.

Provider declaration:
```python
from typing import ClassVar, Set

from mediavocab import PlaybackType

class RadioProvider:
    playback_type: ClassVar[Set[PlaybackType]] = {PlaybackType.AUDIO}
```
Empty set means universal. When non-empty, a `Signals` with
`playback_type=None` always passes. A set `Signals.playback_type` must
be a member.

## `Structure`: derived temporal shape (§3.12, §4.16)

How a work is structured in time. It is derived from `MediaType` (A6) and
never persisted on Work or Release.

| Value | Media types |
|---|---|
| `SINGLE` | `MOVIE`, `SHORT_FILM`, `MUSIC`, `MUSIC_VIDEO`, `AUDIOBOOK`, `BOOK`, `COMIC`, `GAME`, `INTERACTIVE_FICTION`, `SOUND_EFFECT` |
| `EPISODIC` | `EPISODIC_SERIES`, `PODCAST`, `AUDIO_DRAMA` |
| `CONTINUOUS` | `TV`, `RADIO`, `PROCEDURAL_AMBIENT` |
| `COLLECTION` | `PLAYLIST` |
| `UNKNOWN` | pipeline sentinels |

`infer_structure(media_type) -> Structure` reads `MEDIA_TYPE_TO_STRUCTURE`.

## `PictureFormat`: picture attributes (§3.11, §4.15)

`BLACK_AND_WHITE`, `SILENT`, `COLORIZED`, `COLOR`, `TWO_D`, `THREE_D`, `SD`,
`HD`, `FOUR_K`, `WIDESCREEN`, `IMAX`, `OTHER`.

Used on `Work.picture_format`, `Release.picture_format` and
`Signals.picture_format`. The default is `None`. Routing axis: excluded from
`work_hash` and `release_hash` (A6). It is not the same as the free-text
`source_format`, which names the capture medium or the distribution container.

## `genre.py` constants

Canonical lowercase spellings. Each constant is `GENRE_<name>`, and `KNOWN_GENRES`
holds every value.

| Group | Names |
|---|---|
| Narrative | `HORROR`, `COMEDY`, `DRAMA`, `THRILLER`, `SCI_FI`, `FANTASY`, `ROMANCE`, `WESTERN`, `MYSTERY`, `ACTION`, `ADVENTURE`, `CRIME`, `WAR`, `HISTORICAL`, `BIOGRAPHY`, `MUSICAL`, `FAMILY`, `NOIR` |
| Style and cultural origin | `ANIMATION`, `ANIME`, `VOCALOID`, `CITY_POP` |
| Audio aesthetics | `RADIO_DRAMA`, `ASMR`, `AMBIENT`, `SOUNDSCAPE`, `NATURE_SOUNDS`, `WHITE_NOISE` |
| Sound effects (`SOUND_EFFECT`) | `SFX_ANIMAL`, `SFX_NATURE`, `SFX_MECHANICAL`, `SFX_HUMAN`, `SFX_UI`, `SFX_FOLEY` |
| Comics | `MANGA`, `MANHWA`, `MANHUA`, `WEBCOMIC`, `MOTION_COMIC` |
| Written and spoken word | `POETRY`, `SPOKEN_WORD`, `ESSAY`, `SHORT_STORY`, `EDUCATIONAL` |
| Photo and image collections | `PHOTO_BOOK`, `SLIDESHOW` |
| Interactive fiction | `PARSER_IF`, `CHOICE_IF`, `VOICE_GAME`, `BRANCHING` |
| Music | `ROCK`, `POP`, `JAZZ`, `CLASSICAL`, `ELECTRONIC`, `METAL`, `PUNK`, `FOLK`, `BLUES`, `COUNTRY`, `INDIE`, `REGGAE`, `LATIN`, `HIP_HOP`, `RNB`, `SOUL`, `FUNK`, `DISCO`, `HOUSE`, `TECHNO`, `TRANCE`, `DUBSTEP`, `DRUM_AND_BASS` |
| Television and non-fiction | `VARIETY`, `TALK`, `COMPILATION`, `INSTRUCTIONAL`, `NATURE`, `TRAVEL`, `COOKING`, `FITNESS`, `TRUE_CRIME`, `SELF_HELP` |
| Any media type | `ADULT`, `AI_GENERATED`, `RELIGIOUS`, `GOSPEL` |

Programme formats (concert, stand-up, talk-show, reality, news, sports,
documentary) are NOT in `genre.py`: they live in `ProgrammeFormat`.

Genre is a free `List[str]` on `Work.content_genres`. Adding new
constants is non-breaking. Renaming an existing constant value is a
breaking change.

## Values in the code

A script writes this section from the code.

<!-- table: values:MediaType -->
`MediaType`: `MOVIE` = `movie`, `SHORT_FILM` = `short_film`, `EPISODIC_SERIES` = `episodic_series`, `TV` = `tv`,
`MUSIC` = `music`, `MUSIC_VIDEO` = `music_video`, `PODCAST` = `podcast`, `AUDIOBOOK` = `audiobook`, `AUDIO_DRAMA` =
`audio_drama`, `RADIO` = `radio`, `BOOK` = `book`, `COMIC` = `comic`, `GAME` = `game`, `INTERACTIVE_FICTION` =
`interactive_fiction`, `SOUND_EFFECT` = `sound_effect`, `PROCEDURAL_AMBIENT` = `procedural_ambient`, `PLAYLIST` =
`playlist`, `GENERIC` = `generic`, `NOT_MEDIA` = `not_media`, `CONTROL` = `control`
<!-- /table -->

<!-- table: values:ContentForm -->
`ContentForm`: `PRIMARY` = `primary`, `TRAILER` = `trailer`, `TEASER` = `teaser`, `EXCERPT` = `excerpt`,
`BEHIND_SCENES` = `behind_scenes`, `REACTION` = `reaction`, `SOCIAL_CLIP` = `social_clip`, `SUPPLEMENT` =
`supplement`, `OTHER` = `other`
<!-- /table -->

<!-- table: values:VariantKind -->
`VariantKind`: `THEATRICAL` = `theatrical`, `DIRECTORS` = `directors`, `EXTENDED` = `extended`, `FANEDIT` =
`fanedit`, `TV_TO_MOVIE` = `tv_to_movie`, `MOVIE_TO_TV` = `movie_to_tv`, `PRESERVATION` = `preservation`,
`COLORIZED` = `colorized`, `REMASTERED` = `remastered`, `UPSCALED` = `upscaled`, `COMPILATION` = `compilation`,
`OTHER` = `other`
<!-- /table -->

<!-- table: values:ReleasePackaging -->
`ReleasePackaging`: `DELUXE` = `deluxe`, `REISSUE` = `reissue`, `REGIONAL` = `regional`, `BOOTLEG` = `bootleg`,
`BOX_SET` = `box_set`, `PROMO` = `promo`, `OTHER` = `other`
<!-- /table -->

<!-- table: values:EntityKind -->
`EntityKind`: `PERSON` = `person`, `GROUP` = `group`, `ORGANISATION` = `organisation`, `SERIES` = `series`, `DEVICE`
= `device`, `OTHER` = `other`
<!-- /table -->

<!-- table: values:OrganisationKind -->
`OrganisationKind`: `LABEL` = `label`, `PUBLISHER` = `publisher`, `STUDIO` = `studio`, `BROADCASTER` =
`broadcaster`, `NETWORK` = `network`, `DEVELOPER` = `developer`, `STREAMING_SERVICE` = `streaming_service`,
`DISTRIBUTOR` = `distributor`, `OTHER` = `other`
<!-- /table -->

<!-- table: values:RelationRole -->
`RelationRole`: `CREATOR` = `creator`, `PERFORMER` = `performer`, `COMPOSER` = `composer`, `LYRICIST` = `lyricist`,
`PRODUCER` = `producer`, `FEATURING` = `featuring`, `REMIXER` = `remixer`, `CONDUCTOR` = `conductor`, `ARRANGER` =
`arranger`, `DJ` = `dj`, `DIRECTOR` = `director`, `SCREENWRITER` = `screenwriter`, `ACTOR` = `actor`,
`CINEMATOGRAPHER` = `cinematographer`, `EDITOR` = `editor`, `AUTHOR` = `author`, `ILLUSTRATOR` = `illustrator`,
`TRANSLATOR` = `translator`, `NARRATOR` = `narrator`, `HOST` = `host`, `GUEST` = `guest`, `CURATOR` = `curator`,
`DEVELOPER` = `developer`, `PORTER` = `porter`, `PUBLISHER` = `publisher`, `LABEL` = `label`, `DISTRIBUTOR` =
`distributor`, `OTHER` = `other`
<!-- /table -->

<!-- table: values:CreditSection -->
`CreditSection`: `PRINCIPAL` = `principal`, `GUEST` = `guest`, `STAFF` = `staff`
<!-- /table -->

<!-- table: values:MembershipKind -->
`MembershipKind`: `MEMBER` = `member`, `TOURING` = `touring`, `SESSION` = `session`
<!-- /table -->

<!-- table: values:TemporalState -->
`TemporalState`: `ACTIVE` = `active`, `ENDED` = `ended`, `INACTIVE_GROUP` = `inactive_group`
<!-- /table -->

<!-- table: values:ReleaseStatus -->
`ReleaseStatus`: `RELEASED` = `released`, `ANNOUNCED` = `announced`, `IN_PRODUCTION` = `in_production`, `CANCELLED`
= `cancelled`, `WITHDRAWN` = `withdrawn`, `UNKNOWN` = `unknown`
<!-- /table -->

<!-- table: values:StreamMode -->
`StreamMode`: `ON_DEMAND` = `on_demand`, `LIVE` = `live`, `CONTINUOUS` = `continuous`
<!-- /table -->

<!-- table: values:PlaybackType -->
`PlaybackType`: `AUDIO` = `audio`, `VIDEO` = `video`, `PAGED` = `paged`, `INTERACTIVE` = `interactive`, `UNKNOWN` =
`unknown`
<!-- /table -->

<!-- table: values:ProgrammeFormat -->
`ProgrammeFormat`: `CONCERT` = `concert`, `STAND_UP` = `stand_up`, `TALK_SHOW` = `talk_show`, `REALITY` = `reality`,
`NEWS` = `news`, `SPORTS` = `sports`, `QUIZ` = `quiz`, `DOCUMENTARY` = `documentary`, `OTHER` = `other`
<!-- /table -->

<!-- table: values:WorkRelationKind -->
`WorkRelationKind`: `COVERS` = `covers`, `SAMPLES` = `samples`, `ADAPTED_FROM` = `adapted_from`, `SEQUEL_TO` =
`sequel_to`, `PREQUEL_TO` = `prequel_to`, `PART_OF` = `part_of`, `LIVE_VERSION` = `live_version`, `REMIX_OF` =
`remix_of`, `MIX_OF` = `mix_of`, `SOUNDTRACK_FOR` = `soundtrack_for`, `BONUS_FOR` = `bonus_for`, `TRAILER_FOR` =
`trailer_for`, `REACTION_TO` = `reaction_to`, `CLIP_OF` = `clip_of`, `FANEDIT_OF` = `fanedit_of`, `DLC_FOR` =
`dlc_for`, `EXPANSION_OF` = `expansion_of`, `DERIVED_FROM` = `derived_from`
<!-- /table -->

<!-- table: values:ReleaseRelationKind -->
`ReleaseRelationKind`: `SUPERSEDES` = `supersedes`, `PORT_OF` = `port_of`, `MIRROR_OF` = `mirror_of`, `REMASTER_OF`
= `remaster_of`, `REISSUE_OF` = `reissue_of`, `DERIVED_FROM` = `derived_from`
<!-- /table -->

<!-- table: genres -->
`horror`, `comedy`, `drama`, `thriller`, `sci_fi`, `fantasy`, `romance`, `western`, `mystery`, `action`,
`adventure`, `crime`, `war`, `historical`, `biography`, `musical`, `family`, `noir`, `animation`, `anime`,
`radio_drama`, `asmr`, `ambient`, `soundscape`, `nature_sounds`, `white_noise`, `sfx_animal`, `sfx_nature`,
`sfx_mechanical`, `sfx_human`, `sfx_ui`, `sfx_foley`, `manga`, `manhwa`, `manhua`, `webcomic`, `motion_comic`,
`poetry`, `spoken_word`, `essay`, `short_story`, `educational`, `photo_book`, `slideshow`, `parser_if`, `choice_if`,
`voice_game`, `branching`, `rock`, `pop`, `jazz`, `classical`, `electronic`, `metal`, `punk`, `folk`, `blues`,
`country`, `indie`, `reggae`, `latin`, `hip_hop`, `rnb`, `soul`, `funk`, `disco`, `house`, `techno`, `trance`,
`dubstep`, `drum_and_bass`, `adult`, `ai_generated`, `religious`, `gospel`, `variety`, `talk`, `compilation`,
`instructional`, `nature`, `travel`, `cooking`, `fitness`, `true_crime`, `self_help`, `vocaloid`, `city_pop`
<!-- /table -->

<!-- table: values:PictureFormat -->
`PictureFormat`: `BLACK_AND_WHITE` = `black_and_white`, `SILENT` = `silent`, `COLORIZED` = `colorized`, `COLOR` =
`color`, `TWO_D` = `2d`, `THREE_D` = `3d`, `SD` = `sd`, `HD` = `hd`, `FOUR_K` = `4k`, `WIDESCREEN` = `widescreen`,
`IMAX` = `imax`, `OTHER` = `other`
<!-- /table -->

<!-- table: values:Structure -->
`Structure`: `SINGLE` = `single`, `EPISODIC` = `episodic`, `CONTINUOUS` = `continuous`, `COLLECTION` = `collection`,
`UNKNOWN` = `unknown`
<!-- /table -->

<!-- table: values:AccessibilityKind -->
`AccessibilityKind`: `SUBTITLES` = `subtitles`, `CAPTIONS` = `captions`, `AUDIO_DESCRIPTION` = `audio_description`,
`SIGN_LANGUAGE` = `sign_language`, `TRANSCRIPT` = `transcript`, `LYRICS` = `lyrics`, `DUBBED` = `dubbed`
<!-- /table -->

---
[← Overview](overview.md) · [Home](index.md) · [Models reference →](models.md)
