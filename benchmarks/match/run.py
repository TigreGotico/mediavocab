"""Score ``compare_signals`` on pairs.jsonl, hard.jsonl, hand.jsonl and aka.jsonl, and write results.json.

PYTHONPATH=. python benchmarks/match/run.py

It measures the mediavocab that Python imports, and prints its path.
"""
import json
from collections import defaultdict
from pathlib import Path

import mediavocab
from mediavocab import Signals, compare_signals, match_quality, signal_hash
from mediavocab.text.normalize import normalize
from mediavocab.version import __version__

HERE = Path(__file__).parent
# A title comparison cannot find these, so the headline figures leave them out.
OUTSIDE_HEADLINE = "different_title"
# Easy positive pairs. The figures without them are the ones to improve.
EASY = "one_side_lacks"


def load() -> list:
    rows = []
    for name in ("pairs.jsonl", "hard.jsonl", "hand.jsonl", "aka.jsonl"):
        with (HERE / name).open(encoding="utf-8") as lines:
            rows += [json.loads(line) | {"hard": name != "pairs.jsonl", "apart": name.split(".")[0]
                                         if name in ("hand.jsonl", "aka.jsonl") else None}
                     for line in lines]
    return rows


def share(part: int, whole: int):
    return round(part / whole, 4) if whole else None


def measure(row: dict) -> dict:
    a, b = Signals(**row["a"]["signals"]), Signals(**row["b"]["signals"])
    return {
        "medium": row["medium"], "kind": row["kind"], "same": row["same"], "hard": row["hard"],
        "match": not compare_signals(a, b),
        "hash": signal_hash(a) == signal_hash(b),
        "key": (normalize(a.title), a.medium) == (normalize(b.title), b.medium),
    }


def scores(rows: list) -> dict:
    same = [r for r in rows if r["same"]]
    matched = sum(r["match"] for r in rows)
    hits = sum(r["match"] for r in same)
    precision, recall = share(hits, matched), share(hits, len(same))
    f1 = share(2 * hits, matched + len(same))
    return {
        "positive": len(same), "negative": len(rows) - len(same),
        "precision": precision, "recall": recall, "f1": f1,
        "signal_hash_equal": share(sum(r["hash"] for r in same), len(same)),
        "match_key_equal": share(sum(r["key"] for r in same), len(same)),
        "match_key_collision": share(sum(r["key"] for r in rows if not r["same"]), len(rows) - len(same)),
    }


def by_kind(rows: list) -> dict:
    groups = defaultdict(list)
    for row in rows:
        groups["positive" if row["same"] else "negative", row["kind"]].append(row)
    return {
        f"{side}/{kind}": {
            "pairs": len(group),
            "share_of_side": share(len(group), sum(r["same"] == group[0]["same"] for r in rows)),
            "compare_signals_match": share(sum(r["match"] for r in group), len(group)),
            "signal_hash_equal": share(sum(r["hash"] for r in group), len(group)),
            "match_key_equal": share(sum(r["key"] for r in group), len(group)),
        }
        for (side, kind), group in sorted(groups.items())
    }


def false_matches(rows: list) -> dict:
    """The negative pairs of each medium and kind that compare_signals takes as one work."""
    groups = defaultdict(list)
    for row in rows:
        if not row["same"]:
            groups[f"{row['medium']}/{row['kind']}"].append(row["match"])
    return {key: {"pairs": len(m), "false_matches": sum(m)} for key, m in sorted(groups.items())}


def quality_without_other_names(rows: list) -> dict:
    """The true pairs that ``match_quality`` gives each score or more when neither record has ``aka``."""
    scored = [match_quality(*(Signals.model_validate({**row[side]["signals"], "aka": []}) for side in "ab"))
              for row in rows if row["same"]]
    return {str(least): sum(score >= least for score in scored) for least in (0.9, 0.6)}


def run() -> dict:
    rows, apart = [], {"hand": [], "aka": []}
    loaded = load()
    for row in loaded:
        (apart[row["apart"]] if row["apart"] else rows).append(measure(row))
    headline = [r for r in rows if r["kind"] != OUTSIDE_HEADLINE]
    hard = [r for r in headline if r["kind"] != EASY]
    plain = [r for r in headline if not r["hard"]]
    media = sorted({r["medium"] for r in rows})
    return {
        "mediavocab": __version__,
        "headline": scores(headline),
        "headline_without_one_side_lacks": scores(hard),
        "headline_without_hard": scores(plain),
        "headline_without_hard_or_one_side_lacks": scores([r for r in plain if r["kind"] != EASY]),
        "all_pairs": scores(rows),
        "false_matches": false_matches(rows),
        "by_medium": {m: scores([r for r in headline if r["medium"] == m]) for m in media},
        "by_medium_without_one_side_lacks": {
            m: scores([r for r in hard if r["medium"] == m]) for m in media},
        "by_kind": by_kind(rows),
        **{name: scores(part) | {"by_kind": by_kind(part)} for name, part in apart.items()},
        "match_quality_without_aka": quality_without_other_names([r for r in loaded if r["apart"] == "aka"]),
    }


if __name__ == "__main__":
    print("measuring", Path(mediavocab.__file__).parent)
    (HERE / "results.json").write_text(json.dumps(run(), indent=1) + "\n", encoding="utf-8")
