# Model a radio station
<!-- agent-hint
covers: a radio station, its streams, and when a change makes a new work
source: mediavocab/models/work.py
generated: no
verify: python -m pytest -q tests/test_docs_examples.py
see: playback-type.md
-->

A radio station is a `Work`. Each stream of it is a `Release` of that work.

```python
from mediavocab import MediaType, Release, StreamMode, Work

station = Work(title="Example FM", media_type=MediaType.RADIO, country="PT",
               content_genres=["jazz"])
streams = [
    Release(work=station, stream_mode=StreamMode.CONTINUOUS, codec=codec,
            uri=f"https://radio.example.org/{codec.lower()}")
    for codec in ("MP3", "AAC")
]
print(station.title, [r.codec for r in streams])    # Example FM ['MP3', 'AAC']
```

## Same work: change a release

The work stays the same for these changes. Add a `Release`, or change one:

- a new stream address, mirror or bitrate
- a new transmitter or frequency
- a new logo, slogan or schedule
- new presenters or programme blocks
- a digital broadcast beside the FM one

## New work

Make a new `Work` in these cases:

- The legal identity changes: a new licensee or a new call sign.
- The content changes completely: another format under another name. The old work stays
  in the history.

Link the new work to the old one with a `WorkRelation` of the kind `DERIVED_FROM`:

```python
from mediavocab import WorkRelation, WorkRelationKind

talk = Work(title="Example Talk", media_type=MediaType.RADIO,
            relations=[WorkRelation(kind=WorkRelationKind.DERIVED_FROM, target=station)])
print(talk.relations[0].target.title)    # Example FM
```

## Regional versions

A station can send other programmes in one region.

- When the regions differ only in short inserts, such as local news or breaks, each region is a
  `Release` of one work, with its own `region` and `uri`.
- When the programmes differ much, each region is its own `Work`. The network is an
  organisation, so name it in a credit:

```python
from mediavocab import Credit, EntityKind, EntityRef, RelationRole

network = EntityRef(name="Example Network", kind=EntityKind.ORGANISATION)
north = Work(title="Example FM North", media_type=MediaType.RADIO,
             credits=[Credit(entity=network, relation_role=RelationRole.PUBLISHER)])
print(north.credits[0].entity.name)      # Example Network
```

---
[← Model a box set](box-sets.md) · [Home](../index.md) · [Playlists, anthologies, and live-streamer channels →](playlists-and-channels.md)
