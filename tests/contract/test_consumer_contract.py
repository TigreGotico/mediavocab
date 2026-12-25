"""Cross-consumer contract tests.

Runs each downstream consumer's conversion layer against mediavocab HEAD so a
breaking mediavocab change (a removed enum/model/helper, or a method→property
shift) fails here, in mediavocab's own suite, instead of being discovered one
consumer repo at a time.

Semantics
---------
- consumer package **not installed**  → ``skip`` (suite stays green anywhere)
- package present, converter **imports clean**, conversion **valid** → pass
- package present but converter **breaks** → **fail** (the whole point)

CI wiring
---------
``python3 scripts/consumer_contract.py`` installs the consumers from PyPI and
runs this file with ``CONTRACT_STRICT`` set: only the rows with a PyPI name
are collected, a skip is a failure and the models refuse unknown fields.

Register a new consumer by adding a row to ``adapters.CONSUMERS``.
"""
import ast
import importlib
import importlib.util
import os
from pathlib import Path

import pytest
from pydantic import BaseModel, ValidationError

import mediavocab
import mediavocab.models
from mediavocab import MediaType, Work, Release, Entity, Signals
from mediavocab.taxonomy import PIPELINE_SENTINELS
from mediavocab.models.signals import signal_hash
from mediavocab.text import work_hash, release_hash

from .adapters import CONSUMERS
from .expected import RECORDS, STORED_VALUES

if os.environ.get("CONTRACT_STRICT"):
    CONSUMERS = [c for c in CONSUMERS if c.pypi]


def _installed(package: str) -> bool:
    try:
        return importlib.util.find_spec(package) is not None
    except (ImportError, ValueError):
        # A parent package that itself fails to import — treat as present so
        # the import test surfaces the real error rather than silently skipping.
        return True


def _sources(package: str):
    """Each ``(file name, syntax tree)`` of the installed ``package``."""
    spec = importlib.util.find_spec(package)
    if spec.submodule_search_locations:
        files = [f for d in spec.submodule_search_locations for f in Path(d).rglob("*.py")]
    else:
        files = [Path(spec.origin)]
    for file in files:
        yield file.name, ast.parse(file.read_bytes())


def _mediavocab_imports(package: str):
    """Each ``(file, module, name)`` that ``package`` imports from mediavocab."""
    for file, tree in _sources(package):
        for node in ast.walk(tree):
            if isinstance(node, ast.ImportFrom) and not node.level:
                imports = [(node.module, alias.name) for alias in node.names]
            elif isinstance(node, ast.Import):
                imports = [(alias.name, "*") for alias in node.names]
            else:
                continue
            for module, name in imports:
                if module.split(".")[0] == "mediavocab":
                    yield file, module, name


_CALLED_MODELS = {name for name, value in vars(mediavocab.models).items()
                  if isinstance(value, type) and issubclass(value, BaseModel)}


# The smallest instance of each model that takes an input that is no field.
_SMALLEST = {Work: {"title": "t", "media_type": MediaType.MOVIE}}


def _reads_back(model, name: str) -> bool:
    """True when ``model`` takes ``name``, no field of it, as the input of a property."""
    if model not in _SMALLEST or not isinstance(getattr(model, name, None), property):
        return False
    try:
        built = model(**_SMALLEST[model], **{name: "PT"})
    except ValidationError:
        return False
    return getattr(built, name) == "PT"


def _unknown_keywords(package: str):
    """Keywords in a direct model call that the model does not take.

    A call with ``**kwargs`` gives no names, so this does not see its fields.
    """
    for file, tree in _sources(package):
        nodes = list(ast.walk(tree))
        local = {alias.asname or alias.name: alias.name
                 for node in nodes if isinstance(node, ast.ImportFrom) and not node.level
                 and node.module.split(".")[0] == "mediavocab"
                 for alias in node.names if alias.name in _CALLED_MODELS}
        for node in nodes:
            if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) \
                    and node.func.id in local:
                model = getattr(mediavocab.models, local[node.func.id])
                fields = set(model.model_fields) | {f.alias for f in model.model_fields.values()}
                for keyword in node.keywords:
                    if keyword.arg and keyword.arg not in fields and not _reads_back(model, keyword.arg):
                        yield f"{file}:{node.lineno}: {model.__name__}({keyword.arg}=)"


def _resolves(module: str, name: str) -> bool:
    try:
        imported = importlib.import_module(module)
        return name == "*" or name in dir(imported) or bool(
            importlib.util.find_spec(f"{module}.{name}"))
    except ImportError:
        return False


def _differences(expected, actual, path="record"):
    """Where ``actual`` differs from ``expected``. A dict names only the keys that count."""
    if isinstance(expected, dict) and isinstance(actual, dict):
        for key, value in expected.items():
            if key not in actual:
                yield f"{path}.{key} is gone"
            else:
                yield from _differences(value, actual[key], f"{path}.{key}")
    elif isinstance(expected, list) and isinstance(actual, list) and len(expected) == len(actual):
        for n, (e, a) in enumerate(zip(expected, actual)):
            yield from _differences(e, a, f"{path}[{n}]")
    elif expected != actual:
        yield f"{path} is {actual!r}, expected {expected!r}"


def _record(obj):
    if isinstance(obj, (list, tuple)):
        return [_record(o) for o in obj]
    record = obj.model_dump(mode="json")
    if isinstance(obj, Work):
        record["country"] = obj.country
    elif isinstance(obj, Release):
        record["work"]["country"] = obj.work.country
    return record


def _assert_valid(obj) -> int:
    """Validate a produced mediavocab object (or list). Returns how many were
    checked so the test can assert it actually exercised something."""
    if isinstance(obj, (list, tuple)):
        assert obj, "consumer produced an empty result"
        return sum(_assert_valid(o) for o in obj)

    if isinstance(obj, Work):
        assert obj.media_type not in PIPELINE_SENTINELS, (
            f"Work has sentinel media_type {obj.media_type!r}")
        assert len(work_hash(obj)) == 64
        # country is a property, not a method (regression guard)
        assert isinstance(obj.country, str)
    elif isinstance(obj, Release):
        assert isinstance(obj.work, Work), "Release.work is not a Work"
        assert obj.work.media_type not in PIPELINE_SENTINELS
        assert len(release_hash(obj)) == 64
    elif isinstance(obj, Signals):
        assert signal_hash(obj)
    elif isinstance(obj, Entity):
        assert obj.name, "Entity has no name"
    else:
        raise AssertionError(
            f"consumer produced {type(obj).__name__}, not a mediavocab "
            f"Work / Release / Entity / Signals")
    return 1


_BUILDERS = [c for c in CONSUMERS if c.build is not None]


@pytest.mark.parametrize("consumer", CONSUMERS, ids=lambda c: c.name)
def test_consumer_converter_imports(consumer):
    """Level 1: the consumer's converter module imports against mediavocab HEAD."""
    if not _installed(consumer.package):
        pytest.skip(f"{consumer.package} not installed")
    for module in consumer.import_modules:
        importlib.import_module(module)


@pytest.mark.parametrize("consumer", _BUILDERS, ids=lambda c: c.name)
def test_consumer_conversion_is_valid(consumer):
    """Level 2: the consumer converts synthetic input into valid mediavocab objects."""
    if not _installed(consumer.package):
        pytest.skip(f"{consumer.package} not installed")
    produced = consumer.build()
    assert _assert_valid(produced) >= 1
    assert not list(_differences(RECORDS[consumer.name], _record(produced)))


@pytest.mark.parametrize("consumer", CONSUMERS, ids=lambda c: c.name)
def test_consumer_names_resolve(consumer):
    """Each name that a consumer imports from mediavocab exists, late imports too."""
    if not _installed(consumer.package):
        pytest.skip(f"{consumer.package} not installed")
    missing = [f"{file}: from {module} import {name}"
               for file, module, name in _mediavocab_imports(consumer.package)
               if not _resolves(module, name)]
    assert not missing


@pytest.mark.parametrize("consumer", CONSUMERS, ids=lambda c: c.name)
def test_consumer_keywords_are_fields(consumer):
    """A renamed field goes unseen by the models in code that no builder runs."""
    if not _installed(consumer.package):
        pytest.skip(f"{consumer.package} not installed")
    assert not list(_unknown_keywords(consumer.package))


def test_a_wrong_keyword_is_found(tmp_path, monkeypatch):
    """``country`` is an input of Work that is no field; a misspelling of it is not."""
    (tmp_path / "wrong_keywords.py").write_text(
        "from mediavocab import Work, Release\n"
        "Work(title='t', country='PT', countri='PT', external_ids_model=None)\n"
        "Release(work=None, country='PT')\n")
    monkeypatch.syspath_prepend(str(tmp_path))
    importlib.invalidate_caches()
    assert [line.split(": ")[1] for line in _unknown_keywords("wrong_keywords")] == [
        "Work(countri=)", "Work(external_ids_model=)", "Release(country=)"]


@pytest.mark.parametrize("enum_name", STORED_VALUES)
def test_stored_enum_values(enum_name):
    """media-archivist and metadatarr store these as text: none may change."""
    values = {member.value for member in getattr(mediavocab, enum_name)}
    assert set(STORED_VALUES[enum_name].split()) - values == set()
