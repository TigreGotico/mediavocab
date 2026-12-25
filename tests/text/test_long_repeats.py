"""Titles come from strangers: a long run of one unit must not stall a parser."""
import time

import pytest

from mediavocab import classify_video
from mediavocab.text import parse_title

UNITS = ["-", " ", "- ", "(", ")", "( ", "()", "[", "]", "[]", "【", "|", " | ", ".", ":", "a ", "1 ", "#",
         "the ", "il ", "for ", "trailer ", "official trailer ", "the official trailer for ", "my ", "channel "]
# A pattern often goes on from a mark, so some heads end in one.
HEADS = ["X ", "X (Full Album) ", "X (Lyrics) ", "X [HD] ", "The Official Trailer for "]


@pytest.mark.parametrize("call", [parse_title, classify_video], ids=["parse_title", "classify_video"])
@pytest.mark.parametrize("unit", UNITS)
def test_a_long_repeat_takes_no_long_time(call, unit):
    # The short run first: a time that doubles with each repeat fails here, not in the long one.
    for count, limit in ((26, 1), (1000, 10)):
        for head in HEADS:
            title = head + unit * count + " foo"
            start = time.perf_counter()
            call(title)
            assert time.perf_counter() - start < limit, (head, unit, count)
