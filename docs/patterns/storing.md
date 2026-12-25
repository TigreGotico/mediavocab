# Store records
<!-- agent-hint
covers: what to store, why a hash is not an ID, and how to read stored records
source: mediavocab/text/compare.py, mediavocab/models/signals.py
generated: no
verify: python -m pytest -q tests/test_guide_examples.py
see: matching.md, ../stability.md
-->

This page shows what a program stores so that it can find a record again.

**Give each record your own permanent ID.** A hash of mediavocab is a fingerprint of the
fields of one record. It changes when the record learns a field, so it is not an ID.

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

## What each value is for

| Value | Use it to | Do not use it to |
| :--- | :--- | :--- |
| your ID | name the record, and link to it | |
| `external_ids` | find the same work in another catalogue | |
| `match_keys` | find candidates for a new record | decide: [compare](matching.md) them |
| `work_hash`, `release_hash`, `signal_hash` | see that the hashed fields are equal | name a record |

## When the rules change

`NORMALISE_TITLE_VERSION` is the version of the rules that clean titles and other text.
Compare two hashes only when their versions are equal. When the version that you stored is
older, compute the keys and the hashes again from the stored fields. The
[stability policy](../stability.md#title-normalisation-version) lists what changes.

## Read stored records

The models raise a validation error for a field name that they do not know. Put your own
data in `extra`. [Migrating to 4.0](../migration-4.0.md) tells which stored records of
version 3 do not load.

---
[← Match two records](matching.md) · [Home](../README.md)
