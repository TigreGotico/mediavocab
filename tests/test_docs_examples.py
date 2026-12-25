"""The python blocks of each page outside FRAGMENTS run. The start pages, the quickstart and
the task guides print what their comments say."""
import contextlib
import io
import re
import textwrap
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
PAGES = sorted([ROOT / "README.md", *(ROOT / "docs").rglob("*.md")])
#: Pages with blocks that are fragments and do not run on their own.
FRAGMENTS = {
    "docs/mediavocab_spec.md", "docs/models.md", "docs/taxonomy.md", "docs/text-utilities.md",
    "docs/patterns/playback-type.md",
    "docs/patterns/playlists-and-channels.md", "docs/patterns/quality-and-ranking.md",
    "docs/patterns/soundtracks.md",
}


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


@pytest.mark.parametrize("page", [p for p in PAGES if _blocks(p) and _name(p) not in FRAGMENTS], ids=_name)
def test_page_examples_run(page):
    _run(page)


@pytest.mark.parametrize("name", sorted(FRAGMENTS))
def test_fragment_page_still_fails(name):
    """A page whose blocks run leaves FRAGMENTS, so the list only gets shorter."""
    with pytest.raises((NameError, SyntaxError)):
        _run(ROOT / name)


@pytest.mark.parametrize("name", ["README.md", "docs/index.md", "docs/quickstart.md", *(
    f"docs/patterns/{page}.md" for page in ("matching", "storing", "box-sets", "radio", "writing-a-provider"))])
def test_start_page_prints_what_it_says(name):
    code = "".join(_blocks(ROOT / name))
    said = re.findall(r"^ *print\(.*\) +# (.*)$", code, re.M)
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        exec(compile(code, name, "exec"), {"__name__": "__doc_example__"})
    assert said and said == out.getvalue().splitlines()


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
