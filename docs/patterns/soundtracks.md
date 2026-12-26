# Soundtracks
<!-- agent-hint
covers: how to link a soundtrack to its film
source: mediavocab/taxonomy/relation.py
generated: no
verify: python -c 'import enum, re, mediavocab as m, mediavocab.text, mediavocab.taxonomy as x; t=open("docs/patterns/soundtracks.md", encoding="utf-8").read().split("\n-" + "->\n", 1)[1]; E={k: v for k, v in {**vars(x), **vars(m)}.items() if isinstance(v, type) and issubclass(v, enum.Enum)}; known={n for e in E.values() for n in e.__members__} | set(vars(m)) | set(vars(x.genre)) | set(vars(m.text)) | set(vars(m.models.external_ids)) | {"WARNING"}; bad=[(a, b) for a, b in re.findall(r"\b(\w+)\.([A-Z][A-Z_]+)\b", t) if a in E and b not in E[a].__members__]; bad+=[n for n in re.findall(r"\bGENRE_\w+|(?<=`)[A-Z][A-Z_]{2,}(?=`)", t) if n not in known]; assert not bad, bad' && python -m pytest -q tests/taxonomy/test_work_relation_kind.py
see: motion-comics.md
-->

A soundtrack is a `MUSIC` Work that points at the film / game / drama it
was composed or compiled for. The link is unidirectional from the
soundtrack outward (the film does not carry a "has soundtrack" pointer:
consumers query the relation index by `target.work_hash`).

## Four canonical patterns

The examples link these works:

```python
from mediavocab import (
    Appearance, MediaType, VariantKind, Work, WorkRelation, WorkRelationKind,
)

blade_runner = Work(title="Blade Runner", media_type=MediaType.MOVIE, year=1982)
pulp_fiction = Work(title="Pulp Fiction", media_type=MediaType.MOVIE, year=1994)
misirlou = Work(title="Misirlou", media_type=MediaType.MUSIC, year=1962)
jungle_boogie = Work(title="Jungle Boogie", media_type=MediaType.MUSIC, year=1973)
```

1. **Original score** (composed for the work):
   ```python
   score = Work(
       title="Blade Runner (Original Motion Picture Soundtrack)",
       media_type=MediaType.MUSIC, year=1982,
       country="GB",
       relations=[WorkRelation(
           kind=WorkRelationKind.SOUNDTRACK_FOR,
           target=blade_runner,            # the MOVIE Work
       )],
   )
   ```

2. **Compilation soundtrack** (licensed tracks compiled for a film):
   the soundtrack album is a `MUSIC` Work whose `tracklist` Appearances
   are existing music Works. The album→film link is still
   `WorkRelation(SOUNDTRACK_FOR)`:
   ```python
   pulp_fiction_ost = Work(
       title="Pulp Fiction: Music from the Motion Picture",
       media_type=MediaType.MUSIC, year=1994,
       variant_kind=VariantKind.COMPILATION,
       tracklist=[
           Appearance(work=misirlou, position=1),
           Appearance(work=jungle_boogie, position=2),
       ],
       relations=[WorkRelation(kind=WorkRelationKind.SOUNDTRACK_FOR,
                               target=pulp_fiction)],
   )
   ```

3. **Game soundtrack**: same shape as (1) or (2). Target is a `GAME` Work.

4. **Audio drama / audiobook score**: rare: separate score Work with
   `SOUNDTRACK_FOR` pointing at an `AUDIO_DRAMA` or `AUDIOBOOK` Work.

## Why a `WorkRelation`, not a `Credit`?

A `Credit` records *who participated in this Work*. A soundtrack is a
**different Work** that *relates to another Work*. `RelationRole.COMPOSER`
on the composer's credit is set on the score Work (the composer
participated in the score, not in the film itself).

---
[← Playlists, anthologies, and live-streamer channels](playlists-and-channels.md) · [Home](../index.md) · [Games →](games.md)
