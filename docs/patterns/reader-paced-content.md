# Reader-paced and user-paced content
<!-- agent-hint
covers: how to model reader-paced and user-paced content
source: mediavocab/taxonomy/genre.py
generated: no
verify: python -c 'import enum, re, mediavocab as m, mediavocab.text, mediavocab.taxonomy as x; t=open("docs/patterns/reader-paced-content.md", encoding="utf-8").read().split("\n-" + "->\n", 1)[1]; E={k: v for k, v in {**vars(x), **vars(m)}.items() if isinstance(v, type) and issubclass(v, enum.Enum)}; known={n for e in E.values() for n in e.__members__} | set(vars(m)) | set(vars(x.genre)) | set(vars(m.text)) | set(vars(m.models.external_ids)) | {"WARNING"}; bad=[(a, b) for a, b in re.findall(r"\b(\w+)\.([A-Z][A-Z_]+)\b", t) if a in E and b not in E[a].__members__]; bad+=[n for n in re.findall(r"\bGENRE_\w+|(?<=`)[A-Z][A-Z_]{2,}(?=`)", t) if n not in known]; assert not bad, bad' && python -m pytest -q tests/taxonomy/test_genre_constants.py
see: accessibility.md
-->

Books, comics, slideshows, and interactive fiction share an attribute that
isn't representable as a runtime: the user controls pacing. A novel's page
count is finite but reading time depends on the reader. A photo slideshow
ends when the viewer dismisses it. An IF session ends when the player saves.

`mediavocab` encodes this as `runtime=None`. There is intentionally no
`Pacing` axis: adding one would force every consumer to handle a third state
for a property they don't use.

`runtime=None` has two interpretations:

1. **Unknown**: not yet resolved by the consumer's pipeline
2. **Indeterminate**: user-paced or open-ended

Distinguish at the consumer per the rule in §5.3 (`Work.runtime`):

- `media_type ∈ {BOOK, COMIC, GAME, INTERACTIVE_FICTION, TV, RADIO, PLAYLIST}` → indeterminate
- `stream_mode == StreamMode.CONTINUOUS` on any Release → indeterminate (open-ended stream)
- otherwise → unknown (treat as missing data)

## Slideshows and photo books

A photo collection is a `BOOK` Work:

- `content_genres=[GENRE_PHOTO_BOOK]`: unordered or arbitrary order
- `content_genres=[GENRE_SLIDESHOW]`: ordered for sequential viewing

A slideshow timer (if any) is a Release-level concern. Store interval seconds
in `Release.extra["slide_interval"]` or rely on the consumer's default.

A motion-comic slideshow with embedded animation is **not** this: it is
`MOVIE`/`TV` with `GENRE_MOTION_COMIC` (see [motion-comics.md](./motion-comics.md)).

## Branching narratives

The MediaType follows distribution channel (T7), not narrative structure:

| Distribution | MediaType | Genres |
|---|---|---|
| Print "choose your own adventure" | `BOOK` | `GENRE_BRANCHING` |
| Twine, ChoiceScript, Inform | `INTERACTIVE_FICTION` | `GENRE_CHOICE_IF` / `GENRE_PARSER_IF` + `GENRE_BRANCHING` |
| Voice-only narrative app | `INTERACTIVE_FICTION` | `GENRE_VOICE_GAME` + `GENRE_BRANCHING` |
| Telltale, Detroit: Become Human | `GAME` | `GENRE_BRANCHING` |

---
[← Classifying scraped content](classifying-scraped-content.md) · [Home](../README.md) · [Accessibility tracks and localisation →](accessibility.md)
