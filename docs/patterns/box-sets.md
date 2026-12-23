# Box sets and composite Releases
<!-- agent-hint
covers: box sets and composite Releases
source: mediavocab/models/work.py
generated: no
verify: python -c 'import enum, re, mediavocab as m, mediavocab.text, mediavocab.taxonomy as x; t=open("docs/patterns/box-sets.md", encoding="utf-8").read().split("\n-" + "->\n", 1)[1]; E={k: v for k, v in {**vars(x), **vars(m)}.items() if isinstance(v, type) and issubclass(v, enum.Enum)}; known={n for e in E.values() for n in e.__members__} | set(vars(m)) | set(vars(x.genre)) | set(vars(m.text)) | set(vars(m.models.external_ids)) | {"WARNING"}; bad=[(a, b) for a, b in re.findall(r"\b(\w+)\.([A-Z][A-Z_]+)\b", t) if a in E and b not in E[a].__members__]; bad+=[n for n in re.findall(r"\bGENRE_\w+|(?<=`)[A-Z][A-Z_]{2,}(?=`)", t) if n not in known]; assert not bad, bad' && python -m pytest -q tests/models/test_release.py
see: quality-rights-availability.md
-->

A box set is a packaging decision (`ReleasePackaging.BOX_SET`), not a
creative work. `Release.contents` aggregates several Works in one Release
without inventing a synthetic container Work.

```python
box = Release(
    work=fellowship,                 # principal headline title
    packaging=ReleasePackaging.BOX_SET,
    edition="Extended Edition Trilogy 4K",
    container="4K UHD Blu-ray",
    contents=[
        Appearance(work=fellowship,  position=1, disc=1),
        Appearance(work=two_towers,  position=2, disc=2),
        Appearance(work=return_king, position=3, disc=3),
    ],
)
```

For a multi-cut single-Work box (theatrical + director's + extended on one
disc), each cut is its own Work (§3.4). The box set lists each cut as an
Appearance in `contents`.

When the box has no headline (a true anthology: three unrelated short films,
a label sampler), create a single Work to act as the headline:

```python
sampler_work = Work(title="Indie Label Sampler 2024",
                    media_type=MediaType.MUSIC, year=2024,
                    variant_kind=VariantKind.COMPILATION)
sampler = Release(work=sampler_work, contents=[...])  # appearances
```

## `Work.tracklist` vs `Release.contents`

| Use case | Where it lives |
|---|---|
| Album tracklist (canonical track order) | `Work.tracklist` |
| DJ mix with `offset`s (single continuous release) | `Work.tracklist` with `Appearance.offset` |
| Box set aggregating *separate* Works | `Release.contents` |
| Anthology Release with no canonical host Work | `Release.contents` + a synthetic anthology Work |

---
[← Accessibility tracks and localisation](accessibility.md) · [Home](../README.md) · [Format, quality, rights and availability →](quality-rights-availability.md)
