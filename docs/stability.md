# Stability policy
<!-- agent-hint
covers: what stays stable within a major version and the tests that enforce it
source: mediavocab/__init__.py
generated: no
verify: python -c 'import glob, os, re, sys; sys.path.insert(0, "."); from tests.test_public_api import FROZEN_MODEL_FIELDS as F; t=open("docs/stability.md", encoding="utf-8").read().split("\n-" + "->\n", 1)[1]; bad=[p for p in re.findall(r"tests/[\w/]+(?:\.py)?", t) if not os.path.exists(p)] + [n for n in re.findall(r"\btest_\w+", t) if not os.path.exists("tests/%s.py" % n)]; r=re.search(r"Model field names \((.*?)\)", t)[1]; bad+=set(re.findall(r"`(\w+)`", r)) ^ set(F); assert not bad, bad' && python -m pytest -q tests/test_public_api.py tests/test_hash_stability_pins.py
see: migration-1.0.md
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

`NORMALISE_TITLE_VERSION` is 2 (specification §6.1). A stored `work_hash`,
`release_hash` or `signal_hash` is comparable only with a hash of the same
version. Version 1 and version 2 give different hashes when:

- a `title`, `series_title`, `edition`, `source_format` or `Signals.artist`
  holds "ft", "feat" or "featuring" that version 2 reads as part of the title;
- one of these texts consists only of bracketed text or signs, or starts with
  a bracket and keeps only a number without it;
- one of these texts holds combining marks in a script other than Latin,
  Greek, Cyrillic, Arabic or Hebrew;
- a `language` or `audio_language` is a known three-letter code or English
  name ("eng", "English"), which hashes as the two-letter code;
- `Signals.content_form` is set and is not `primary`.

`Work.from_signals()` copies `content_form`, which is a `work_hash` input. A
consumer that stores hashes must compute them again from the source fields.

## Making a change

- **Additive** (new enum member, new field, new export, new consumer): land it.
  No frozen contract is violated. The snapshot tests pass unchanged.
- **Breaking** (remove/rename an export, enum member, or field. Change a hash
  input or normalisation): only on a **major** version bump. It must:
  1. update the frozen golden in the failing test, *consciously*, in the same change;
  2. land an entry in [`migration-1.0.md`](migration-1.0.md) (or the next major's guide);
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
[← Text utilities](text-utilities.md) · [Home](README.md) · [Migrating to 1.0 →](migration-1.0.md)
