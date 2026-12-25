# Migrating to 4.0
<!-- agent-hint
covers: what breaks in 4.0, how to see it, the smallest change, the consumer versions and stored data
source: mediavocab/__init__.py
generated: no
verify: python -c 'import contextlib; from mediavocab import *; from mediavocab.text import merge; from mediavocab.models.signals import compare_signals; W=lambda **k: Work(title="Dune", media_type=MediaType.MOVIE, **k); ok=[]; calls=[lambda: W(production_country="US"), lambda: W(yaer=1984), lambda: W(runtime=-5), lambda: merge(W(year=1984), W(year=2021))]; exec("for call in calls:\n with contextlib.suppress(ValueError):\n  call(); ok.append(call)"); assert not ok and merge(W(year=1984), W(year=2021), strict=False).year == 1984 and W(country="Europe").country == "" and W(production_country="", country="US").country == "US" and Signals(runtime=-5).runtime is None and [c.signal for c in compare_signals(Signals(title="Dune"), Signals(title="Dune", content_form=ContentForm.TRAILER))] == ["content_form"] and list(ExternalIds.from_dict({"anilist": "5"}, MediaType.EPISODIC_SERIES).to_dict()) == ["anilist_id"]'
see: stability.md
-->

**Update media-archivist first.** Use media-archivist 0.32.5a1 or later. An
older media-archivist with mediavocab 4.0 can lose IDs or split records of an
existing database. Then update mediavocab.

## What breaks

| Change | How you see it | Smallest change |
|---|---|---|
| `merge`, `merge_all` and `merge_releases` are strict by default. | `IdentityConflict: identity conflict on 'year': [1984, 2021]` | Give `strict=False`. The first value stays and a warning is logged. |
| `Work` has one country field. `production_country`, `publication_country`, `broadcaster_country` and `COUNTRY_SLOT_FOR` are gone. | `ValidationError: Work has no production_country: give country='US'`. A dump of 3.x with a country raises too. | Read and give `country`. Change stored dumps with [the code below](#dumps-of-3x). |
| `Work` and `Signals` keep a country as its ISO 3166-1 code. | A value that is no country becomes empty: `'Europe' is not a country: left empty`. | Give a code or a country name. Put other text in `extra`. |
| `Work`, `Release`, `Entity`, `Credit`, the models inside them, `Stream`, `License` and `Conflict` refuse a field that they do not have. | `ValidationError: Extra inputs are not permitted` | Put the value in `extra`. |
| `Work`, `Release`, `Entity`, `Credit` and `Signals` check each assignment. | `ValidationError` at the assignment | Assign a value of the field type. |
| A negative runtime is refused. | `Work` raises. `Signals` leaves it empty and logs a warning. | Give `None` for an unknown runtime. |
| `mediavocab.text.RUNTIME_TOLERANCE_S` and `all_cuts` are gone. | `AttributeError` or `ImportError` | Use `RUNTIME_HASH_QUANTUM_S` and `derived_from`. |
| `merge` refuses two pieces of music whose artists share no name and no external ID. | `IdentityConflict: identity conflict on 'artist'` | Give `strict=False`, or keep the two records. |
| `MergeStrategy` refuses a field that it does not have. | `ValidationError: Extra inputs are not permitted` | Remove the argument. |
| `compare_signals` reports `content_form`. | A trailer and the film give a conflict. | To take a trailer and its film as one, ignore a conflict whose `signal` is `content_form`. |
| `ExternalIds.from_dict` holds each ID one time. | `to_dict` gives `anilist_id` and `tmdb_movie`, not also `anilist` and `tmdb`. | Read the field name. |

`mediavocab.models.signals.RUNTIME_TOLERANCE_S` stays. It is another value,
5 seconds: the tolerance for two runtimes with no medium. Do not use it in
place of the removed name.

A dump of `Signals` that holds `series_title` does not load in a mediavocab
without the field: `ValidationError: Extra inputs are not permitted`. A dump
without a series loads. The changelog names the first version that has the
field.

`Work.from_signals` keeps `series_title`. For a work with a series, the
`work_hash` of the `Work` that it builds differs from the one that a
mediavocab without the field gives. A stored hash of such a `Work` does not
match it.

An assignment takes about 1 µs more than without the check, and about 2 µs
more on a `Release`.

## Dumps of 3.x

A dump of 3.x holds `production_country`, `publication_country` or
`broadcaster_country` and no `country`. 4.0 refuses one that has a value. Move
the value before you load the dump:

```python
def move_country(data):
    """Move each old country name of a 3.x dump to ``country``, at each depth."""
    if isinstance(data, list):
        return [move_country(item) for item in data]
    if not isinstance(data, dict):
        return data
    data = {key: value if key == "extra" else move_country(value) for key, value in data.items()}
    if "title" in data and "media_type" in data:
        for name in ("production_country", "publication_country", "broadcaster_country"):
            value = data.pop(name, "")
            if value:
                data["country"] = value
    return data
```

The function leaves `extra` as it is. When a record has two of the old names with different values,
the last of `production_country`, `publication_country` and `broadcaster_country` wins. Check such a
record by hand.

## Hashes

`NORMALISE_TITLE_VERSION` is 3. Compare a stored `work_hash`, `release_hash`
or `signal_hash` only with a hash of the same version. These records get
another hash:

- a music `Work` that has an artist;
- a title, an edition or a source format that
  [the stability policy](stability.md#title-normalisation-version) lists;
- a `country` that is no country, for example `Europe`, `XE` or `XW`. A
  `region` that is no country keeps its hash;
- a `country` "England", "Scotland", "Wales", "Northern Ireland", "Britain",
  "Kosovo", `XKX`, `XC` or `XG`;
- a `country` or a `region` in a spelling that the ISO tables add, for example
  "Bahamas, The" or "Deutschland";
- `Signals` with a negative runtime.

`work_hash` is a fingerprint of the identity fields, not an ID. It changes when
a record learns one of them. Store your own ID.

In an edition or a source format, a dot between two digits and a "+" after a
digit count: "v1.1" is not "v11", and "HDR10+" is not "HDR10".

## Consumer versions

Use at least these versions with mediavocab 4.0.

| Package | Version |
|---|---|
| media-archivist | 0.32.5a1 |
| metadatarr | 0.26.7a1 |
| radiosoma | 0.0.8a1 |
| tunein | 0.1.10a1 |
| nuvem-de-som | 1.0.8a1 |
| ovos-media-provider-pyradios | 0.0.1a14 |
| ovos-media-provider-radio-spain | 0.0.1a7 |
| ovos-media-provider-radio-tuga | 0.0.1a7 |

None of these packages sets an upper limit for mediavocab, so an installer can
put 4.0 beside an older release. An older release of the last six packages
gives an old country name, and `Work` raises.

## Stored data

- A pickle of a 3.x model is not supported. It can load without an error and
  fail later. Make it again from the source.
- A dump of a 3.x model loads, unless it holds a value that 4.0 refuses: a
  filled old country name, an unknown field or a negative `Work` runtime. The
  error names the field.
- media-archivist 0.32.5a1 converts its database at the first write. The
  records keep their IDs. It keeps a copy of each old file beside the new one,
  with the suffix `.before-permanent-ids.bak` or `.before-title-version-3.bak`.
  A row that a provider names a trailer, when the row does not, goes to
  quarantine and stays listed in its record.
- To go back to 3.x, install mediavocab 3.x. media-archivist 0.32.4a1 reads a
  converted database and keeps every ID. An older media-archivist needs the
  copies: follow the steps in
  [its database docs](https://github.com/LeMetadatarr/media-archivist/blob/dev/docs/canonical.md).
  Work done after the copies is not in them.
- A country that 4.0 emptied stays empty without the copies, until a provider
  gives it again.
- A program that stores hashes must compute them again from the source fields.

---
[← Stability policy](stability.md) · [Home](index.md) · [Migrating to 1.0 →](migration-1.0.md)
