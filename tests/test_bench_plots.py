"""The figures and tables of docs/benchmarks.md show the committed benchmark results."""
import importlib.util
import json
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
if not (ROOT / "benchmarks").is_dir():
    pytest.skip("the sdist holds this test without benchmarks/", allow_module_level=True)

_SPEC = importlib.util.spec_from_file_location("bench_plots", ROOT / "scripts" / "bench_plots.py")
bench_plots = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(bench_plots)


@pytest.mark.parametrize("name", sorted(bench_plots.FIGURES))
def test_figure_data_is_the_committed_result(name):
    stem, data, _, _ = bench_plots.FIGURES[name]
    assert json.loads((bench_plots.IMG / f"{stem}.json").read_text(encoding="utf-8")) == data()
    assert (bench_plots.IMG / f"{stem}.png").stat().st_size > 0


def test_tables_and_alt_texts_are_current():
    page = bench_plots.PAGE.read_text(encoding="utf-8")
    assert len(bench_plots.BLOCK.findall(page)) == len(bench_plots.FIGURES)
    assert bench_plots.render(page) == page, "run python scripts/bench_plots.py"
