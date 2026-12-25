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
| `Work` has one country field. `production_country`, `publication_country`, `broadcaster_country` and `COUNTRY_SLOT_FOR` are gone. | `ValidationError: Work has no production_country: give country='US'`. An empty old name, or one equal to `country`, is dropped. | Read and give `country`. |
| `Work` and `Signals` keep a country as its ISO 3166-1 code. | A value that is no country becomes empty: `'Europe' is not a country: left empty`. | Give a code or a country name. Put other text in `extra`. |
| `Work`, `Release`, `Entity`, `Credit` and the models inside them refuse a field that they do not have. | `ValidationError: Extra inputs are not permitted` | Put the value in `extra`. |
| `Work`, `Release`, `Entity`, `Credit` and `Signals` check each assignment. | `ValidationError` at the assignment | Assign a value of the field type. |
| A negative runtime is refused. | `Work` raises. `Signals` leaves it empty and logs a warning. | Give `None` for an unknown runtime. |
| `mediavocab.text.RUNTIME_TOLERANCE_S` and `all_cuts` are gone. | `AttributeError` or `ImportError` | Use `RUNTIME_HASH_QUANTUM_S` and `derived_from`. |
| `compare_signals` reports `content_form`. | A trailer and the film give a conflict. | Compare `content_form` only when you need both forms as one. |
| `ExternalIds.from_dict` holds each ID one time. | `to_dict` gives `anilist_id` and `tmdb_movie`, not also `anilist` and `tmdb`. | Read the field name. |

An assignment takes about 1.4 µs more than without the check.

## Hashes

`NORMALISE_TITLE_VERSION` is 3. Compare a stored `work_hash`, `release_hash`
or `signal_hash` only with a hash of the same version. These records get
another hash:

- a music `Work` that has an artist;
- a title, an edition or a source format that
  [the stability policy](stability.md#title-normalisation-version) lists;
- a `country` or a `region` that is no country, or a spelling that the ISO
  tables add.

`work_hash` is a fingerprint of the identity fields, not an ID. It changes when
a record learns one of them. Store your own ID.

## Consumer versions

Use at least these versions with mediavocab 4.0.

| Package | Version |
|---|---|
| media-archivist | 0.32.5a1 |
| metadatarr | 1.0.19a1 |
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

- A dump of a 3.x model loads, unless it holds a value that 4.0 refuses: a
  filled old country name that differs from `country`, an unknown field or a
  negative `Work` runtime. The error names the field.
- media-archivist 0.32.5a1 converts its database at the first run. The records
  keep their IDs. It keeps a copy of each old file beside the new one, with the
  suffix `.before-permanent-ids.bak` or `.before-title-version-3.bak`. A row
  that a provider names a trailer, when the row does not, goes to quarantine
  and stays listed in its record.
- To go back to 3.x, install mediavocab 3.x. media-archivist 0.32.4a1 reads a
  converted database and keeps every ID. An older media-archivist needs the
  copies: rename them over their files, as
  [its database docs](https://github.com/LeMetadatarr/media-archivist/blob/dev/docs/canonical.md)
  describe. Work done after the copies is not in them.
- A program that stores hashes must compute them again from the source fields.

---
[← Stability policy](stability.md) · [Home](README.md) · [Migrating to 1.0 →](migration-1.0.md)
