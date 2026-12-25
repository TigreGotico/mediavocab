# mediavocab
<!-- agent-hint
covers: what mediavocab does, the install, one example and the main documentation pages
source: pyproject.toml, mediavocab/models/, mediavocab/text/compare.py
generated: no
verify: python -m pytest -q tests/test_docs_examples.py
see: docs/index.md
-->

mediavocab is a Python data model for media works, so that programs can describe a film, a song, a book or a radio station in one way and compare two descriptions.

It holds names and models only. It sends no request and plays nothing: clients, resolvers and
players are other packages.

```mermaid
flowchart LR
    R["Release<br/>one manifestation:<br/>container, region, URI"]
    W["Work<br/>the creative work:<br/>title, media type, year"]
    E["Entity<br/>a person, group,<br/>organisation, series or device"]
    R -->|"work: manifests one"| W
    R -->|"contents: can hold more"| W
    W -->|"credits: name"| E
```

A `Work` is what was made. A `Release` is one way to get it, such as a disc, a file or a stream.
A credit of a `Work` names its `Entity` with a short `EntityRef`.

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

# A record from another source, with other capitals and no credits.
found = Work(title="blade runner", media_type=MediaType.MOVIE, year=1982)

print(score(film, found))                      # 1.0
print(compare(film, found))                    # []
print(disc.work.title, "-", disc.container)    # Blade Runner - Blu-ray
```

`score` gives the likeness of two records, from 0 to 1. `compare` gives the list of conflicts,
so `[]` says that no field conflicts.

More scripts are in [`examples/`](./examples/).

## Documentation

| Page | Read it for |
| :--- | :--- |
| [Start page](docs/index.md) | the reading order of all pages |
| [Quickstart](docs/quickstart.md) | a walk-through of the main models |
| [Specification](docs/mediavocab_spec.md) | the rules that the code implements |

Contributors: [AGENTS.md](AGENTS.md) gives the repo map and the test commands.

## License

Apache 2.0. See [LICENSE](./LICENSE).
