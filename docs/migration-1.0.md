# Migrating to 1.0
<!-- agent-hint
covers: the removals and renames of 1.0
source: mediavocab/__init__.py
generated: no
verify: python -c 'import re, sys, mediavocab as m, mediavocab.text, mediavocab.models.work, mediavocab.taxonomy.genre; t=open("docs/migration-1.0.md", encoding="utf-8").read().split("\n-" + "->\n", 1)[1]; M=[v for k, v in sys.modules.items() if k.split(".")[0] == "mediavocab"]; has=lambda n: any(hasattr(o, n) for o in M) or n in m.Work.model_fields; sec=lambda h: re.findall(r"^\| (`.*?) \| (.*) \|$", t.split("## " + h)[1].split("\n## ")[0], re.M); names=lambda s: re.findall(r"`(?:\w+\.)*(\w+)(?:\(\))?`", s); bad=[n for a, b in sec("Removed") + sec("Never existed") for n in names(a) if n != "work" and has(n)]; bad+=[n for h in ("Removed", "Changed") for a, b in sec(h) for n in names(b) if not has(n) and n not in ("extra", "country")]; bad+=[n for n in names(sec("Never existed")[0][1]) if n not in ("programme_format", "Work") and n not in m.ProgrammeFormat.__members__]; assert len(sec("Removed")) == 6 and not bad, bad' && python -m pytest -q tests/test_public_api.py
see: patterns/adult-media.md
-->

The 1.0 line is the breaking cut. After it, removals/renames require a major
bump and a deprecation cycle (see [`stability.md`](stability.md)). This guide
lists every break a consumer must handle to move onto 1.0.

## Removed

| Removed | Replacement |
|---|---|
| `mediavocab.taxonomy.ContentType` (30-value enum) | `classify_video()` returns a multi-axis `ClassificationResult` (`media_type`, `content_form`, `programme_format`, `content_genres`). Collapse to a single facet in the consumer if needed. |
| `ContentType.to_routing()` | Read `media_type` / `content_genres` off the `ClassificationResult` directly. |
| `Programme`, `Schedule` (`models.work`) | Now-playing / schedule is ephemeral delivery state, not catalogue identity (A3). Model a played item as its own `Work`. Carry timing in `extra`. |
| `PlaybackModality` | `PlaybackType` (`from mediavocab import PlaybackType`). |
| `taxonomy.modality.infer_modality` | `infer_playback_type`. |
| `text.classify_video_dict` | `classify_video()` → `ClassificationResult`. |

## Changed

| Was | Now |
|---|---|
| `Work.country` (method) | `Work.country` (**property**): `work.country`, no parens. The value lives in a per-`MediaType` slot (`production_country` / `publication_country` / `broadcaster_country`). Set via the slot or `COUNTRY_SLOT_FOR`. There is no flat `country=` kwarg. |
| `Release.codec` / `container` hashed verbatim | Canonicalised before hashing (`normalise_codec` / `normalise_container`): `"audio/mpeg"` and `"mp3"` dedup to one `release_hash`. **This changes release identity** for records that stored MIME-form codec/container. |

## Never existed (use these instead)

| Mistakenly referenced | Use |
|---|---|
| `genre.GENRE_NEWS` / `GENRE_TALK_SHOW` / `GENRE_SPORTS` | `ProgrammeFormat.NEWS` / `TALK_SHOW` / `SPORTS`: news/talk/sport are **formats**, not genres (T1). On a `Work`, set `programme_format`. |
| `CHANNEL` relation role | A channel is an `Entity` (`OrganisationKind`) or a `Work` (T4/T9), linked via `PUBLISHER` / `CREATOR`. |

## Notes

- Constructors are lenient (`extra="ignore"`): an unknown kwarg is dropped
  silently, not rejected. Verify your objects carry what you set (`work.country`,
  field values) rather than assuming a wrong kwarg raised.
- `OrganisationKind` is British-spelled.

---
[← Stability policy](stability.md) · [Home](README.md) · [Adult media →](patterns/adult-media.md)
