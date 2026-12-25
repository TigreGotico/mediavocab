# Model a radio station
<!-- agent-hint
covers: a radio station, its streams, and when a change makes a new work
source: mediavocab/models/work.py
generated: no
verify: python -m pytest -q tests/test_guide_examples.py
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

Make a new `Work`, and link it to the old one, in these cases:

- The legal identity changes: a new licensee or a new call sign.
- The content changes completely: another format under another name. The old work stays
  in the history.

## Regional versions

A station can send other programmes in one region.

- When about 95% of the broadcast hours or more are shared, each region is a `Release` of one work, with its own
  `region` and `uri`.
- When the programmes differ much, each region is its own `Work`. Link it to a `Work` for
  the network:

```python
from mediavocab import WorkRelation, WorkRelationKind

network = Work(title="Example Network", media_type=MediaType.RADIO)
north = Work(title="Example FM North", media_type=MediaType.RADIO,
             relations=[WorkRelation(kind=WorkRelationKind.PART_OF, target=network)])
print(north.relations[0].target.title)      # Example Network
```

---
[← IoT and device-mediated playback](iot-devices.md) · [Home](../README.md) · [Playback type: the derived player-surface axis →](playback-type.md)
