"""The committed match set is sound and its committed scores are current."""
import importlib.util
import json
from collections import Counter
from pathlib import Path

FOLDER = Path(__file__).parent.parent / "benchmarks" / "match"

_spec = importlib.util.spec_from_file_location("match_run", FOLDER / "run.py")
run = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(run)


def _side(side):
    return side["source"], side["id"]


def test_no_pair_twice_or_with_two_answers():
    seen = Counter(tuple(sorted([_side(r["a"]), _side(r["b"])])) for r in run.load())
    assert [key for key, count in seen.items() if count > 1] == []


def test_hard_negatives_are_there():
    kinds = Counter(r["kind"] for r in run.load())
    for kind in ("same_author_other_volume", "spin_off", "remake_near_runtime", "two_parts"):
        assert kinds[kind] >= 30, (kind, kinds[kind])


def test_common_true_pairs_are_there():
    kinds = Counter(r["kind"] for r in run.load() if r["same"])
    for kind in ("number_spelling", "digits_and_signs", "and_sign", "article_position", "accent", "apostrophe", "packaging_word"):
        assert kinds[kind] >= 5, (kind, kinds[kind])


def test_the_outside_id_decides():
    for row in run.load():
        a, b = row["a"]["outside_ids"], row["b"]["outside_ids"]
        assert (a == b) is row["same"], (row["a"], row["b"])


def test_size_and_balance():
    rows = run.load()
    per_medium = Counter(r["medium"] for r in rows)
    negatives = [r for r in rows if not r["same"]]
    assert len(rows) >= 1000
    assert all(per_medium[m] >= 100 for m in ("film", "series", "episode", "music", "book", "anime"))
    assert per_medium["film"] >= 300
    easy = ("other_title", "other_season", "cut_title")
    assert sum(r["kind"] not in easy for r in negatives) * 2 >= len(negatives)


def test_one_comparison_of_two_works_counts_once():
    seen = Counter(tuple(sorted(json.dumps(r[s]["outside_ids"], sort_keys=True) for s in "ab"))
                   for r in run.load())
    assert [key for key, count in seen.items() if count > 1] == []


def test_the_readme_shows_both_headline_lines():
    results = json.loads((FOLDER / "results.json").read_text(encoding="utf-8"))
    readme = (FOLDER / "README.md").read_text(encoding="utf-8")
    for line in [key for key in results if key.startswith("headline")]:
        figures = " | ".join(f"{results[line][k]:.3f}" for k in ("precision", "recall", "f1"))
        assert f"| `{line}` | {figures} |" in readme


def test_committed_scores_equal_a_fresh_run():
    committed = json.loads((FOLDER / "results.json").read_text(encoding="utf-8"))
    fresh = run.run()
    # The version moves with each release; the figures must not move unseen.
    committed.pop("mediavocab")
    fresh.pop("mediavocab")
    assert committed == fresh
