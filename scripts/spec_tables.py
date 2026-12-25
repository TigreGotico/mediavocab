"""Write the value tables of the specification and the reference pages from the code.

``python scripts/spec_tables.py`` rewrites each block between
``<!-- table: NAME -->`` and ``<!-- /table -->``; ``--check`` exits 1 when one differs.
"""
import enum
import importlib
import re
import sys
import textwrap
import typing
from pathlib import Path

import pydantic

import mediavocab
from mediavocab import models, taxonomy, text
from mediavocab.models import external_ids, signals
from mediavocab.taxonomy import genre
compare = importlib.import_module("mediavocab.text.compare")
normalize = importlib.import_module("mediavocab.text.normalize")

DOCS = Path(__file__).resolve().parents[1] / "docs"
PAGES = [DOCS / name for name in ("mediavocab_spec.md", "taxonomy.md", "models.md")]
BLOCK = re.compile(r"(<!-- table: (\S+) -->\n).*?(<!-- /table -->)", re.S)


def _find(name):
    for module in (mediavocab, taxonomy, models, signals, text, external_ids):
        if hasattr(module, name):
            return getattr(module, name)
    raise LookupError(name)


def _names(values):
    return ", ".join(f"`{v}`" for v in values)


def _wrap(line):
    spans = re.sub(r"`[^`]*`", lambda m: m[0].replace(" ", "\x00"), line)
    wrapped = textwrap.fill(spans, 116, subsequent_indent="  " if line.startswith("- ") else "",
                            break_long_words=False, break_on_hyphens=False)
    return wrapped.replace("\x00", " ") + "\n"


def _table(header, rows):
    lines = [header, ["---"] * len(header), *rows]
    return "".join("| " + " | ".join(row) + " |\n" for row in lines)


def values(name):
    return _wrap(f"`{name}`: " + ", ".join(f"`{m.name}` = `{m.value}`" for m in _find(name)))


def media_types():
    """One line for each derived value, with the media types that have it."""
    work = [m for m in taxonomy.MediaType if m not in taxonomy.PIPELINE_SENTINELS]
    out = []
    for title, key in (("PlaybackType", lambda m: f"`{taxonomy.infer_playback_type(m).name}`"),
                       ("Structure", lambda m: f"`{taxonomy.infer_structure(m).name}`"),
                       ("Quantum", lambda m: "`QUANTUM_SKIP`" if compare.RUNTIME_HASH_QUANTUM_S[m]
                        == compare.QUANTUM_SKIP else f"{compare.RUNTIME_HASH_QUANTUM_S[m]} s")):
        groups = {}
        for m in work:
            groups.setdefault(key(m), []).append(m.name)
        out.append(_wrap(f"**{title}.** " + " ".join(f"{k}: {_names(v)}." for k, v in groups.items())))
    return "\n".join(out)


def _type(annotation):
    if isinstance(annotation, str):
        return annotation
    if isinstance(annotation, typing.ForwardRef):
        return annotation.__forward_arg__
    origin, args = typing.get_origin(annotation), typing.get_args(annotation)
    if origin is typing.Annotated:
        return _type(args[0])
    if origin is typing.Union:
        rest = [_type(a) for a in args if a is not type(None)]
        return f"Optional[{', '.join(rest)}]" if type(None) in args else f"Union[{', '.join(rest)}]"
    if origin:
        return f"{origin.__name__.title()}[{', '.join(_type(a) for a in args)}]"
    return getattr(annotation, "__name__", str(annotation))


def _default(field):
    if field.is_required():
        return " (required)"
    value = field.get_default(call_default_factory=True)
    if isinstance(value, enum.Enum):
        return f" = {value.name}"
    if isinstance(value, pydantic.BaseModel):
        return f" = {type(value).__name__}()"
    return f' = "{value}"' if isinstance(value, str) else f" = {value}"


def fields(name):
    rows = (f"`{n}: {_type(f.annotation)}{_default(f)}`" for n, f in _find(name).model_fields.items())
    return _wrap(f"**`{name}`** " + ", ".join(rows))


def genres():
    constants = {k: v for k, v in vars(genre).items() if k.startswith("GENRE_")}
    assert all(k == f"GENRE_{v.upper()}" for k, v in constants.items())
    return _wrap(_names(constants.values()))


def id_keys():
    pairs = [f"`{k}` = `{v}`" for k, v in vars(external_ids).items()
             if k.isupper() and not k.startswith("_") and isinstance(v, str)]
    pairs += [""] * (-len(pairs) % 3)
    return _table(["Constant", "Constant", "Constant"], [pairs[i:i + 3] for i in range(0, len(pairs), 3)])


def constants():
    rank = compare._RELEASE_STATUS_RANK
    rows = [
        ("Thresholds", f"`TITLE_MIN` = {compare.TITLE_MIN}, `ARTIST_MIN` = {compare.ARTIST_MIN}, "
                       f"`YEAR_WINDOW` = {compare.YEAR_WINDOW}, `QUANTUM_SKIP` = {compare.QUANTUM_SKIP}"),
        ("Versions", f"`SPEC_VERSION` = {mediavocab.SPEC_VERSION}, "
                     f"`NORMALISE_TITLE_VERSION` = {normalize.NORMALISE_TITLE_VERSION}"),
        ("Fields that `compare` reads", _names(f for f, _ in compare._COMPARED)),
        ("Release fields of `release_hash`, in order", _names(compare._RELEASE_HASH_FIELDS)),
        ("`release_status` in `merge`, highest first",
         _names(s.name for s in sorted(rank, key=rank.get, reverse=True))),
    ]
    return "".join(_wrap(f"- {name}: {value}.") for name, value in rows)


def render(source):
    def block(match):
        name, _, argument = match[2].partition(":")
        make = {"values": values, "fields": fields, "media-types": media_types,
                "genres": genres, "id-keys": id_keys, "constants": constants}[name]
        return match[1] + (make(argument) if argument else make()) + match[3]
    return BLOCK.sub(block, source)


if __name__ == "__main__":
    stale = []
    for page in PAGES:
        old = page.read_text(encoding="utf-8")
        new = render(old)
        if new != old:
            stale.append(page.name)
            if "--check" not in sys.argv[1:]:
                page.write_text(new, encoding="utf-8")
    sys.exit(f"stale: {stale}" if stale and "--check" in sys.argv[1:] else 0)
