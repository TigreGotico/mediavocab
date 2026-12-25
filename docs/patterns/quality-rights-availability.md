# Format, quality, rights and availability
<!-- agent-hint
covers: the format, quality, rights and availability fields of a Release
source: mediavocab/models/work.py, mediavocab/models/license.py
generated: no
verify: python -c 'import enum, re, mediavocab as m, mediavocab.text, mediavocab.taxonomy as x; t=open("docs/patterns/quality-rights-availability.md", encoding="utf-8").read().split("\n-" + "->\n", 1)[1]; E={k: v for k, v in {**vars(x), **vars(m)}.items() if isinstance(v, type) and issubclass(v, enum.Enum)}; known={n for e in E.values() for n in e.__members__} | set(vars(m)) | set(vars(x.genre)) | set(vars(m.text)) | set(vars(m.models.external_ids)) | {"WARNING"}; bad=[(a, b) for a, b in re.findall(r"\b(\w+)\.([A-Z][A-Z_]+)\b", t) if a in E and b not in E[a].__members__]; bad+=[n for n in re.findall(r"\bGENRE_\w+|(?<=`)[A-Z][A-Z_]{2,}(?=`)", t) if n not in known]; import mediavocab.models.license as l; F=re.findall(r"^\| `(\w+)` \|", t, re.M) + re.findall(r"\b(\w+)=\"", t); bad+=[f for f in F if f not in m.Release.model_fields] + [h for h in re.findall(r"`(\w+)\(spdx\)`", t) if not hasattr(l, h)]; assert len(set(F)) == 12 and not bad, bad' && python -m pytest -q tests/models/test_release_fields.py tests/models/test_license.py
see: quality-and-ranking.md
-->

Release metadata is split into four orthogonal blocks instead of one
overloaded `source_format` string.

## Format axes

| Field | Carries | Examples |
|---|---|---|
| `container` | physical / distribution medium | `"Blu-ray"`, `"4K UHD"`, `"Vinyl"`, `"CD"`, `"Cassette"`, `"Digital"`, `"Streaming"`, `"Skill"`, `"ROM"`, `"Z-machine"`, `"Glulx"`, `"EPUB"` |
| `codec` | audio/video codec | `"FLAC"`, `"MP3"`, `"AAC"`, `"H.264"`, `"H.265"`, `"AV1"` |
| `bitrate` | codec parameters | `"320kbps"`, `"24/96"` |
| `platform` | game / IF runtime target | `"PC"`, `"PS4"`, `"Switch"`, `"Alexa Skill"` |

A Blu-ray of a film is `container="Blu-ray", codec="H.264"`. A FLAC rip is
`container="Digital", codec="FLAC", bitrate="24/96"`. A SNES ROM is
`container="ROM", platform="SNES"`. An Alexa Skill is
`container="Skill", platform="Alexa Skill"`.

## Quality

| Field | Examples |
|---|---|
| `resolution` | `"480p"`, `"720p"`, `"1080p"`, `"2160p"`, `"4320p"` |
| `hdr` | `""`, `"HDR10"`, `"HDR10+"`, `"Dolby Vision"`, `"HLG"` |
| `audio_channels` | `"mono"`, `"stereo"`, `"5.1"`, `"7.1"`, `"Atmos"` |
| `sample_rate` | Hz: `44100`, `48000`, `96000`, `192000` |

Enables "play me the highest-quality release" without string-parsing.

## Rights and availability

| Field | Carries |
|---|---|
| `license` | SPDX-style string: `"all_rights_reserved"`, `"public_domain"`, `"CC-BY-4.0"`, `"CC-BY-SA-4.0"`, `"CC0-1.0"`, `"GPL-3.0-only"`, … |
| `region_locked` | `Optional[bool]`: True = restricted (allowlist in `regions_available`). False = worldwide. None = unknown |
| `regions_available` | `List[str]`: ISO 3166-1 alpha-2 codes. Empty when `region_locked is False` (validator enforced) |
| `availability_windows` | `List[AvailabilityWindow]`: ordered, non-overlapping. At most one open-ended (must be last) |

Combined with `ReleaseStatus.WITHDRAWN` (the "shipped, then pulled" state),
this covers public-domain editions, Creative-Commons releases, region-locked
streams, and "leaves Netflix on 2026-01-31" workflows without abusing `extra`.

`license` is a string because the SPDX catalogue is too large to lock
into an enum. `mediavocab.models.license` helpers (`is_open(spdx)`,
`is_public_domain(spdx)`, `requires_attribution(spdx)`,
`allows_commercial(spdx)`, `allows_derivatives(spdx)`,
`allows_share_alike(spdx)`) parse the string at the call site. For
unrecognised identifiers every helper returns the most-restrictive
answer.

---
[← Accessibility tracks and localisation](accessibility.md) · [Home](../index.md) · [Quality and release ranking →](quality-and-ranking.md)
