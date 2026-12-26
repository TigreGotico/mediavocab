# Write a metadata provider
<!-- agent-hint
covers: the provider contract
source: mediavocab/models/protocols.py
generated: no
verify: python -m pytest -q tests/test_docs_examples.py
see: ../index.md
-->

A *provider* is a class that answers a `Signals` query from one source: a web catalogue, a
local file index or a device registry. mediavocab gives the base class. It has no registry:
a resolver package, such as metadatarr, calls the providers.

This provider answers from a list in memory. It runs as it is.

```python
from typing import ClassVar, Optional, Set

from mediavocab import (
    ExternalIds, MediaType, MetadataProvider, PlaybackType, ProviderMatch, Signals,
)
from mediavocab.models.signals import compare_signals, match_quality

SHOWS = [{"name": "The Office", "premiered": 2005, "id": 526, "imdb": "tt0386676"}]


class ShowProvider(MetadataProvider):
    name: ClassVar[str] = "shows"
    media: ClassVar[Set[MediaType]] = {MediaType.EPISODIC_SERIES}
    playback_type: ClassVar[Set[PlaybackType]] = {PlaybackType.VIDEO}

    def is_available(self) -> bool:
        return True     # check here for a key or a library that you need

    def lookup(self, signals: Signals) -> Optional[ProviderMatch]:
        if not self.matches(signals):
            return None
        for show in SHOWS:                      # a real provider asks its source here
            found = Signals.as_observation(
                title=show["name"], year=show["premiered"], medium=MediaType.EPISODIC_SERIES)
            if not compare_signals(signals, found):
                return ProviderMatch(
                    provider=self.name,
                    confidence=match_quality(signals, found),
                    signals=found,
                    external_ids=ExternalIds(tvmaze=show["id"], imdb=show["imdb"]),
                )
        return None


query = Signals.as_query(title="the office", medium=MediaType.EPISODIC_SERIES)
match = ShowProvider().lookup(query)
print(match.signals.year, match.confidence)     # 2005 1.0
print(ShowProvider().lookup(Signals(title="The Office", medium=MediaType.MOVIE)))   # None
```

For an episode, `signals.series_title` names the series. Filter your source with it, and set it on the
signals that you return, so that `compare_signals` can refuse an episode of another series. A query
with the series name as `title` finds the series record, not the episode.

## 1. Declare what you handle

The three class variables say which queries your provider takes. An empty set takes all.

| Variable | Compared with |
| :--- | :--- |
| `media` | `signals.medium` |
| `playback_type` | `signals.playback_type` |
| `genre_filter` | `signals.content_genres` |

`matches` is true when each set that is not empty accepts the query. A query without a
`medium` or a `playback_type` passes those two. A provider with a `genre_filter` takes only a
query that has one of its genres. Use genre names from `mediavocab.taxonomy.genre`: another
name logs a warning.

## 2. Write `is_available` and `lookup`

Both are abstract: a class without them raises `TypeError` when you make it. `lookup` gives one
`ProviderMatch` or `None`. `confidence` is from 0 to 1. Compare what your source says with the
query, as above, so that a namesake is not an answer.

## 3. Re-emit your beliefs as `Signals`

The same `Signals` shape carries three lifecycle roles: use the
constructors to be explicit:

- `Signals.as_query(**kwargs)`: query built by the caller before dispatch.
- `Signals.as_observation(**kwargs)`: your provider's belief about the Work.
- `signals.as_result()`: the merged consensus produced by the consolidator.

Put in `aka` only other names of this one work. The name of its series, its
franchise or a part of it is not one: a record with that name in `aka` agrees
with a record of the whole series.

In `lookup`, use `Signals.as_observation(...)` to fill the fields you can
derive from your source. The consolidator runs `compare_signals(ours, theirs)`
across providers and drops conflicts. Non-overlap is treated as agreement (a
missing value is *unknown*, not contradictory).

A resolver that drops an answer says why in a `ResolutionConflict`:

```python
from mediavocab import ResolutionConflict

ours = Signals(title="The Office", year=2005, medium=MediaType.EPISODIC_SERIES)
theirs = Signals(title="The Office", year=2001, medium=MediaType.EPISODIC_SERIES)
dropped = ResolutionConflict(provider="other", against="shows", fields=compare_signals(ours, theirs))
assert [c.signal for c in dropped.fields] == ["year"]
```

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
- **Rounding a runtime.** Give the runtime that your source gives. The comparison has its
  own tolerance.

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
[← Store records](storing.md) · [Home](../index.md) · [Classifying scraped content →](classifying-scraped-content.md)
