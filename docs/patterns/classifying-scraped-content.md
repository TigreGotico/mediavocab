# Classifying scraped content
<!-- agent-hint
covers: how to classify scraped content
source: mediavocab/text/classify.py, mediavocab/helpers/classify.py
generated: no
verify: python -c 'import re; from mediavocab import *; t=open("docs/patterns/classifying-scraped-content.md", encoding="utf-8").read().split("\n-" + "->\n", 1)[1]; ns={}; [exec(b, ns) for b in re.findall(r"^```python\n(.*?)^```$", t, re.S | re.M)[:2]]; L=re.findall(r"^# (\w+\.\w+) +→ (.+)$", t, re.M); bad=[(e, str(eval(e, ns))) for e, v in L if eval(e, ns) != eval(v)]; assert len(L) == 8 and not bad, bad' && python scripts/check_doc_examples.py docs/patterns/classifying-scraped-content.md
see: reader-paced-content.md
-->

This pattern shows how to turn raw scraped media (a filename, a feed entry,
a video title) into structured mediavocab signals: and, when you have no
resolver, a best-guess `MediaType`.

## Step 0: Classify from text + metadata

`classify_video()` is a heuristic title / description / metadata classifier.
It returns a multi-axis `ClassificationResult` (`media_type`, `content_form`,
`content_genres`, `programme_format`, `confidence`): a hint, not a
guarantee:

```python
from mediavocab.text import classify_video

r = classify_video("Inception (2010) Official Trailer", is_official_artist=False)
# r.media_type    → None
# r.content_form  → ContentForm.TRAILER
# r.confidence    → 0.88
```

`media_type` is `None` because the title does not say what the trailer is for.

`media_type` is also `None` when the input holds no evidence, for example a bare
film name with no length. Do not read `None` as a type. Leave the medium of a
query unset.

For finer signal extraction, parse the title and build a `Signals` bag.

## Step 1: Parse the title

`parse_title()` extracts structured signals without needing to know the MediaType:

```python
from mediavocab.text import parse_title

raw = "Blade Runner (1992) [Director's Cut] [Blu-ray]"
result = parse_title(raw)
# result.title         → "Blade Runner"
# result.year          → 1992
# result.variant_kind  → VariantKind.DIRECTORS
# result.source_format → "Blu-ray"
# result.packaging     → None
```

## Step 2: Build a query Signals

Use the parse result plus any domain knowledge (channel tags, feed metadata)
to build a Signals bag:

```python
from mediavocab import MediaType, Signals

query = Signals.as_query(
    title=result.title,
    year=result.year,
    variant_kind=result.variant_kind,
    source_format=result.source_format,
    content_form=classify_video(raw).content_form,
    medium=MediaType.MOVIE,  # you know this is a movie
    content_genres=["sci_fi"],  # from channel tags or feed metadata
)
```

Keep `content_form`. `parse_title` does not give it, and without it
"Inception (2010) Official Trailer [Full HD]" matches the film.

If you don't know the MediaType, leave `medium=None` and let the resolver
fan out to all compatible providers.

## Step 3: Resolve with a provider

Pass the query to a resolver (e.g. metadatarr):

```python
# metadatarr example — not shown here
# result_signals = resolver.resolve(query).signals
```

Or, if you have enough information, build a Work directly:

```python
from mediavocab import Work

work = Work.from_signals(query, country="US")
```

`Work.from_signals()` maps Signals fields to Work fields. The `country` hint
goes to `Work.country`.

## Classification heuristics without a resolver

If you have no resolver and need a best guess at MediaType from title alone:

```python
import re

_PODCAST_RE = re.compile(r"\b(episode|ep\.?\s*\d|podcast|interview)\b", re.I)
_AUDIOBOOK_RE = re.compile(r"\b(audiobook|narrated by|unabridged)\b", re.I)
_MUSIC_RE = re.compile(r"\b(album|single|EP|LP|track\s*\d)\b", re.I)

def guess_media_type(title: str, description: str = "") -> "MediaType":
    from mediavocab import MediaType
    text = f"{title} {description}"
    if _PODCAST_RE.search(text):
        return MediaType.PODCAST
    if _AUDIOBOOK_RE.search(text):
        return MediaType.AUDIOBOOK
    if _MUSIC_RE.search(text):
        return MediaType.MUSIC
    return MediaType.MOVIE  # safest default for video content
```

## Using content_genres for routing

Set `content_genres` from known tags before passing to a resolver: it
narrows provider dispatch via `genre_filter`:

```python
from mediavocab import KNOWN_GENRES

def sanitise_genres(raw_tags):
    """Normalise provider tags to KNOWN_GENRES values."""
    mapping = {"science fiction": "sci_fi", "k-pop": "pop", "j-pop": "pop",
               "hip hop": "hip_hop", "r&b": "rnb"}
    result = []
    for tag in raw_tags:
        normalised = tag.strip().lower().replace(" ", "_").replace("-", "_")
        normalised = mapping.get(tag.strip().lower(), normalised)
        if normalised in KNOWN_GENRES:
            result.append(normalised)
    return result
```

---
[← Write a metadata provider](writing-a-provider.md) · [Home](../index.md) · [Model a box set →](box-sets.md)
