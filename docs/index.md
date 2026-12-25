# mediavocab documentation
<!-- agent-hint
covers: what mediavocab does, one example and the reading order of the docs
source: mediavocab/models/, mediavocab/text/compare.py, docs/
generated: no
verify: python -m pytest -q tests/test_docs_examples.py
see: quickstart.md, ../README.md
-->

mediavocab is a Python data model for media works, so that programs can describe a film, a song, a book or a radio station in one way and compare two descriptions.

## Work, Release, Entity

```mermaid
flowchart LR
    R["Release<br/>one manifestation:<br/>container, region, URI"]
    W["Work<br/>the creative work:<br/>title, media type, year"]
    E["Entity<br/>a person, group,<br/>organisation, series or device"]
    R -->|"work: manifests one"| W
    R -->|"contents: can hold more"| W
    W -->|"credits: name"| E
```

A `Work` is what was made. A `Release` is one way to get it, such as a disc, a file or a stream.
A credit of a `Work` names its `Entity` with a short `EntityRef`.

## Quickstart

```bash
uv venv
source .venv/bin/activate
uv pip install --prerelease=allow mediavocab
```

```python
from mediavocab import (
    Credit, EntityKind, EntityRef, MediaType, RelationRole, Release, Work,
)
from mediavocab.text import compare, score

film = Work(
    title="Blade Runner", media_type=MediaType.MOVIE, year=1982, runtime=117 * 60,
    credits=[Credit(
        entity=EntityRef(name="Ridley Scott", kind=EntityKind.PERSON),
        relation_role=RelationRole.DIRECTOR,
    )],
)
disc = Release(work=film, container="Blu-ray", region="US",
               uri="file:///films/blade-runner.mkv")

# A record from another source, with other capitals, no runtime and no credits.
found = Work(title="blade runner", media_type=MediaType.MOVIE, year=1982)

print(score(film, found))                      # 1.0
print(compare(film, found))                    # []
print(disc.work.title, "-", disc.container)    # Blade Runner - Blu-ray

# Two films with one title are two records: the years disagree.
old = Work(title="Dune", media_type=MediaType.MOVIE, year=1984)
new = Work(title="Dune", media_type=MediaType.MOVIE, year=2021)
print(score(new, old))                         # 0.5
print(compare(new, old))                       # [Conflict(field='year', ours=2021, theirs=1984)]
```

`score` gives the likeness of two records, from 0 to 1. `compare` gives the list of conflicts,
so `[]` says that no field conflicts.

## By subject

- Series and episodes: [works](mediavocab_spec.md#53-works), [store records](patterns/storing.md) and
  [write a provider](patterns/writing-a-provider.md).
- Books in volumes: [volumes and parts](mediavocab_spec.md#65-compare-and-score) and
  [match two records](patterns/matching.md).
- Podcasts: [channels and programmes](mediavocab_spec.md#53-works) and
  [playlists and channels](patterns/playlists-and-channels.md).

## Pages

The pages stand in reading order.

### Start

| Page | What you get |
| :--- | :--- |
| [Quickstart](quickstart.md) | Build works and releases, add credits, compare, parse a title and filter releases. |
| [Overview](overview.md) | The modules, the design rules and the packages that depend on mediavocab. |

### Reference

| Page | What you get |
| :--- | :--- |
| [Taxonomy reference](taxonomy.md) | Every enum value. |
| [Models reference](models.md) | Every field, with guides to decide between models. |
| [Text utilities](text-utilities.md) | Normalise, compare, hash, parse titles, classify and check ISO values. |
| [Benchmarks](benchmarks.md) | How well records match and names are read, with figures. |

### Guides

| Page | What you get |
| :--- | :--- |
| [Match two records](patterns/matching.md) | Find candidates, decide and join. |
| [Store records](patterns/storing.md) | Your own ID, the keys and the fingerprint. |
| [Write a metadata provider](patterns/writing-a-provider.md) | Turn a query into a typed answer from one source. |
| [Classifying scraped content](patterns/classifying-scraped-content.md) | From a file name or a video title to typed signals. |
| [Model a box set](patterns/box-sets.md) | One release that holds several works. |
| [Model a radio station](patterns/radio.md) | Streams, networks, and when a change makes a new work. |
| [Playlists and channels](patterns/playlists-and-channels.md) | User playlists, anthologies and live-streamer channels. |
| [Soundtracks](patterns/soundtracks.md) | Music that points at a film, a game or a drama. |
| [Games](patterns/games.md) | Ports, romhacks, add-ons and expansions. |
| [Interactive fiction](patterns/interactive-fiction.md) | Parser, choice and voice stories. |
| [Motion comics](patterns/motion-comics.md) | A video made from comic panels. |
| [Independent creators](patterns/independent-creators.md) | Video channels and content made by AI. |
| [Adult media](patterns/adult-media.md) | Adult content as a genre tag. |
| [Reader-paced content](patterns/reader-paced-content.md) | Works whose pace the user controls. |
| [Accessibility and localisation](patterns/accessibility.md) | Subtitles, audio description and other tracks of a release. |
| [Format, rights and availability](patterns/quality-rights-availability.md) | The fields for quality, licence and region. |
| [Quality and release ranking](patterns/quality-and-ranking.md) | How an application can rank releases. |
| [IoT devices](patterns/iot-devices.md) | Speakers, plugs and cast targets. |
| [Playback type](patterns/playback-type.md) | Route a query by how the user takes it in. |

### Rules and versions

| Page | What you get |
| :--- | :--- |
| [Specification](mediavocab_spec.md) | The axioms, theorems and rules that the code implements. |
| [Stability policy](stability.md) | What is frozen within a major version. |
| [Migrating to 4.0](migration-4.0.md) | What breaks, and what happens to stored data. |
| [Migrating to 1.0](migration-1.0.md) | Removed and renamed names. |
