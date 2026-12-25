# Match two records
<!-- agent-hint
covers: decide if two records describe one work, find candidates and join records
source: mediavocab/text/compare.py, mediavocab/models/signals.py
generated: no
verify: python -m pytest -q tests/test_guide_examples.py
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
normalised title without a leading article. Records that share a key are candidates. A key
does not say that two records are one work: here the two series share a key.

A missing key does not say that they are two works. "Office, The" gives another key than
"The Office". Fill `aka` with the other titles that you know, and search by an outside ID too.

## 2. Decide

`compare_signals` gives the fields that disagree. An empty list is a match. A field that one
record does not have is unknown, not a conflict. So a record with little data matches many
records: look at how many candidates match before you take one.

`signals_from` gives the `Signals` of a `Work`, with the artist from its credits.

| Function | Input | Gives |
| :--- | :--- | :--- |
| `compare_signals` | two `Signals` | the fields that disagree, with the artist |
| `compare` | two `Work` | the fields that disagree, **without** the artist |
| `score` | two `Work` | a likeness from 0 to 1, **without** the artist |
| `match_quality` | two `Signals` | a likeness from 0 to 1 by title, year and media type |

For music, use `compare_signals`. `compare` and `score` take two songs of one title by two
artists as equal:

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
that disagree. With `strict=False` it keeps the first value and logs a warning.

```python
from mediavocab.text import IdentityConflict, merge

joined = merge(mine, partial)
print(joined.year, joined.runtime)      # 2005 1320.0

try:
    merge(mine, theirs)
except IdentityConflict as error:
    print(error)                        # identity conflict on 'year', 'country': [2005, 2001]
```

`merge_all` takes a list. `MergeStrategy` sets how `title` and `edition` are chosen. See
[Text utilities](../text-utilities.md) for all rules of these functions, and
[Quality and release ranking](quality-and-ranking.md) for `score_breakdown`.

---
[← Writing a metadata provider](writing-a-provider.md) · [Home](../README.md) · [Store records →](storing.md)
