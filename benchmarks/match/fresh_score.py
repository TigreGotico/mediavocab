"""Score ``compare_signals`` on fresh.jsonl, with and without ``aka``.

PYTHONPATH=. python benchmarks/match/fresh_score.py fresh_results_<commit>.json

It sends no request: the other titles of the records are in fresh_titles.json.
"""
import json
import math
import random
import re
import sys
from pathlib import Path

import mediavocab
from mediavocab import Signals, compare_signals

HERE = Path(__file__).parent
BRACKET = re.compile(r"\s*[(（][^()（）]*[)）]$")

rows = [json.loads(line) for line in (HERE / "fresh.jsonl").read_text(encoding="utf-8").splitlines()]
marks = {int(line.split("\t")[0]) - 1: line.split("\t")[1]
         for line in (HERE / "fresh_labels.tsv").read_text(encoding="utf-8").splitlines()[1:]}
titles = {(source, ident): found
          for source, ident, found in json.loads((HERE / "fresh_titles.json").read_text(encoding="utf-8"))}


def signals(side: dict, aka: bool) -> Signals:
    if not aka:
        return Signals(**side["signals"])
    found = titles.get((side["source"], side["id"]), [])
    if side["source"] == "dbpedia":
        found = [BRACKET.sub("", title) for title in found]
    other = sorted({title for title in found if title and title != side["signals"]["title"]})
    return Signals(**side["signals"], aka=other)


def wilson(part: int, whole: int) -> list:
    """The 95 % interval of a share."""
    z, p = 1.96, part / whole
    centre = (p + z * z / (2 * whole)) / (1 + z * z / whole)
    half = z * math.sqrt(p * (1 - p) / whole + z * z / (4 * whole * whole)) / (1 + z * z / whole)
    return [round(centre - half, 3), round(centre + half, 3)]


def f1(pairs: list) -> float:
    both = sum(same and match for same, match in pairs)
    either = sum(same for same, _ in pairs) + sum(match for _, match in pairs)
    return 2 * both / either if either else 0.0


def scores(matched: list, marks_out: tuple, kinds_out: tuple) -> dict:
    kept = [(row["same"], match) for i, (row, match) in enumerate(zip(rows, matched))
            if marks.get(i) not in marks_out and row["kind"] not in kinds_out]
    hits = sum(same and match for same, match in kept)
    positive = sum(same for same, _ in kept)
    found = sum(match for _, match in kept)
    draws = random.Random(1)
    sample = sorted(f1(draws.choices(kept, k=len(kept))) for _ in range(2000))
    return {"positive": positive, "negative": len(kept) - positive,
            "precision": round(hits / found, 3), "precision_95": wilson(hits, found),
            "recall": round(hits / positive, 3), "recall_95": wilson(hits, positive),
            "f1": round(f1(kept), 3), "f1_95": [round(sample[50], 3), round(sample[1949], 3)]}


results = {"mediavocab": mediavocab.__version__}
for name, aka in (("with_aka", True), ("without_aka", False)):
    matched = [not compare_signals(signals(row["a"], aka), signals(row["b"], aka)) for row in rows]
    results[name] = {
        f"doubtful_{doubt}": {"headline": scores(matched, out, ("different_title",)),
                              "without_one_side_lacks": scores(matched, out, ("different_title", "one_side_lacks"))}
        for doubt, out in (("out", ("wrong", "doubtful")), ("in", ("wrong",)))}
(HERE / sys.argv[1]).write_text(json.dumps(results, indent=1) + "\n", encoding="utf-8")
print(mediavocab.__file__)
for name in ("with_aka", "without_aka"):
    for doubt, lines in results[name].items():
        for line, row in lines.items():
            print(name, doubt, line, *(f"{row[k]:.3f} {row[k + '_95']}" for k in ("precision", "recall", "f1")))
