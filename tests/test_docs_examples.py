"""The python blocks of the README and docs pages run, and print what their comments say."""
import contextlib
import io
import re
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
PAGES = sorted([ROOT / "README.md", *(ROOT / "docs").rglob("*.md")])
#: Pages with blocks that are fragments and do not run on their own.
FRAGMENTS = {
    "docs/mediavocab_spec.md", "docs/models.md", "docs/taxonomy.md", "docs/text-utilities.md",
    "docs/patterns/box-sets.md", "docs/patterns/playback-type.md",
    "docs/patterns/playlists-and-channels.md", "docs/patterns/quality-and-ranking.md",
    "docs/patterns/writing-a-provider.md",
}


def _blocks(page):
    return re.findall(r"^```python\n(.*?)^```$", page.read_text(encoding="utf-8"), re.S | re.M)


def _name(page):
    return page.relative_to(ROOT).as_posix()


@pytest.mark.parametrize("page", [p for p in PAGES if _blocks(p) and _name(p) not in FRAGMENTS], ids=_name)
def test_page_examples_run(page):
    namespace = {"__name__": "__doc_example__"}
    with contextlib.redirect_stdout(io.StringIO()):
        for block in _blocks(page):
            exec(compile(block, _name(page), "exec"), namespace)


@pytest.mark.parametrize("name", ["README.md", "docs/index.md"])
def test_start_page_prints_what_it_says(name):
    code = "".join(_blocks(ROOT / name))
    said = re.findall(r"^print\(.*?\) +# (.*)$", code, re.M)
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        exec(compile(code, name, "exec"), {"__name__": "__doc_example__"})
    assert said and said == out.getvalue().splitlines()


def test_index_lists_every_page():
    listed = re.findall(r"^\| \[[^]]*\]\(([^)]+)\)", (ROOT / "docs/index.md").read_text(encoding="utf-8"), re.M)
    pages = {p.relative_to(ROOT / "docs").as_posix() for p in (ROOT / "docs").rglob("*.md")} - {"index.md"}
    assert sorted(listed) == sorted(pages)


def test_readme_and_index_show_one_figure():
    figures = [re.findall(r"^```mermaid\n.*?^```$", (ROOT / name).read_text(encoding="utf-8"), re.S | re.M)
               for name in ("README.md", "docs/index.md")]
    assert len(figures[0]) == 1 and figures[0] == figures[1]
