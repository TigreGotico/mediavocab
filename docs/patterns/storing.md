# Store records
<!-- agent-hint
covers: what to store, why a hash is not an ID, and how to read stored records
source: mediavocab/text/compare.py, mediavocab/models/signals.py
generated: no
verify: python -m pytest -q tests/test_docs_examples.py
see: matching.md, ../stability.md
-->

This page shows what a program stores so that it can find a record again.

**Give each record your own permanent ID.** A hash of mediavocab is a fingerprint of the
fields of one record. It changes when the record learns an identity field, such as the year, so it is not an ID.

```python
import uuid

from mediavocab import MediaType, Work
from mediavocab.text import NORMALISE_TITLE_VERSION, match_keys, merge, work_hash

first = Work(title="Blade Runner", media_type=MediaType.MOVIE)
later = merge(first, Work(title="Blade Runner", media_type=MediaType.MOVIE, year=1982))
print(work_hash(first) == work_hash(later))     # False

row = {
    "id": str(uuid.uuid4()),                    # yours, and it does not change
    "keys": sorted(match_keys(later)),          # an index that finds candidates
    "fingerprint": work_hash(later),            # did the identity fields change?
    "version": NORMALISE_TITLE_VERSION,         # the rules that made keys and hash
    "work": later.model_dump(mode="json"),
}
stored = Work.model_validate(row["work"])
print(stored == later, row["keys"])             # True ['movie:blade runner']
```

## Add a new record

1. Find the rows that share a key with the new record.
2. Drop each row that is another work: `compare_signals` gives a conflict, or an external ID differs.
   `compare_signals` reads `series_title`, so the pilots of "Lost" and of "The Office" stay apart. A
   country or a year in brackets counts when both series names have one: "The Office (UK)" and "The
   Office (US)" are two series. "The Office (US)" and "The Office" are one name, so give the country or the
   year in both records. Two years that are one apart count as one. Give a country as US, UK, GB,
   AU, NZ, CA or its name in full. Two names of one series that do not
   match, such as "Star Trek: TNG" and "Star Trek: The Next Generation", give two rows, even when both
   records have the same `imdb` ID. Write each series name in one form before you store the record.
3. No row is left: add the record with a new ID.
4. One row is left: `merge` the two, keep the ID, and write the keys and the hash again.
5. More than one row is left, or `merge` raises: do not choose without more data.

`add` stores nothing when it answers "ask".

A record without a year joins the only candidate that is there at that time. So the rows depend on
the order of the input. Take "The Thing" of 1951, of 1982 and of no year. The record without a year
and the first film of the input become one row, so the row gets the year of that film. When both
films are stored before it, `add` answers "ask".

```python
import json

from mediavocab.models.signals import compare_signals, signals_from
from mediavocab.text import IdentityConflict

def save(work, ident=None):
    return {"id": ident or str(uuid.uuid4()), "keys": sorted(match_keys(work)),
            "fingerprint": work_hash(work), "version": NORMALISE_TITLE_VERSION,
            "work": work.model_dump(mode="json")}

def same_work(row, new):
    old = Work.model_validate(row["work"])
    shared = old.external_ids.keys() & new.external_ids.keys()
    return (bool(set(row["keys"]) & match_keys(new))
            and all(old.external_ids[k] == new.external_ids[k] for k in shared)
            and not compare_signals(signals_from(old), signals_from(new)))

def add(rows, new):
    found = [n for n, row in enumerate(rows) if same_work(row, new)]
    if not found:
        rows.append(save(new))
        return "added"
    if len(found) > 1:
        return "ask"
    row = rows[found[0]]
    try:
        joined = merge(Work.model_validate(row["work"]), new)
    except IdentityConflict:
        return "ask"
    rows[found[0]] = save(joined, row["id"])
    return "merged"

rows = []
print(add(rows, first), add(rows, later), len(rows))     # added merged 1
text = json.dumps(rows[0])                               # a row is plain JSON
print(Work.model_validate(json.loads(text)["work"]).year)    # 1982
```

## What each value is for

| Value | Use it to | Do not use it to |
| :--- | :--- | :--- |
| your ID | name the record, and link to it | |
| `external_ids` | find the same work in another catalogue | |
| `match_keys` | find candidates for a new record | decide: [compare](matching.md) them |
| `work_hash`, `release_hash`, `signal_hash` | see that the hashed fields are equal | name a record |

## Read stored records

The models raise a validation error for a field name that they do not know. Put your own
data in `extra`. A dump of version 3 can hold values that do not load:
[convert it](../migration-4.0.md#dumps-of-3x) before you compute keys and hashes from it.

## When the rules change

`NORMALISE_TITLE_VERSION` is the version of the rules that clean titles and other text.
Compare two hashes only when their versions are equal. When the version that you stored is
older, compute the keys and the hashes again from the stored fields. The
[stability policy](../stability.md#title-normalisation-version) lists what changes.

---
[← Match two records](matching.md) · [Home](../index.md) · [Write a metadata provider →](writing-a-provider.md)
