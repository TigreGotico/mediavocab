"""The labels of benchmarks/classify/names.jsonl."""
import json
import re
from collections import Counter
from pathlib import Path

import pytest

NAMES = Path(__file__).parents[1] / "benchmarks" / "classify" / "names.jsonl"

pytestmark = pytest.mark.skipif(not NAMES.exists(), reason="no benchmarks folder")

MARKS = {
    "movie": r"bluray|dvdrip|hdcam|1080p|movie",
    "episodic_series": r"season|saison|staffel|s\d\de\d\d|\d+x\d\d|miniseries",
    "radio": r"\bradio|radio\b|rádio|\bfm\b|\dfm",
    "podcast": r"podcast",
    "game": r"\bgames?\b|\bjeu\b|spiel\b|roguelike",
    "audiobook": r"\((un)?abridged\)",
    "tv": r"tv\b|channel|fernsehen|canal",
    "music": r"official (music )?video",
}
# The letters of a mark are part of another word.
NOT_SAID = {"ASTV"}


def rows() -> list:
    with NAMES.open(encoding="utf-8") as lines:
        return [json.loads(line) for line in lines]


def test_each_class_has_forty_names():
    named = rows()
    medium = Counter(r["medium"] for r in named if r["medium"])
    form = Counter(r["form"] for r in named)
    assert medium == dict.fromkeys(MARKS, 40)
    assert (form["trailer"], form["clip"]) == (40, 40)
    assert len({r["name"].casefold() for r in named}) == len(named) == 400


def test_a_name_says_its_medium_when_it_holds_a_mark():
    wrong = [r["name"] for r in rows() if r["medium"] and r["name"] not in NOT_SAID
             and r["medium_said"] != bool(re.search(MARKS[r["medium"]], r["name"], re.I))]
    assert wrong == []


def test_no_answer_is_the_right_one_for_a_bare_name():
    said = {r["name"]: r["medium_said"] for r in rows()}
    assert said["Ape"] is False
    assert said["The West Wing, Season 5"] is True
    assert said["The Mel Robbins Podcast"] is True
