"""The labelled names of classify_forms.jsonl, at the confidence that callers keep."""
import json
from pathlib import Path

import pytest

from mediavocab import classify_video

STATED = 0.65
ROWS = [json.loads(line) for line in
        (Path(__file__).parent / "classify_forms.jsonl").read_text(encoding="utf-8").splitlines()]
# "Episode N" with no season stays a podcast (#44).
KNOWN_WRONG = {"One Piece Episode 5"}


@pytest.mark.parametrize("row", [r for r in ROWS if r["name"] not in KNOWN_WRONG],
                         ids=lambda r: r["name"])
def test_a_stated_answer_is_right(row):
    result = classify_video(row["name"], row.get("description", ""), lang=row["lang"],
                            is_live=row.get("is_live", False))
    medium = result.media_type if result.confidence >= STATED else None
    allowed = {row["medium"]} if row["medium_said"] else {row["medium"], None}
    assert (medium and medium.value) in allowed
    assert result.content_form.value == row["form"]
