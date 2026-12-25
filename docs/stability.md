# Stability policy
<!-- agent-hint
covers: what stays stable within a major version and the tests that enforce it
source: mediavocab/__init__.py
generated: no
verify: python -c 'import glob, os, re, sys; sys.path.insert(0, "."); from tests.test_public_api import FROZEN_MODEL_FIELDS as F; t=open("docs/stability.md", encoding="utf-8").read().split("\n-" + "->\n", 1)[1]; bad=[p for p in re.findall(r"tests/[\w/]+(?:\.py)?", t) if not os.path.exists(p)] + [n for n in re.findall(r"\btest_\w+", t) if not os.path.exists("tests/%s.py" % n)]; r=re.search(r"Model field names \((.*?)\)", t)[1]; bad+=set(re.findall(r"`(\w+)`", r)) ^ set(F); assert not bad, bad' && python -m pytest -q tests/test_public_api.py tests/test_hash_stability_pins.py
see: migration-4.0.md
-->

mediavocab is the single source of truth for a fleet of consumer packages.
Identity hashes get persisted. Enums and fields get imported. A silent break
here rots data and crashes consumers, one repo at a time. This policy plus the
tests that enforce it make breakage **detectable and deliberate**.

## What is frozen

A major version freezes these contracts, and the suite enforces them:

| Contract | Enforced by |
|---|---|
| Public exports (`mediavocab.__all__`) | `tests/test_public_api.py` |
| Enum members: name **and** string value | `tests/test_public_api.py` |
| Model field names (`Work`, `Release`, `Entity`, `EntityRef`, `ExternalIds`, `Signals`, `Credit`) | `tests/test_public_api.py` |
| `work_hash` / `release_hash` digests for canonical inputs | `tests/test_hash_golden.py` |
| Which fields feed each hash | `tests/test_hash_stability_pins.py` |
| Serialize → deserialize preserves identity | `tests/test_serialization_roundtrip.py` |
| The converter of each installed consumer imports + converts | `tests/contract/` |

Removing or renaming any frozen thing fails the suite. Adding is always allowed
(additions are non-breaking).

## Title normalisation version

`NORMALISE_TITLE_VERSION` is 3 (specification §6.1). A stored `work_hash`,
`release_hash` or `signal_hash` is comparable only with a hash of the same
version. Each item below gives a different hash in version 2 and version 3.

- A title text where "ft" or "ft." comes before a fort: Benning, Bragg,
  Knox, Laramie, Lauderdale, McHenry, Sumter, Ticonderoga or Worth, after a
  comma or one of an, around, for, in, into, on, outside, to or via. The words
  stay: "Hello, Ft. Bragg" is "hello ft bragg". "By Ft. Bragg" is still a
  credit. After at, from, of, near, the, a or little, the words stayed in
  version 2 already.
- A title text where "ft." comes after a word and a one-digit number or a
  year. It is a credit: "Levels 2 ft. X" is "levels 2". It stays a length if
  the word before the number is a, an, at, ft, from, little, near, of or the.
  It also stays a length if the next word is above, apart, away, below, deep,
  down, from, high, in, into, long, man, of, off, on, over, tall, under, up,
  wide or woman.
- A title text that starts with a platform tag and keeps only a number
  without it: "[PS2] 1917" is "1917".
- An `edition` or a `source_format` that holds a space, a sign or brackets.
  "Director's Cut" is "directorscut". A dot between two digits and a "+"
  after a digit stay: "v1.1" is not "v11", "HDR10+" is not "HDR10".
- A `work_hash` or `release_hash` of a music Work that has an artist.
- A `country` that is no country. It hashes as empty. A `region` that is no
  country keeps its hash.
- A `country` "England", "Scotland", "Wales", "Northern Ireland" or "Britain"
  (`GB`), "Kosovo" or `XKX` (`XK`), and `XC` or `XG`.
- A `country` or a `region` in a spelling that version 3 adds to the ISO
  tables, for example "Bahamas, The" or "Deutschland".
- A `signal_hash` of Signals with a negative runtime.

Each item below gives a different hash in version 1 and in a later version.

- Title texts (`title`, `series_title`, `edition`, `source_format`,
  `Signals.artist`) that hold "ft", "feat" or "featuring" as part of the title.
- Title texts that are only bracketed text or signs, or that start with a
  bracket and keep only a number without it.
- Title texts with combining marks in a script other than Latin, Greek,
  Cyrillic, Arabic or Hebrew.
- A language stored as a known three-letter code or English name. It hashes
  as the two-letter code.
- A country or region stored as a known three-letter code or English name,
  or as "UK". It hashes as the two-letter code.
- A `signal_hash` whose `edition` or `source_format` holds accents.
- A `signal_hash` of Signals whose `content_form` is set and is not `primary`.

The ISO tables in `mediavocab/text/_iso_data.py` feed the hashes. In this
version, each language or country spelling that the tables do not hold keeps
its own text. A change of the tables needs a new `NORMALISE_TITLE_VERSION`. A
test pins a digest of each set of tables.

`Work.from_signals()` copies `content_form`, which is a `work_hash` input. A
consumer that stores hashes must compute them again from the source fields.

## Making a change

- **Additive** (new enum member, new field, new export, new consumer): land it.
  No frozen contract is violated. The snapshot tests pass unchanged.
- **Breaking** (remove/rename an export, enum member, or field. Change a hash
  input or normalisation): only on a **major** version bump. It must:
  1. update the frozen golden in the failing test, *consciously*, in the same change;
  2. land an entry in the migration guide of that major, for example [`migration-4.0.md`](migration-4.0.md);
  3. where feasible, ship a deprecation first: keep the old name as an alias that
     emits `DeprecationWarning` for one minor cycle before removal.

A red `test_public_api` / `test_hash_golden` is the system telling you a change
is breaking. Never edit a golden purely to silence it: that re-introduces the
exact silent-removal failure mode these tests exist to stop.

## The consumer contract

`tests/contract/` runs the conversion layer of each registered consumer against
this checkout. A consumer that fails here shows that a change breaks it. A
consumer that is not installed is skipped, and the CI of this repository does
not install the consumers. Install them to run the check:

```bash
uv pip install --prerelease=allow -e ../radiosoma ../tunein ../tutubo ../nuvem_de_som ../audiobooker ...
pytest tests/contract -q
```

Add a row to `tests/contract/adapters.py::CONSUMERS` when a new package converts
to mediavocab.

---
[← mediavocab: Formal Specification](mediavocab_spec.md) · [Home](index.md) · [Migrating to 4.0 →](migration-4.0.md)
