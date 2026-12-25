# Model a box set
<!-- agent-hint
covers: one release that holds several works
source: mediavocab/models/work.py
generated: no
verify: python -m pytest -q tests/test_guide_examples.py
see: quality-rights-availability.md
-->

A box set is one product that holds several works. In mediavocab it is one `Release`: the
packaging says `BOX_SET`, and `contents` lists the works.

```python
from mediavocab import Appearance, MediaType, Release, ReleasePackaging, Work

films = [Work(title=title, media_type=MediaType.MOVIE, year=year) for title, year in (
    ("The Fellowship of the Ring", 2001),
    ("The Two Towers", 2002),
    ("The Return of the King", 2003),
)]
box = Release(
    work=films[0],                                  # the headline work
    packaging=ReleasePackaging.BOX_SET,
    edition="Extended Edition Trilogy 4K",
    container="4K UHD Blu-ray",
    contents=[Appearance(work=film, position=n, disc=n) for n, film in enumerate(films, 1)],
)
print([(a.disc, a.work.title) for a in box.contents][1])    # (2, 'The Two Towers')
```

## Steps

1. Make one `Work` for each film, album or book in the box. Each cut of a film is its own
   `Work`, so a box of three cuts lists three works.
2. Make one `Release` with `packaging=ReleasePackaging.BOX_SET`. Do not make a `Work` for
   the box: the box is a way to ship works.
3. List the works in `contents`, with `position` and `disc`.
4. Give the headline work in `work`. A `Release` must have one.

## A box with no headline work

A sampler or an anthology of unrelated works has no headline. Make one `Work` for the
collection, with `variant_kind=VariantKind.COMPILATION`, and put the parts in `contents`.

```python
from mediavocab import VariantKind

sampler = Work(title="Indie Label Sampler", media_type=MediaType.MUSIC,
               variant_kind=VariantKind.COMPILATION)
track = Work(title="First Song", media_type=MediaType.MUSIC)
release = Release(work=sampler, contents=[Appearance(work=track, position=1)])
print(release.work.title, "-", release.contents[0].work.title)    # Indie Label Sampler - First Song
```

## `Work.tracklist` or `Release.contents`

| Case | Field |
| :--- | :--- |
| The track order of an album | `Work.tracklist` |
| A DJ mix, one recording with a start time for each track | `Work.tracklist`, with `Appearance.offset` |
| A box set of separate works | `Release.contents` |
| An anthology with no headline work | `Release.contents`, and one `Work` for the collection |

---
[← Accessibility tracks and localisation](accessibility.md) · [Home](../README.md) · [Format, quality, rights and availability →](quality-rights-availability.md)
