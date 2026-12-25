"""dump_3x.json is what mediavocab 3.7.0a1 dumps for Works that have a country."""
import json
import re
from pathlib import Path

import pytest

from mediavocab import Release, Work

ROOT = Path(__file__).parents[1]
DUMPS = json.loads((ROOT / "tests/data/dump_3x.json").read_text(encoding="utf-8"))


def model(name):
    return Release if name == "Release" else Work


def recipe():
    """The code of the migration page, as written there."""
    page = (ROOT / "docs/migration-4.0.md").read_text(encoding="utf-8")
    scope = {}
    exec(re.search(r"```python\n(.*?)```", page, re.S)[1], scope)
    return scope["move_country"]


@pytest.mark.parametrize("name, field", [
    ("Work movie", "production_country"),
    ("Work music", "publication_country"),
    ("Work radio", "broadcaster_country"),
    ("Work nested", "publication_country"),
    ("Release", "production_country"),
])
def test_a_3x_dump_with_a_country_raises_and_names_the_field(name, field):
    with pytest.raises(ValueError, match=f"Work has no {field}: give country="):
        model(name).model_validate(DUMPS[name])


def test_a_3x_dump_loads_after_the_recipe():
    move_country = recipe()
    loaded = {name: model(name).model_validate(move_country(dump)) for name, dump in DUMPS.items()}
    assert [loaded[n].country for n in ("Work movie", "Work music", "Work radio")] == ["US", "GB", "PT"]
    nested = loaded["Work nested"]
    assert (nested.country, nested.tracklist[0].work.country, nested.relations[0].target.country) == ("GB", "GB", "US")
    release = loaded["Release"]
    assert (release.work.country, release.contents[0].work.country) == ("US", "GB")
