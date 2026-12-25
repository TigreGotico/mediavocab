# Adult media
<!-- agent-hint
covers: how to model adult media
source: mediavocab/taxonomy/genre.py
generated: no
verify: python -c 'import enum, re, mediavocab as m, mediavocab.text, mediavocab.taxonomy as x; t=open("docs/patterns/adult-media.md", encoding="utf-8").read().split("\n-" + "->\n", 1)[1]; E={k: v for k, v in {**vars(x), **vars(m)}.items() if isinstance(v, type) and issubclass(v, enum.Enum)}; known={n for e in E.values() for n in e.__members__} | set(vars(m)) | set(vars(x.genre)) | set(vars(m.text)) | set(vars(m.models.external_ids)) | {"WARNING"}; bad=[(a, b) for a, b in re.findall(r"\b(\w+)\.([A-Z][A-Z_]+)\b", t) if a in E and b not in E[a].__members__]; bad+=[n for n in re.findall(r"\bGENRE_\w+|(?<=`)[A-Z][A-Z_]{2,}(?=`)", t) if n not in known]; assert not bad, bad' && python -m pytest -q tests/taxonomy/test_genre_constants.py
see: games.md
-->

Adult content fits the existing model with **no new types or enums**.
T1 (genre is not type) does the work: `GENRE_ADULT` is a content tag
applied across MediaTypes, not a type of its own.

- **Content flag**: `content_genres += [GENRE_ADULT]` on any Work, regardless
  of `MediaType`.
- **Scene vs feature**: a feature is a `Work` (`MediaType.MOVIE`). Scenes are
  Works with their own short runtime, collected as `Appearance` entries in
  the feature's `tracklist`. Identical to track-on-album.
- **Performer identity**: `Entity.aliases` for concurrent stage names. Multiple
  `Membership` records for time-sliced name periods (rare).
- **Studio / platform / self-publishing**: `EntityKind.ORGANISATION`. Subscription
  feeds (OnlyFans, Fansly) → `Entity` with platform-as-publisher. Per-clip
  posts get their own `Release` if individually addressable.
- **Hentai**: `MediaType` is `EPISODIC_SERIES` or `MOVIE`.
  `content_genres = [GENRE_ANIME, GENRE_ADULT]`.
- **`external_ids` keys**: `iafd`, `adultfilmdatabase` (constants in
  `mediavocab.models.external_ids`).

---
[← Independent creators, YouTube, AI-generated content](independent-creators.md) · [Home](../index.md) · [Reader-paced and user-paced content →](reader-paced-content.md)
