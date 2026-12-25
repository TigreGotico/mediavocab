"""Score ``compare_signals`` on fresh.jsonl with the other titles, and write the scores.

PYTHONPATH=. python benchmarks/match/fresh_score.py fresh_results_<commit>.json

The rules were frozen at e6d9ff0f before fresh.jsonl was drawn. They were narrowed
once after the first score, at 148e52dc: the subtitle rule holds for books only,
because examples from outside this sample ("Song" and "Song - Karaoke Version",
"Requiem" and "Requiem: Lacrimosa") are two pieces of music. A rule written after its
publication is not confirmed by it.
"""
import json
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


def signals(side: dict) -> Signals:
    found = titles.get((side["source"], side["id"]), [])
    if side["source"] == "dbpedia":
        found = [BRACKET.sub("", title) for title in found]
    other = sorted({title for title in found if title and title != side["signals"]["title"]})
    return Signals(**side["signals"], aka=other)


matched = [not compare_signals(signals(row["a"]), signals(row["b"])) for row in rows]


def scores(marks_out: tuple, kinds_out: tuple) -> dict:
    kept = [(row["same"], match) for i, (row, match) in enumerate(zip(rows, matched))
            if marks.get(i) not in marks_out and row["kind"] not in kinds_out]
    hits = sum(same and match for same, match in kept)
    positive = sum(same for same, _ in kept)
    found = sum(match for _, match in kept)
    return {"positive": positive, "negative": len(kept) - positive,
            "precision": round(hits / found, 4), "recall": round(hits / positive, 4),
            "f1": round(2 * hits / (found + positive), 4)}


results = {
    f"doubtful_{name}": {"headline": scores(out, ("different_title",)),
                         "without_one_side_lacks": scores(out, ("different_title", "one_side_lacks"))}
    for name, out in (("out", ("wrong", "doubtful")), ("in", ("wrong",)))
}
(HERE / sys.argv[1]).write_text(json.dumps(results, indent=1) + "\n", encoding="utf-8")
print(mediavocab.__file__)
print(json.dumps(results, indent=1))
