# mediavocab
<!-- agent-hint
covers: what mediavocab does, the install, one example and the main documentation pages
source: pyproject.toml, mediavocab/models/, mediavocab/text/compare.py
generated: no
verify: python -m pytest -q tests/test_docs_examples.py
see: docs/index.md
-->

mediavocab is a Python data model for media works, so that programs can describe a film, a song, a book or a radio station in one way and compare two descriptions.

It holds a vocabulary (fixed lists of values) and data models only. It sends no request and plays nothing: clients, resolvers and
players are other packages.

A `Work` is what was made. A `Release` is one way to get it, such as a disc, a file or a stream.
A credit of a `Work` names its `Entity` with a short `EntityRef`.
The [start page](https://github.com/TigreGotico/mediavocab/blob/dev/docs/index.md) shows the three in a figure.

## Install

```bash
uv venv
source .venv/bin/activate
uv pip install --prerelease=allow mediavocab
```

## Quickstart

```python
from mediavocab import (
    Credit, EntityKind, EntityRef, MediaType, RelationRole, Release, Work,
)
from mediavocab.text import compare, score

film = Work(
    title="Blade Runner", media_type=MediaType.MOVIE, year=1982, runtime=117 * 60,
    credits=[Credit(
        entity=EntityRef(name="Ridley Scott", kind=EntityKind.PERSON),
        relation_role=RelationRole.DIRECTOR,
    )],
)
disc = Release(work=film, container="Blu-ray", region="US",
               uri="file:///films/blade-runner.mkv")

# A record from another source, with other capitals, no runtime and no credits.
found = Work(title="blade runner", media_type=MediaType.MOVIE, year=1982)

print(score(film, found))                      # 1.0
print(compare(film, found))                    # []
print(disc.work.title, "-", disc.container)    # Blade Runner - Blu-ray

# Two films with one title are two records: the years disagree.
old = Work(title="Dune", media_type=MediaType.MOVIE, year=1984)
new = Work(title="Dune", media_type=MediaType.MOVIE, year=2021)
print(score(new, old))                         # 0.5
print(compare(new, old))                       # [Conflict(field='year', ours=2021, theirs=1984)]
```

`score` gives the likeness of two records, from 0 to 1. `compare` gives the list of conflicts,
so `[]` says that no field conflicts.

More scripts are in [`examples/`](https://github.com/TigreGotico/mediavocab/tree/dev/examples).

## Documentation

| Page | Read it for |
| :--- | :--- |
| [Start page](https://github.com/TigreGotico/mediavocab/blob/dev/docs/index.md) | the reading order of all pages |
| [Quickstart](https://github.com/TigreGotico/mediavocab/blob/dev/docs/quickstart.md) | a walk-through of the main models |
| [Specification](https://github.com/TigreGotico/mediavocab/blob/dev/docs/mediavocab_spec.md) | the rules that the code implements |

Contributors: [AGENTS.md](https://github.com/TigreGotico/mediavocab/blob/dev/AGENTS.md) gives the repo map and the test commands.

## License

Apache 2.0. See [LICENSE](https://github.com/TigreGotico/mediavocab/blob/dev/LICENSE).
