"""Score ``parse_title`` on titles.jsonl and write results.json.

python benchmarks/titles/run.py
"""
import json
import unicodedata
from pathlib import Path

from mediavocab.text import parse_title
from mediavocab.version import __version__

HERE = Path(__file__).parent
FIELDS = ("title", "year", "season", "episode", "variant_kind", "packaging",
          "edition", "source_format", "language_hint", "aka")
# Names of files. parse_title reads titles, so the headline leaves these out.
FILE_NAMES = ("anime", "scene")


def load() -> list:
    with (HERE / "titles.jsonl").open(encoding="utf-8") as lines:
        return [json.loads(line) for line in lines]


def share(part: int, whole: int):
    return round(part / whole, 4) if whole else None


def comparable(field: str, value):
    """One form for the label and for the parser; None when there is no value."""
    if value is None or value == []:
        return None
    if field == "aka":
        return sorted(comparable("title", name) for name in value)
    if isinstance(value, int):
        return value
    text = " ".join(unicodedata.normalize("NFC", getattr(value, "value", value)).casefold().split())
    if field == "edition":
        return " ".join(w for w in text.split() if w not in ("edition", "version"))
    if field == "source_format":
        return text.replace("-", "").replace(" ", "")
    return text


def outcome(field: str, label, found):
    """"right", "wrong", "missed", or None when neither side has a value."""
    label, found = comparable(field, label), comparable(field, found)
    if found is None:
        return None if label is None else "missed"
    return "right" if found == label else "wrong"


def measure(row: dict) -> dict:
    result = parse_title(row["raw"])
    return {"kind": row["kind"],
            **{f: (outcome(f, row[f], getattr(result, f)), row[f] not in (None, [])) for f in FIELDS}}


def scores(rows: list, fields=FIELDS) -> dict:
    cells = [row[f] for row in rows for f in fields]
    right, wrong, missed = (sum(o == name for o, _ in cells) for name in ("right", "wrong", "missed"))
    labelled = sum(held for _, held in cells)
    precision, recall = share(right, right + wrong), share(right, labelled)
    return {
        "labelled": labelled, "right": right, "wrong": wrong, "missed": missed,
        "precision": precision, "recall": recall,
        "f1": share(2 * right, right + wrong + labelled),
    }


def group(rows: list) -> dict:
    exact = sum(all(row[f][0] in (None, "right") for f in FIELDS) for row in rows)
    return {"rows": len(rows), "exact": share(exact, len(rows)), **scores(rows)}


def run() -> dict:
    rows = [measure(row) for row in load()]
    kinds = sorted({r["kind"] for r in rows})
    titles = [r for r in rows if r["kind"] not in FILE_NAMES]
    return {
        "mediavocab": __version__,
        "headline": group(titles),
        "by_field": {f: scores(titles, (f,)) for f in FIELDS},
        "file_names": group([r for r in rows if r["kind"] in FILE_NAMES]),
        "all_names": group(rows),
        "by_kind": {
            kind: {**group(members), "by_field": {f: scores(members, (f,)) for f in FIELDS}}
            for kind in kinds for members in [[r for r in rows if r["kind"] == kind]]
        },
    }


if __name__ == "__main__":
    (HERE / "results.json").write_text(json.dumps(run(), indent=1) + "\n", encoding="utf-8")
