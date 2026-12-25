"""Titles come from strangers: a long run of one unit must not stall a parser."""
import time

import pytest

from mediavocab import classify_video
from mediavocab.text import parse_title

UNITS = ["-", " ", "- ", "(", ")", "( ", "()", "[", "]", "[]", "【", "|", " | ", ".", ":", "a ", "1 ", "#",
         "the ", "il ", "for ", "trailer ", "official trailer ", "the official trailer for ", "my ", "channel "]
HEADS = ["X ", "The Official Trailer for "]


@pytest.mark.parametrize("call", [parse_title, classify_video], ids=["parse_title", "classify_video"])
@pytest.mark.parametrize("unit", UNITS)
def test_a_long_repeat_takes_no_long_time(call, unit):
    for head in HEADS:
        title = head + unit * 5000 + " foo"
        start = time.perf_counter()
        call(title)
        assert time.perf_counter() - start < 10, (head, unit)
