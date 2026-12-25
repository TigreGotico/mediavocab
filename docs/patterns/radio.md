# Radio station identity
<!-- agent-hint
covers: radio station identity
source: mediavocab/models/work.py
generated: no
verify: python -c 'import enum, re, mediavocab as m, mediavocab.text, mediavocab.taxonomy as x; t=open("docs/patterns/radio.md", encoding="utf-8").read().split("\n-" + "->\n", 1)[1]; E={k: v for k, v in {**vars(x), **vars(m)}.items() if isinstance(v, type) and issubclass(v, enum.Enum)}; known={n for e in E.values() for n in e.__members__} | set(vars(m)) | set(vars(x.genre)) | set(vars(m.text)) | set(vars(m.models.external_ids)) | {"WARNING"}; bad=[(a, b) for a, b in re.findall(r"\b(\w+)\.([A-Z][A-Z_]+)\b", t) if a in E and b not in E[a].__members__]; bad+=[n for n in re.findall(r"\bGENRE_\w+|(?<=`)[A-Z][A-Z_]{2,}(?=`)", t) if n not in known]; assert not bad, bad' && python -m pytest -q tests/test_station_mirrors.py
see: playback-type.md
-->

A radio station is a `Work` (T4: *a station is a Work*). Its stream URLs
are `Release`s. This document covers when changes to a station produce a
new Work versus a new Release of the same Work.

## Same Work: change is a Release-level concern

The Work identity is stable across all of these:

- New stream URL, mirror, or bitrate
- New transmitter or frequency
- Logo redesign, tagline change, schedule rotation
- New on-air talent, programme block restructure
- HD / DAB+ launch alongside existing FM

These all produce additional `Release` records pointing at the same Work, or
modifications to the existing Release without touching the Work record.

## New Work: identity has changed

Create a new Work (linked to the old via `WorkRelation` if useful) when:

- **Legal identity changes.** A new licensee, a new call-sign assignment
  (FCC / Ofcom / Anatel), or a relicensing event that produces a different
  cataloguing entry in radio databases.
- **Content identity changes fundamentally.** A station that switches format
  (classical → talk, rock → urban) and rebrands is a different cataloguing
  target. The old Work persists in history. The new Work begins on rebrand
  date.

## Regional opt-outs

A station with regional opt-outs (BBC Radio 4 with regional news inserts,
NPR member stations carrying syndicated programming with local breaks) is:

- **The same Work** if the shared programming is ≳ 95% of broadcast hours.
  Each region is a `Release` of the parent Work, distinguished by `region`
  and `uri`.
- **Separate Works** if regional programming materially diverges (different
  drive-time hosts, different music rotation, materially different
  schedules). Link via `WorkRelation(kind=PART_OF)` to a `SERIES` Entity
  representing the network.

---
[← Box sets and composite Releases](box-sets.md) · [Home](../index.md) · [Playlists, anthologies, and live-streamer channels →](playlists-and-channels.md)
