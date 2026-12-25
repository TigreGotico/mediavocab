"""The python blocks of the task guides run and print what their comments say."""
import contextlib
import io
import re
from pathlib import Path

import pytest

DOCS = Path(__file__).resolve().parents[1] / "docs" / "patterns"
GUIDES = ["matching.md", "storing.md", "box-sets.md", "radio.md", "writing-a-provider.md"]


@pytest.mark.parametrize("name", GUIDES)
def test_guide_prints_what_it_says(name):
    blocks = re.findall(r"^```python\n(.*?)^```$", (DOCS / name).read_text(encoding="utf-8"), re.S | re.M)
    code = "".join(blocks)
    said = re.findall(r"^ *print\(.*\) +# (.*)$", code, re.M)
    out = io.StringIO()
    namespace = {"__name__": "__doc_example__"}
    with contextlib.redirect_stdout(out):
        for block in blocks:
            exec(compile(block, name, "exec"), namespace)
    assert said and said == out.getvalue().splitlines()
