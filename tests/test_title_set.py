"""The committed title set is sound and its committed scores are current."""
import importlib.util
import json
import re
from collections import Counter
from pathlib import Path

import pytest

FOLDER = Path(__file__).parent.parent / "benchmarks" / "titles"
if not FOLDER.is_dir():
    pytest.skip("the sdist holds this test without benchmarks/", allow_module_level=True)

_spec = importlib.util.spec_from_file_location("title_run", FOLDER / "run.py")
run = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(run)


VARIANTS = {"directors", "extended", "theatrical", "remastered", "colorized", "upscaled", "fanedit"}
PACKAGINGS = {"deluxe", "reissue", "box_set"}
LANGUAGES = {"dubbed", "subbed", "multi", "de", "en", "es", "fr", "it", "ja", "ko", "nl", "pt", "zh"}
# What a name must hold before it can have the source.
SOURCES = {
    "Blu-ray": r"blu.?ray|bdrip|brrip|(?<![a-z])bd", "4K UHD": r"uhd", "DVD": r"dvd",
    "HDTV": r"hdtv|pdtv|tvrip|dvb|(?<![a-z])tv(?![a-z])", "WEB": r"web", "VHS": r"vhs",
    "LaserDisc": r"(?<![a-z])ld(?![a-z])|laser", "Cinema": r"(?<![a-z])cam(?![a-z])|hdcam",
    "CD": r"(?<![a-z])cd", "Vinyl": r"vinyl", "Cassette": r"cassette",
}

# A source word that names no source where it stands.
NO_SOURCE = {
    "[AnimeRG] Ushio to Tora (TV) - 02 [720p] [Xcelent].mkv",
    "Ookiku Furikabutte S2 - 09 (Central Anime) [BD841253].mkv",
    "OPPENHEIMER (2023) Official Trailer | 4K UHD",
}
# Season and episode written as one number.
COMPACT = {"the.100.109.hdtv-lol.mp4"}


def occurs(value, raw: str) -> bool:
    """The words of the value are in the name, in the same order."""
    text, at = raw.replace("_", " ").casefold(), 0
    for word in re.findall(r"[^\W_]+", str(value).casefold()):
        at = text.find(word, at)
        if at < 0:
            return False
        at += len(word)
    return True


def test_each_label_is_in_its_name():
    wrong = [(r["raw"], field, value)
             for r in run.load()
             for field in ("title", "year", "season", "episode", "edition", "aka")
             for value in (r[field] if field == "aka" else [r[field]])
             if value is not None and not occurs(value, r["raw"])]
    assert wrong == []


def test_numbers_are_whole_numbers_of_the_name():
    wrong = [(r["raw"], field, r[field])
             for r in run.load() if r["raw"] not in COMPACT
             for field in ("year", "season", "episode")
             if r[field] is not None and not re.search(rf"(?<!\d)0*{r[field]}(?!\d)", r["raw"])]
    assert wrong == []


def test_a_source_word_has_a_source():
    words = "|".join(SOURCES.values())
    unlabelled = {r["raw"] for r in run.load()
                  if r["source_format"] is None and re.search(words, r["raw"], re.I)}
    assert unlabelled == NO_SOURCE


def test_closed_fields_hold_known_values():
    wrong = []
    for r in run.load():
        for field, known in (("variant_kind", VARIANTS), ("packaging", PACKAGINGS),
                             ("language_hint", LANGUAGES)):
            if r[field] is not None and r[field] not in known:
                wrong.append((r["raw"], field, r[field]))
        source = r["source_format"]
        if source is not None and not (source in SOURCES and re.search(SOURCES[source], r["raw"], re.I)):
            wrong.append((r["raw"], "source_format", source))
    assert wrong == []


def test_no_name_twice():
    seen = Counter(" ".join(r["raw"].casefold().split()) for r in run.load())
    assert [raw for raw, count in seen.items() if count > 1] == []


def test_rows_are_complete():
    for row in run.load():
        assert set(row) == {"raw", "kind", "source", "licence", *run.FIELDS}, row["raw"]
        assert row["title"] and row["source"] and row["licence"], row["raw"]


def test_size_of_each_kind():
    rows = run.load()
    per_kind = Counter(r["kind"] for r in rows)
    assert len(rows) >= 500
    assert all(per_kind[k] >= 60 for k in (
        "scene", "anime", "portuguese", "japanese", "video", "podcast_radio", "plain")), per_kind


def test_committed_scores_equal_a_fresh_run():
    committed = json.loads((FOLDER / "results.json").read_text(encoding="utf-8"))
    fresh = run.run()
    # The version moves with each release; the figures must not move unseen.
    committed.pop("mediavocab", None)
    fresh.pop("mediavocab")
    # The message holds the figures to commit, so that a CI log shows them.
    assert committed == fresh, json.dumps(fresh)


def test_file_names_are_scored_apart_from_the_headline():
    result = run.run()
    files = result["by_kind"]["anime"]["rows"] + result["by_kind"]["scene"]["rows"]
    assert result["file_names"]["rows"] == files
    assert result["headline"]["rows"] == len(run.load()) - files
    assert result["by_field"]["title"]["labelled"] == result["headline"]["rows"]
    assert result["all_names"]["rows"] == len(run.load())
    readme = (FOLDER / "README.md").read_text(encoding="utf-8")
    for key in ("headline", "file_names", "all_names"):
        assert f"{result[key]['rows']} names" in readme and f"{result[key]['f1']:.3f}" in readme
