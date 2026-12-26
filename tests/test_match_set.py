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


def _ids(record):
    ids = record["outside_ids"]
    if "episode" in ids:
        keys = {("episode", ids["tvmaze_show"], ids["season"], ids["episode"])}
    else:
        keys = {(scheme, str(value)) for scheme, value in ids.items()}
    return keys | {(record["source"], str(record["id"]))}


def _fresh():
    return [json.loads(line) for line in (FOLDER / "fresh.jsonl").read_text(encoding="utf-8").splitlines()]


def test_the_fresh_sample_shares_no_id_with_the_set():
    used = set().union(*(_ids(row[side]) for row in run.load() for side in "ab"))
    assert [row for row in _fresh() if used & (_ids(row["a"]) | _ids(row["b"]))] == []


def test_each_mark_of_the_fresh_sample_points_at_its_pair():
    rows = _fresh()
    for line in (FOLDER / "fresh_labels.tsv").read_text(encoding="utf-8").splitlines()[1:]:
        number, mark, a, b, _ = line.split("\t")
        row = rows[int(number) - 1]
        assert (str(row["a"]["id"]), str(row["b"]["id"])) == (a, b)
        assert mark in ("wrong", "doubtful")


def test_the_readme_shows_the_fresh_results():
    readme = (FOLDER / "README.md").read_text(encoding="utf-8")
    for commit in ("e6d9ff0f", "148e52dc", "6b116559"):
        results = json.loads((FOLDER / f"fresh_results_{commit}.json").read_text(encoding="utf-8"))
        for key in ("with_aka", "without_aka"):
            row = results[key]["doubtful_out"]["headline"]
            cells = " | ".join(f"{row[k]:.3f} ({row[k + '_95'][0]:.3f} to {row[k + '_95'][1]:.3f})"
                               for k in ("precision", "recall", "f1"))
            assert cells in readme


def test_the_readme_counts_of_the_other_title_pairs():
    readme = (FOLDER / "README.md").read_text(encoding="utf-8")
    part = json.loads((FOLDER / "results.json").read_text(encoding="utf-8"))["aka"]
    for key, row in part["by_kind"].items():
        side, kind = key.split("/")
        matched = round(row["pairs"] * row["compare_signals_match"])
        same = "yes" if side == "positive" else "no"
        assert f"| `{kind}` | {same} | {row['pairs']} | {matched} |" in readme
    assert f"`aka.jsonl` holds {part['positive'] + part['negative']} pairs" in readme
    scored = json.loads((FOLDER / "results.json").read_text(encoding="utf-8"))["match_quality_without_aka"]
    assert (f"gives {scored['0.9']} of the {part['positive']} true pairs 0.9 or more with no `aka`, and "
            f"{scored['0.6']} of them 0.6 or more.") in " ".join(readme.split())
    counts = json.loads((FOLDER / "aka_counts.json").read_text(encoding="utf-8"))
    text = " ".join(readme.split())
    for sentence in ("Of {candidate_true_pairs} candidate pairs, `aka.py` drops {dropped_by_folding} whose",
                     "It drops {dropped_by_compare_signals} more", "{true_pairs_left} pairs are left",
                     "`aka.py` dropped {dropped_films_that_can_be_one} pairs"):
        assert sentence.format(**counts) in text


def test_committed_scores_equal_a_fresh_run():
    committed = json.loads((FOLDER / "results.json").read_text(encoding="utf-8"))
    fresh = run.run()
    # The version moves with each release; the figures must not move unseen.
    committed.pop("mediavocab")
    fresh.pop("mediavocab")
    assert committed == fresh


def test_the_hand_rows_and_the_aka_rows_have_scores_of_their_own():
    rows = run.load()
    other = [r for r in rows if not r["apart"] and r["kind"] != "different_title"]
    results = run.run()
    headline = results["headline"]
    assert headline["positive"] + headline["negative"] == len(other)
    for name in ("hand", "aka"):
        part = [r for r in rows if r["apart"] == name]
        assert results[name]["positive"] + results[name]["negative"] == len(part) > 0
