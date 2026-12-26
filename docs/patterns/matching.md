# Match two records
<!-- agent-hint
covers: decide if two records describe one work, find candidates and join records
source: mediavocab/text/compare.py, mediavocab/models/signals.py
generated: no
verify: python -m pytest -q tests/test_docs_examples.py
see: storing.md, ../text-utilities.md
-->

Two sources describe a work in different ways. This page shows how to find the candidates,
decide, and join the records that describe one work.

```python
from mediavocab import MediaType, Work
from mediavocab.models.signals import compare_signals, signals_from
from mediavocab.text import match_keys

mine = Work(title="The Office", media_type=MediaType.EPISODIC_SERIES, year=2005, country="US")
theirs = Work(title="The Office", media_type=MediaType.EPISODIC_SERIES, year=2001, country="GB")
partial = Work(title="The Office", media_type=MediaType.EPISODIC_SERIES, runtime=1320)

print(match_keys(mine) & match_keys(theirs))       # {'episodic_series:office'}
print([c.signal for c in compare_signals(signals_from(mine), signals_from(theirs))])    # ['year', 'country']
print([c.signal for c in compare_signals(signals_from(mine), signals_from(partial))])   # []
```

## 1. Find the candidates

`match_keys` gives one key for each known title of a record: the media type and the
normalised title without a leading English article ("the", "a", "an"). Records that share a
key are candidates. A key does not say that two records are one work: here the two series share
a key. The key holds the media type, so a book and an audiobook of one title share no key.

A missing key does not say that they are two works. "Office, The" gives another key than
"The Office". Fill `aka` with the other titles that you know, and search by an outside ID too.

## 2. Decide

`compare_signals` gives the fields that disagree. An empty list is a match. A field that one
record does not have is unknown, not a conflict. So a record with little data matches many
records: look at how many candidates match before you take one.

No function compares `external_ids`. Two films with the title "Film" and the IMDB IDs `tt1`
and `tt2` give no conflict, and `merge` keeps `tt1` only. Different IDs from one catalogue are
two works: compare the IDs yourself, and do not merge such records.

```python
def other_ids(a, b):
    return any(a.external_ids[k] != b.external_ids[k] for k in a.external_ids.keys() & b.external_ids.keys())

one = Work(title="Film", media_type=MediaType.MOVIE, external_ids={"imdb": "tt1"})
two = Work(title="Film", media_type=MediaType.MOVIE, external_ids={"imdb": "tt2"})
print(compare_signals(signals_from(one), signals_from(two)), other_ids(one, two))    # [] True
```

`signals_from` gives the `Signals` of a `Work`, with the artist from its credits.

| Function | Input | Gives |
| :--- | :--- | :--- |
| `compare_signals` | two `Signals` | the fields that disagree, with the artist |
| `compare` | two `Work` | the fields that disagree, **without** the artist and `aka` |
| `score` | two `Work` | a likeness from 0 to 1, **without** the artist |
| `match_quality` | two `Signals` | a likeness from 0 to 1 by title, year, media type and series |

Use `compare_signals` to decide. `compare` reads the two main titles only. `score` compares
the main title of each record with all titles of the other. Both take two songs of one title
by two artists as equal:

```python
from mediavocab import Credit, EntityKind, EntityRef, RelationRole
from mediavocab.text import compare

def song(artist):
    return Work(title="Imagine", media_type=MediaType.MUSIC, credits=[Credit(
        entity=EntityRef(name=artist, kind=EntityKind.PERSON),
        relation_role=RelationRole.PERFORMER)])

a, b = song("John Lennon"), song("Eva Cassidy")
print(compare(a, b))                                                        # []
print([c.signal for c in compare_signals(signals_from(a), signals_from(b))])    # ['artist']
```

## 3. Join

`merge` makes one `Work` from records of one work. It raises `IdentityConflict` for records
that disagree. It does not know the subtitle exception of `compare_signals`, so for a book it
can raise after an empty list. With `strict=False` it keeps the first value and logs a warning.
It logs a warning for a dropped external ID of one kind too; an equal line comes once in a
process.
Of two titles that `compare` takes as equal, it keeps the longest, and the first when only the
case differs. It leaves out the spaces at the ends. Of two titles of one work
that differ, it keeps the longest, and `aka` keeps the other.

```python
from mediavocab.text import IdentityConflict, merge

joined = merge(mine, partial)
print(joined.year, joined.runtime)      # 2005 1320.0

try:
    merge(mine, theirs)
except IdentityConflict as error:
    print(error)                        # identity conflict on 'year', 'country': [2005, 2001]
```

`merge_all` takes a list. `MergeStrategy` sets how `title` and `edition` are chosen.

```python
from mediavocab.text import MergeStrategy, merge_all

records = [Work(title="Alien", media_type=MediaType.MOVIE, edition="Final Cut"),
           Work(title="Alien", media_type=MediaType.MOVIE, year=1979)]
whole = merge_all(records)
print(whole.year, whole.edition)        # 1979 Final Cut

longest = MergeStrategy(edition_strategy="longest")
cuts = [Work(title="Alien", media_type=MediaType.MOVIE, edition=e) for e in ("Cut", "Final Cut")]
print(merge_all(cuts, strategy=longest, strict=False).edition)      # Final Cut
```

`MergeStrategy` also sets which source is read first. Give one name of a source for each record. Names compare
exactly, and case and spaces count. `title_strategy` stays "longest", so in `merge_all` the preferred title wins only
with `title_strategy="first"`. `merge_releases` takes the title of the preferred work. It keeps the lists of the first
work, and takes `region_locked` with `regions_available` in the priority order:

```python
tmdb_first = MergeStrategy(provider_priority=["tmdb", "imdb"])
print(merge_all(cuts, strategy=tmdb_first, strict=False, providers=["imdb", "tmdb"]).edition)  # Final Cut
```

See
[Text utilities](../text-utilities.md) for all rules of these functions, and
[Quality and release ranking](quality-and-ranking.md) for `score_breakdown`.

---
[← Benchmarks](../benchmarks.md) · [Home](../index.md) · [Store records →](storing.md)
