"""Write the figures and tables of docs/benchmarks.md from the committed benchmark results.

``python scripts/bench_plots.py`` needs matplotlib to draw. With ``DOCS_FIGURES_DATA_ONLY``
set it writes the data and the tables only.

The test compares the data, the tables and the alt texts, not the images: draw the
figures again after each change of the results.
"""
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
IMG = ROOT / "docs" / "img"
PAGE = ROOT / "docs" / "benchmarks.md"
BLOCK = re.compile(r"(<!-- figure: (\S+) -->\n).*?(<!-- /figure -->)", re.S)


def _results(name):
    return json.loads((ROOT / "benchmarks" / name / "results.json").read_text(encoding="utf-8"))


def match_data():
    """One row for each medium, the lowest recall first. A medium without different pairs
    has no precision: each of its matches is right by construction."""
    rows = [{"name": medium, "same": s["positive"], "different": s["negative"],
             "precision": s["precision"] if s["negative"] else None, "recall": s["recall"]}
            for medium, s in _results("match")["by_medium"].items()]
    return sorted(rows, key=lambda r: r["recall"])


def titles_data():
    """One row for each kind of name, the lowest F1 first."""
    rows = [{"name": kind, "names": s["rows"], "f1": s["f1"], "exact": s["exact"],
             "title_right": s["by_field"]["title"]["right"],
             "source_format_f1": s["by_field"]["source_format"]["f1"]}
            for kind, s in _results("titles")["by_kind"].items()]
    return sorted(rows, key=lambda r: r["f1"])


def _number(value):
    return "none" if value is None else f"{value:.3f}"


def _table(header, rows):
    lines = [header, [":---"] + ["---:"] * (len(header) - 1), *rows]
    return "".join("| " + " | ".join(map(str, row)) + " |\n" for row in lines)


def match_block(rows):
    full = [r for r in rows if r["different"]]
    worst = min(full, key=lambda r: r["precision"])
    alt = (f"compare_signals has its lowest precision on {worst['name']} ({worst['precision']:.2f}); recall goes "
           f"from {full[0]['recall']:.2f} ({full[0]['name']}) to {full[-1]['recall']:.2f} ({full[-1]['name']}) "
           "in the media that have different pairs")
    return f"![{alt}](img/match-by-medium.png)\n\n" + _table(
        ["Medium", "Same pairs", "Different pairs", "Precision", "Recall"],
        [[r["name"], r["same"], r["different"], _number(r["precision"]), _number(r["recall"])] for r in rows])


def titles_block(rows):
    worst, second, third = [{**r, "name": r["name"].replace("_", " and ")} for r in rows[:3]]
    alt = (f"parse_title has its lowest F1 on {worst['name']} names ({worst['f1']:.2f}) and {second['name']} names "
           f"({second['f1']:.2f}); the next is {third['name']} names ({third['f1']:.2f})")
    titles = (f"The title is right in {worst['title_right']} of {worst['names']} {worst['name']} names and "
              f"{second['title_right']} of {second['names']} {second['name']} names. In the same names, the source\n"
              f"format has an F1 of {worst['source_format_f1']:.3f} and {second['source_format_f1']:.3f}.")
    return f"![{alt}](img/title-score-by-kind.png)\n\n" + _table(
        ["Kind of name", "Names", "F1", "All fields right"],
        [[r["name"].replace("_", " and "), r["names"], _number(r["f1"]), _number(r["exact"])] for r in rows]
    ) + f"\n{titles}\n"


def _bars(fig, theme, rows, series, label):
    ax = fig.subplots()
    height = 0.8 / len(series)
    for i, (key, title) in enumerate(series):
        places = [n + i * height for n in range(len(rows))]
        bars = ax.barh(places, [r[key] or 0 for r in rows], height, color=theme["series"][i], label=title)
        ax.bar_label(bars, [_number(r[key]) for r in rows], padding=3, fontsize=8, color=theme["muted"])
    ax.set_yticks([n + height * (len(series) - 1) / 2 for n in range(len(rows))], [label(r) for r in rows])
    ax.invert_yaxis()
    ax.set_xlim(0, 1.12)
    ax.grid(axis="y", visible=False)
    fig.legend(loc="outside upper center", ncols=len(series), frameon=False)


def draw_match(fig, theme, rows):
    _bars(fig, theme, rows, [("precision", "Precision"), ("recall", "Recall")],
          lambda r: f"{r['name']} ({r['same']} / {r['different']})")


def draw_titles(fig, theme, rows):
    _bars(fig, theme, rows, [("f1", "F1 of the fields"), ("exact", "Names with all fields right")],
          lambda r: f"{r['name'].replace('_', ' and ')} ({r['names']})")


FIGURES = {"match": ("match-by-medium", match_data, match_block, draw_match),
           "titles": ("title-score-by-kind", titles_data, titles_block, draw_titles)}


def render(page):
    def block(found):
        _, data, make, _ = FIGURES[found[2]]
        return found[1] + make(data()) + found[3]
    return BLOCK.sub(block, page)


if __name__ == "__main__":
    sys.path.insert(0, str(IMG))
    from plot_style import save

    for stem, data, _, draw in FIGURES.values():
        save(str(IMG / stem), draw, data())
    PAGE.write_text(render(PAGE.read_text(encoding="utf-8")), encoding="utf-8")
