# Text utilities
<!-- agent-hint
covers: normalisation, comparison, hashing and the ISO helpers
source: mediavocab/text/
generated: no
verify: python -c 't=open("docs/text-utilities.md", encoding="utf-8").read().split("\n-" + "->\n", 1)[1]; import inspect, re, mediavocab.text as x; from mediavocab.text import compare as _, IDENTITY_FIELDS; from mediavocab.text.normalize import normalize; import sys; c=sys.modules["mediavocab.text.compare"]; n=lambda s: set(re.findall(r"`([a-z_]+)`", s)); assert n(t.split("strict merge):")[1].split("Import via")[0]) == IDENTITY_FIELDS and "set of %d field" % len(IDENTITY_FIELDS) in t; assert n(re.search(r"manifestation-level identity \((.*?)\)", t, re.S)[1]) == set(c._RELEASE_HASH_FIELDS); assert all(getattr(x, k) == float(v) for k, v in re.findall(r"^([A-Z_]+) += ([0-9.]+)$", t, re.M)); bad=[f for f, a in re.findall(r"^([a-z_0-9]+)\(([^)]*)\) *->", t, re.M) if not [p.strip(" *").split("=")[0] for p in re.split(r",\s*", a)] == list(inspect.signature(getattr(x, f)).parameters)[:a.count(",") + 1]]; ex=re.findall(r"^([a-z_]+)\(\w+\) +# (.*?) → \x27([^\x27]*)\x27", t, re.M); bad+=[(f, q) for f, a, r in ex for q in re.findall(r"\x27([^\x27]*)\x27", a) if getattr(x, f)(q) != r]; assert len(ex) == 5 and not bad, (ex, bad); exec(re.search(r"^```python\n(from typing.*?)^```$", t, re.S | re.M)[1]); r=x.parse_title("Blade Runner (1982) [Director\x27s Cut] [4K UHD]"); assert (r.title, r.year, r.source_format) == ("Blade Runner", 1982, "4K UHD")' && python -m pytest -q tests/text
see: stability.md
-->

`mediavocab.text` has six modules for normalisation, comparison, parsing,
classification and validation. It needs the two dependencies of the package,
`pydantic` and `ovos-spec-tools`.

## `mediavocab.text.normalize`

```python
strip_diacritics(text)         # 'café' → 'cafe'
normalize(text)                # full pipeline; suitable for fuzzy comparison
fuzzy_ratio(a, b) -> float     # SequenceMatcher on normalised strings, [0, 1]
best_match(query, candidates)  # → (best, score)
title_words(text)              # tokenise, strip articles
```

`normalize()` strips diacritics, lowercases, removes featured-artist
credits (`(feat. Drake)`, `ft. Someone`), removes parenthetical /
bracketed suffixes, collapses non-word characters, and trims
whitespace. Output is canonical for fuzzy matching.

## `mediavocab.text.identity`

`FIELDS` says, for each identity field, when two values agree and which form of
a value `work_hash` and `signal_hash` read. A field can have a second entry for
an operation that compares it by another rule.

Some rules stay outside the table: the `S` and `E` prefixes and the
`content_form` part of `signal_hash`, the format parts of `release_hash`, and
the bonuses of `score`.

## `mediavocab.text.compare`

```python
TITLE_MIN  = 0.92
ARTIST_MIN = 0.90
YEAR_WINDOW = 1

# Per-MediaType runtime tolerance == hash quantum (spec §6.2).
# A positive integer N rounds runtime to the nearest N seconds before hashing
# and is also the maximum delta `compare` will accept without flagging a
# conflict. `QUANTUM_SKIP` (-1) excludes runtime from the hash entirely.
RUNTIME_HASH_QUANTUM_S: dict[MediaType, int]
RUNTIME_TOLERANCE_S = RUNTIME_HASH_QUANTUM_S   # alias for clarity at call sites

compare(a, b) -> List[Conflict]   # only overlapping disagreements
score(query, candidate) -> float  # [0, 1] match quality
merge(*works) -> Work             # longest title, else first non-empty value; aka unioned
work_hash(w) -> str               # stable SHA-256 over Work identity fields
release_hash(r) -> str            # stable SHA-256 over Release identity fields

IDENTITY_FIELDS: frozenset[str]   # fields that trigger IdentityConflict on disagreement
```

`IDENTITY_FIELDS` is the authoritative set of 15 field names whose disagreement
constitutes two different Works (and raises `IdentityConflict` in strict merge):
`title`, `media_type`, `content_form`, `year`, `production_country`,
`publication_country`, `broadcaster_country`, `language`, `runtime`,
`season`, `episode`, `series_title`, `variant_kind`, `edition`, `source_format`.
Import via `from mediavocab.text import IDENTITY_FIELDS` or
`from mediavocab.text.compare import IDENTITY_FIELDS`.

`work_hash` deliberately excludes `credits`, `aka`, and
`content_genres`: those are mutable, not part of canonical identity.
The same Work record produced by two providers with different credit
completeness hashes the same. It includes `series_title` to prevent
S01E01 collisions across different shows.

`release_hash` combines `work_hash(release.work)` with the
manifestation-level identity (`region`, `container`, `codec`, `bitrate`,
`platform`, `resolution`, `audio_language`). Two Releases of
the same Work that differ only in `uri` / `image` /
`accessibility` / `release_status` hash identically. A director's
cut on Blu-ray vs DVD does not. Use as a per-edition dedup seed.

`score` halves on year mismatch beyond `YEAR_WINDOW`, halves on
`MediaType` mismatch (with `GENERIC` permissive on either side),
halves on `country` and `language` mismatch (when both sides specify
them; codes and names are compared in the same form as `compare` uses, so
`UK` and `GB` agree), and: for episodic media (`EPISODIC_SERIES` / `PODCAST` /
`RADIO` / `AUDIO_DRAMA`): it also halves on `series_title`
mismatch and on differing `season` / `episode`. It adds small bonuses
for matching `variant_kind` and overlapping `content_genres`.

## `mediavocab.text.title_parse`

```python
parse_title(raw, lang=None) -> TitleParseResult
```

Pure regex + locale-vocab parser. Lifts `title`, `year`, `season`,
`episode`, `variant_kind` (a `mediavocab.VariantKind`), `edition`,
`source_format`, `language_hint`, and `aka` from raw title strings
like `"Blade Runner (1982) [Director's Cut] [4K UHD]"`. The
`lang` parameter selects the locale vocabulary: see
`mediavocab.locale` and `docs/patterns/...` for available languages.

The input is a title as a person writes it: a search result, a page or an
upload name. Names of files belong to [guessit](https://github.com/guessit-io/guessit),
for example `guessit.guessit("Show.Name.S01E02.720p.WEB-DL.x264-GRP.mkv")`.

The title ends at an upload mark: a language, a picture size, a codec, a
season or an episode. Most of these words are also words of names, as in
"Street Fighter 2 HD Remix". Such a mark counts only in a bracket, at the end,
before a separator or before another mark. A trailer mark and `S01E02` always
count. The words are in `mediavocab/locale`, and the language words of all
locales are read for each name.

## `mediavocab.text.classify`

```python
classify_video(title, description="", length=0,
               is_live=False, is_upcoming=False,
               is_official_artist=False, is_podcast=False,
               channel_tags=None, lang=None) -> ClassificationResult
extract_tags(title, description="", lang=None) -> List[str]
```

Title / description / metadata classifier returning a multi-axis
`ClassificationResult` with typed mediavocab fields:

| Field | Type | Notes |
|---|---|---|
| `media_type` | `Optional[MediaType]` | Inferred canonical type, or `None` |
| `content_form` | `ContentForm` | `PRIMARY` / `TRAILER` / `EXCERPT` / … |
| `content_genres` | `List[str]` | Genre tags from `GENRE_*` |
| `programme_format` | `Optional[ProgrammeFormat]` | Documentary / concert / news / … |
| `confidence` | `float` | Rough [0.0, 1.0] hint, not a guarantee |

All fields are optional or have safe defaults: partial results are
valid. `extract_tags` returns orthogonal genre / era / format labels
(horror, full-album, narrated, silent-era, …). Both are locale-aware
via the optional `lang` parameter.

`classify_video` answers only when the input holds evidence:

- With no evidence, `media_type` is `None` and `confidence` is 0.0.
- A `length` is evidence: up to one hour gives `short_film`, more gives `movie`.
- A season word with a number of one or two digits in the title gives
  `episodic_series`. The words of all locales are read, because the language of
  a title is not the language of the caller: "Saison 1", "2. Staffel",
  "1ª Temporada".
- An episode word without a season numbers an instalment of any medium, so
  "Folge 12" gives no medium. The English "episode 12" gives `podcast`.
- "Movie CLIP" and "Movieclips" in the title give the content form `excerpt`.
- "FM" with a station frequency, or an AM station, gives `radio`. "Rádio" also
  needs a frequency or a station word such as "Web" or "Online".
- With `is_live=True`, a TV word in the title ("TV", "Televisión", "Canal 5")
  gives `tv` with confidence 0.7. With no evidence the confidence is 0.5,
  because a live stream is often not a television channel.

## `mediavocab.text.isbn`

```python
normalize_isbn(value) -> Optional[str]   # strips formatting; preserves trailing X
isbn10_to_13(isbn10)  -> Optional[str]
isbn13_to_10(isbn13)  -> Optional[str]   # None for 979-prefixed (no ISBN-10 form)
```

Used by `ExternalIds` to auto-pair ISBN-10 / ISBN-13
representations on construction so two providers using different
conventions don't produce divergent records.

## `IsoDate`: annotated date/datetime validator

`mediavocab.text.IsoDate` (also `from mediavocab.text import IsoDate`) is a
pydantic `Annotated[str, AfterValidator]` type from `mediavocab/_iso_date.py`.
Use it on any model field that carries an ISO-8601 date or datetime string.

```python
from typing import Optional

from mediavocab.text import IsoDate
from pydantic import BaseModel

class MyModel(BaseModel):
    release_date: Optional[IsoDate] = None
```

Accepted forms: `YYYY`, `YYYY-MM`, `YYYY-MM-DD`, `YYYY-MM-DDTHH:MM[:SS[.fff]][Z|±HH:MM]`.
Empty string and `None` pass unchanged (absence is not a value: A2).
The string is returned verbatim. It is never normalised, so dedup hashes remain
stable even when sources provide different precisions.

`parse_iso_date(value) -> Optional[str]` is the
underlying validator function, callable directly when pydantic validation is not
in scope.

## `mediavocab.text.iso`

```python
validate_language(code)    # 'en' / 'eng' → 'en'; raises on unknown
validate_country(code)     # 'us' / 'US' → 'US'; raises on unknown
normalize_language(v)      # 'English' → 'en'
normalize_country(v)       # 'United States' → 'US'
```

Validation is strict: these helpers raise `ValueError` on unknown
input. Models do not validate `language` fields. `Work` and `Signals` never
raise on a country: see [models](models.md). Call these helpers at consumer
boundaries when an unknown value must be an error.

The embedded ISO data was generated from `pycountry` once at build
time. `pycountry` is **not** a runtime dependency.

---
[← Models reference](models.md) · [Home](README.md) · [Stability policy →](stability.md)
