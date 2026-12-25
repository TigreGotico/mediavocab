# Writing a metadata provider
<!-- agent-hint
covers: the provider contract
source: mediavocab/models/protocols.py
generated: no
verify: python -c 'import enum, re, mediavocab as m, mediavocab.text, mediavocab.taxonomy as x; t=open("docs/patterns/writing-a-provider.md", encoding="utf-8").read().split("\n-" + "->\n", 1)[1]; E={k: v for k, v in {**vars(x), **vars(m)}.items() if isinstance(v, type) and issubclass(v, enum.Enum)}; known={n for e in E.values() for n in e.__members__} | set(vars(m)) | set(vars(x.genre)) | set(vars(m.text)) | set(vars(m.models.external_ids)) | {"WARNING"}; bad=[(a, b) for a, b in re.findall(r"\b(\w+)\.([A-Z][A-Z_]+)\b", t) if a in E and b not in E[a].__members__]; bad+=[n for n in re.findall(r"\bGENRE_\w+|(?<=`)[A-Z][A-Z_]{2,}(?=`)", t) if n not in known]; assert not bad, bad' && python -m pytest -q tests/contract tests/models/test_protocols.py
see: ../index.md
-->

A *provider* is a class that resolves a `Signals` query into a typed
`ProviderMatch` against one source: IMDB, MusicBrainz, a local file
index, a Home Assistant entity registry. The mediavocab spec defines the
provider contract (§4.11, three-axis routing gate). Downstream packages
(e.g. `metadatarr`) supply the runtime registry, dispatcher, and
consolidator.

This walkthrough builds a minimal `MetadataProvider` end-to-end.

## 1. Subclass `MetadataProvider` and declare your axes

The base class is in `mediavocab.models.protocols`. Declare the three
routing axes as `ClassVar[Set[...]]`. Empty sets mean "universal" on
that axis.

```python
from typing import ClassVar, Optional, Set

from mediavocab import (
    ExternalIds, MediaType, MetadataProvider, PlaybackType,
    ProviderMatch, Signals,
)


class TVMazeProvider(MetadataProvider):
    name: ClassVar[str] = "tvmaze"
    media: ClassVar[Set[MediaType]] = {MediaType.EPISODIC_SERIES}
    playback_type: ClassVar[Set[PlaybackType]] = {PlaybackType.VIDEO}
    genre_filter: ClassVar[Set[str]] = set()   # universal across genres
```

The three-axis gate (`_three_axis_gate`) short-circuits independently on
each axis. A `Signals` field that is `None` always passes: the caller has
no preference on that axis. A non-empty class-level set that the
corresponding `Signals` field is missing from rejects the provider.

Genre strings in `genre_filter` should be lowercase underscore values from
`mediavocab.taxonomy.genre` (e.g. `"anime"`, `"metal"`). A subclass
declaring an unknown value logs a `WARNING` at class-definition time.

## 2. Implement `is_available` and `lookup`

These are abstract. Missing either raises `TypeError` at instantiation.

```python
class TVMazeProvider(MetadataProvider):
    # …axes above…

    def is_available(self) -> bool:
        # Cheap check: API reachable, key present, dependencies importable.
        return True

    def lookup(self, signals: Signals) -> Optional[ProviderMatch]:
        if not self.matches(signals):     # honour the three-axis gate
            return None
        # Real impl: HTTP call, parse, normalise.
        return ProviderMatch(
            provider=self.name,
            confidence=0.92,
            signals=Signals.as_observation(
                title=signals.title,
                year=2005,               # what TVMaze believes
                medium=MediaType.EPISODIC_SERIES,
            ),
            external_ids=ExternalIds(tvmaze=1234, imdb="tt0386676"),
        )
```

`ProviderMatch.confidence ∈ [0.0, 1.0]` is the provider's own
self-assessed confidence. The consolidator weighs it against other
providers via `match_quality`.

## 3. Re-emit your beliefs as `Signals`

The same `Signals` shape carries three lifecycle roles: use the
constructors to be explicit:

- `Signals.as_query(**kwargs)`: query built by the caller before dispatch.
- `Signals.as_observation(**kwargs)`: your provider's belief about the Work.
- `signals.as_result()`: the merged consensus produced by the consolidator.

In `lookup`, use `Signals.as_observation(...)` to fill the fields you can
derive from your source. The consolidator runs `compare_signals(ours, theirs)`
across providers and drops conflicts. Non-overlap is treated as agreement (a
missing value is *unknown*, not contradictory).

## 4. Anchor with `ExternalIds`

`ProviderMatch.external_ids` carries the authoritative IDs your source
asserts. The consolidator uses these to merge cross-provider matches
via first-writer-wins (`ExternalIds.merge`). Use well-known constants
from `mediavocab.models.external_ids` for cross-package interop:

```python
from mediavocab.models import external_ids as eid

match.external_ids = ExternalIds.from_dict({
    eid.IMDB: "tt0386676",
    eid.TVMAZE: "1234",
})
```

## 5. Routing without inheritance

Anything declaring the three ClassVars duck-types as a provider:

```python
from mediavocab.models.protocols import provider_matches

class LocalIndex:
    name = "local_files"
    media = {MediaType.MUSIC}
    playback_type = {PlaybackType.AUDIO}
    genre_filter = set()

# provider_matches() takes any object with the three attrs.
assert provider_matches(LocalIndex(), Signals(medium=MediaType.MUSIC))
```

## Why this shape?

- **A1**: schema-or-database admission keeps `MediaType` small. The gate
  filters by `MediaType` first because that's the only axis that
  changes the schema.
- **A6**: routing axes are orthogonal to identity. `playback_type` /
  `genre_filter` are ClassVars on the provider. They do *not* live on
  `Work` and never enter `work_hash`.
- **A7**: one source of truth per fact. `ExternalIds` keys go in
  `ProviderMatch.external_ids`. They do *not* duplicate in
  `Signals.extra` or elsewhere.

## Common mistakes

- **Hashing `ProviderMatch.signals` and using it as a key.** Use
  `signal_hash` (a stable digest over the bag): `Signals` itself isn't
  hashable.
- **Returning `MediaType.GENERIC` from `lookup`.** T8 forbids it on a
  Work. Downstream code that builds a Work will raise. If you can't
  classify, leave `signals.medium = None`.
- **Conflating `Stream.kind` and `MediaType`.** `Stream.kind` is the
  *platform asset category* ("track", "video", "album"). It has
  nothing to do with the mediavocab `MediaType` enum.
- **Inheriting `RUNTIME_HASH_QUANTUM_S` semantics from the docs while
  comparing in your provider.** The consolidator handles runtime
  tolerance. Your `lookup` just emits a number.

## The name of your service in a request

A request can name the service: "queen on spotify". `service_queries` gives
the texts to compare with a result, best first. Give it the title, the bare
name of the service and the phrases with a preposition in the language of the
request. The function reads no word files, so your provider keeps them and
selects the language. Capital letters make no difference. Another spelling that
is also a common phrase, such as "sound cloud", goes in with a preposition only.

```python
from mediavocab.text import service_queries

phrases = ["on spotify", "at spotify"]
assert service_queries("queen on spotify", "spotify", phrases) == ["queen"]
assert service_queries("spotify sessions", "spotify", phrases) == ["spotify sessions", "sessions"]
assert service_queries("spotify", "spotify", phrases) == []
```

## Testing

See `tests/models/test_protocols.py` for the canonical three-axis-gate
tests. Roll your provider's tests on top of `MetadataProvider` rather
than re-deriving the gate logic.

---
[← Text utilities](../text-utilities.md) · [Home](../index.md) · [Classifying scraped content →](classifying-scraped-content.md)
