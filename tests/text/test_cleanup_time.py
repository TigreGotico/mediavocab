"""A long run of brackets or dashes takes a time that grows with its length (#157)."""
import time

import pytest

from mediavocab.text import parse_title


@pytest.mark.parametrize("unit", ["( ", "- ", "[ "])
def test_a_long_run_takes_no_long_time(unit):
    # 40,000 characters: about 30 s with a search that restarts at each of them.
    title = "X " + unit * 20000 + " foo"
    start = time.perf_counter()
    parse_title(title)
    assert time.perf_counter() - start < 5
