"""The generated value lists of the docs are the ones the code gives."""
import enum
import importlib.util
from pathlib import Path

import pydantic

import mediavocab.models
import mediavocab.taxonomy

_PATH = Path(__file__).resolve().parents[1] / "scripts" / "spec_tables.py"
_SPEC = importlib.util.spec_from_file_location("spec_tables", _PATH)
spec_tables = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(spec_tables)


def test_generated_blocks_are_current():
    for page in spec_tables.PAGES:
        text = page.read_text(encoding="utf-8")
        assert spec_tables.BLOCK.search(text), page.name
        assert spec_tables.render(text) == text, f"{page.name}: run python scripts/spec_tables.py"


def test_each_taxonomy_enum_has_its_values_listed():
    text = (spec_tables.DOCS / "taxonomy.md").read_text(encoding="utf-8")
    missing = [name for name in mediavocab.taxonomy.__all__
               if isinstance(getattr(mediavocab.taxonomy, name), type)
               and issubclass(getattr(mediavocab.taxonomy, name), enum.Enum)
               and f"<!-- table: values:{name} -->" not in text]
    assert not missing


def test_each_public_model_has_its_fields_listed():
    text = (spec_tables.DOCS / "models.md").read_text(encoding="utf-8")
    missing = [name for name in mediavocab.models.__all__
               if isinstance(getattr(mediavocab.models, name), type)
               and issubclass(getattr(mediavocab.models, name), pydantic.BaseModel)
               and f"<!-- table: fields:{name} -->" not in text]
    assert not missing
