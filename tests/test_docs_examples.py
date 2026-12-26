"""The python blocks of each page run. The start pages, the quickstart and
the task guides print what their comments say."""
import contextlib
import io
import re
import textwrap
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
PAGES = sorted([ROOT / "README.md", *(ROOT / "docs").rglob("*.md")])


def _blocks(page):
    found = re.findall(r"^( *)```python\n(.*?)^\1```$", page.read_text(encoding="utf-8"), re.S | re.M)
    return [textwrap.dedent(code) for _, code in found]


def _name(page):
    return page.relative_to(ROOT).as_posix()


def _run(page):
    namespace = {"__name__": "__doc_example__"}
    with contextlib.redirect_stdout(io.StringIO()):
        for block in _blocks(page):
            exec(compile(block, _name(page), "exec"), namespace)
    return namespace


@pytest.mark.parametrize("page", [p for p in PAGES if _blocks(p)], ids=_name)
def test_page_examples_run(page):
    _run(page)


@pytest.mark.parametrize("name", [
    "README.md", "docs/index.md", "docs/quickstart.md", "docs/models.md", "docs/text-utilities.md", "docs/patterns/playback-type.md",
    *(f"docs/patterns/{page}.md" for page in ("matching", "storing", "box-sets", "radio", "writing-a-provider", "quality-and-ranking")),
])
def test_start_page_prints_what_it_says(name):
    code = "".join(_blocks(ROOT / name))
    said = re.findall(r"^ *print\(.*\) +# (.*)$", code, re.M)
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        exec(compile(code, name, "exec"), {"__name__": "__doc_example__"})
    assert said and said == out.getvalue().splitlines()


def test_the_store_keeps_the_pilot_of_each_series():
    page = _run(ROOT / "docs/patterns/storing.md")
    rows = []
    said = [page["add"](rows, page["Work"](title="Pilot", media_type=page["MediaType"].EPISODIC_SERIES,
                                          season=1, episode=1, series_title=name))
            for name in ("The Office", "Lost", "Lost")]
    assert said == ["added", "added", "merged"]
    assert [row["work"]["series_title"] for row in rows] == ["The Office", "Lost"]


def test_index_lists_every_page():
    listed = re.findall(r"^\| \[[^]]*\]\(([^)]+)\)", (ROOT / "docs/index.md").read_text(encoding="utf-8"), re.M)
    pages = {p.relative_to(ROOT / "docs").as_posix() for p in (ROOT / "docs").rglob("*.md")} - {"index.md"}
    assert sorted(listed) == sorted(pages)


def test_only_the_index_has_the_figure():
    """PyPI shows a mermaid block as source text."""
    assert "```mermaid" not in (ROOT / "README.md").read_text(encoding="utf-8")
    assert (ROOT / "docs/index.md").read_text(encoding="utf-8").count("```mermaid") == 1


def test_readme_links_work_outside_the_repo():
    targets = re.findall(r"\]\(([^)]+)\)", (ROOT / "README.md").read_text(encoding="utf-8"))
    repo = re.compile(r"https://github\.com/TigreGotico/mediavocab/(?:blob|tree)/dev/(.+)")
    paths = [repo.fullmatch(t) for t in targets]
    assert targets and all(paths) and all((ROOT / m[1]).exists() for m in paths)
