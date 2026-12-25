# Playback type: the derived player-surface axis
<!-- agent-hint
covers: the derived playback type and resolver routing
source: mediavocab/taxonomy/modality.py
generated: no
verify: python -c 'import enum, re, mediavocab as m, mediavocab.text, mediavocab.taxonomy as x; t=open("docs/patterns/playback-type.md", encoding="utf-8").read().split("\n-" + "->\n", 1)[1]; E={k: v for k, v in {**vars(x), **vars(m)}.items() if isinstance(v, type) and issubclass(v, enum.Enum)}; known={n for e in E.values() for n in e.__members__} | set(vars(m)) | set(vars(x.genre)) | set(vars(m.text)) | set(vars(m.models.external_ids)) | {"WARNING"}; bad=[(a, b) for a, b in re.findall(r"\b(\w+)\.([A-Z][A-Z_]+)\b", t) if a in E and b not in E[a].__members__]; bad+=[n for n in re.findall(r"\bGENRE_\w+|(?<=`)[A-Z][A-Z_]{2,}(?=`)", t) if n not in known]; assert not bad, bad' && python -m pytest -q tests/taxonomy/test_modality.py
see: writing-a-provider.md
-->

mediavocab spec §3.8 / §4.11 defines `PlaybackType` (`AUDIO` / `VIDEO`
/ `PAGED` / `INTERACTIVE` / `UNKNOWN`) as a *derived* routing axis (A6)
orthogonal to `MediaType` and `content_genres`. This pattern documents
the flow from a consumer-side request through the three-axis provider
gate to the right provider subset.

## When to populate

Modality is a **query hint**, never an identity claim. Set it on a
`Signals` query. Never on a `Work` or `Release`. The model layer derives
the *default* playback_type from `MediaType` via
`mediavocab.infer_playback_type(work.media_type)`: that's the canonical
projection if you need one: but the value is not persisted on the
canonical record.

Two upstream populations matter:

1. **Consumer verb → playback_type** (voice agent, search bar, command-line
   tool): the request shape carries the user's intent. *"play X"* ⇒
   `AUDIO`, *"watch X"* / *"show me X"* ⇒ `VIDEO`, *"open X"* / *"read
   X"* ⇒ `PAGED`, *"launch X"* / *"start X"* ⇒ `INTERACTIVE`.
2. **Indexed-data → playback_type** (cataloguer / archivist): when a row is
   already typed (Bandcamp ⇒ `MUSIC`, IPTV ⇒ `TV`), derive the playback_type
   from the medium via `infer_playback_type()`. The `media-archivist`
   reference implementation does exactly this in
   `signals_from_entry()`.

Underspecified rows (`MediaType.GENERIC` / `PLAYLIST` / `NOT_MEDIA`)
should leave `playback_type=None`. Gating on `PlaybackType.UNKNOWN` would
exclude every provider. `None` is the gate's "no preference" sentinel
and lets the resolver fan out fully.

## The three-axis gate

`MetadataProvider.matches(signals)` short-circuits on three independent
checks (mediavocab/models/protocols.py:`_three_axis_gate`):

```
(no `media`         declared OR signals.medium         in self.media)
AND (no `playback_type` declared OR signals.playback_type in self.playback_type)
AND (no `genre_filter`  declared OR self.genre_filter ∩ signals.content_genres)
```

A provider declares its routing axes as `ClassVar[Set[…]]`:

```python
from mediavocab import MediaType, PlaybackType
from mediavocab.models import MetadataProvider

class TvmazeProvider(MetadataProvider):
    name = "tvmaze"
    media = {MediaType.EPISODIC_SERIES}
    playback_type = {PlaybackType.VIDEO}

    def is_available(self):
        return True

    def lookup(self, signals):
        return None
```

Empty set on any axis means "accept all" for that axis (the universal
case: used by `wikidata` and `skyhook`).

## Worked example: voice agent

```python
from mediavocab import (
    MediaType, PlaybackType, Signals, infer_playback_type,
)

VERB_TO_MODALITY = {
    "play":   PlaybackType.AUDIO,
    "listen": PlaybackType.AUDIO,
    "watch":  PlaybackType.VIDEO,
    "show":   PlaybackType.VIDEO,
    "read":   PlaybackType.PAGED,
    "open":   PlaybackType.PAGED,
    "launch": PlaybackType.INTERACTIVE,
}


def parse(utterance: str) -> Signals:
    verb, _, title = utterance.strip().partition(" ")
    return Signals(title=title.strip(),
                   playback_type=VERB_TO_MODALITY.get(verb.lower()))


# A request to play asks for audio, so a video provider does not get the lookup.
query = parse("play Bohemian Rhapsody")
query.medium = MediaType.EPISODIC_SERIES
print(TvmazeProvider().matches(query))  # False
```

## Worked example: indexed data

When the row is already typed, derive the playback_type from the medium:

```python
from mediavocab import infer_playback_type, PlaybackType, Signals

def signals_from_entry(entry):
    medium = entry.medium  # already MUSIC / MOVIE / BOOK / ...
    inferred = infer_playback_type(medium)
    playback_type = inferred if inferred is not PlaybackType.UNKNOWN else None
    return Signals(title=entry.title, medium=medium, playback_type=playback_type)
```

Bandcamp (`MUSIC`) and SoundCloud (`MUSIC`) rows ⇒ `AUDIO`. IPTV (`TV`)
⇒ `VIDEO`. Plain YouTube (`GENERIC`) ⇒ `None` until a content-type
enrichment pass narrows it. Reference implementation:
`media_archivist/canonicalize.py`: `signals_from_entry()`.

## What playback_type is *not*

- **Not a `Work` field.** A `Work`'s playback_type is derived from its
  `MediaType` (A6). Persisting it would invite drift between two sources
  of truth (A7).
- **Not in the identity hash.** `signal_hash`, `work_hash`, and
  `release_hash` all exclude it: playback_type is a routing concern, not an
  identity one.
- **Not a comparator.** `compare_signals()` skips playback_type, and
  `merge_signals()` keeps the first value that is set. Two providers that
  observe the same work never disagree on playback_type, because they do not
  observe it. The consumer's hint is the only authoritative source.
- **Not for device control.** Per A3, devices are
  `Entity(EntityKind.DEVICE)`. *"turn on the kitchen light"* is
  `MediaType.NOT_MEDIA`. `PlaybackType` is for media-playback intent only.

## Adding a new playback_type value

The default mapping (`MEDIA_TYPE_TO_PLAYBACK_TYPE`) covers every `MediaType`.
A new playback_type value would have to (a) capture a real consumer-side
intent that's not expressible by the existing five, and (b) gate at
least one provider distinctly from the others. A "background ambient"
playback_type (e.g. for unattended playback) would meet both bars. An
"educational" playback_type would not (it's a content-genre concern).

When in doubt, add a `content_genres` tag instead.

---
[← IoT and device-mediated playback](iot-devices.md) · [Home](../index.md) · [mediavocab: Formal Specification →](../mediavocab_spec.md)
