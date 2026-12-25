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
    """One row for each kind of name: titles first, then file names, the lowest F1 first.
    The first row is the headline, the titles without the file names."""
    results = _results("titles")
    rows = [{"name": kind, "names": s["rows"], "f1": s["f1"], "exact": s["exact"],
             "title_right": s["by_field"]["title"]["right"],
             "source_format_f1": s["by_field"]["source_format"]["f1"],
             "file_names": kind in ("anime", "scene")}
            for kind, s in results["by_kind"].items()]
    headline = results["headline"]
    total = {"name": "titles without file names", "names": headline["rows"], "f1": headline["f1"],
             "exact": headline["exact"], "file_names": False, "all_names": results["all_names"]["rows"],
             "all_names_f1": results["all_names"]["f1"]}
    return [total, *sorted(rows, key=lambda r: (r["file_names"], r["f1"]))]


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
    rows = [{**r, "name": r["name"].replace("_", " and ")} for r in rows]
    total = rows[0]
    worst = next(r for r in rows[1:] if not r["file_names"])
    first, second = [r for r in rows if r["file_names"]]
    alt = (f"parse_title has an F1 of {total['f1']:.2f} on the titles without file names, lowest on {worst['name']} names "
           f"({worst['f1']:.2f}); on file names it has {first['f1']:.2f} ({first['name']}) and "
           f"{second['f1']:.2f} ({second['name']})")
    files = (f"The {first['name']} and {second['name']} names are file names, so the first row leaves them out.\n"
             f"Over all {total['all_names']} names, the same parser has an F1 of {total['all_names_f1']:.3f}. "
             f"The difference\nfrom {total['f1']:.3f} comes from the names in the figure, not from the parser.\n"
             f"The title is right in {first['title_right']} of {first['names']} {first['name']} names and "
             f"{second['title_right']} of {second['names']} {second['name']} names. In the\n"
             f"same names, the source format has an F1 of {first['source_format_f1']:.3f} and "
             f"{second['source_format_f1']:.3f}.")
    return f"![{alt}](img/title-score-by-kind.png)\n\n" + _table(
        ["Kind of name", "Names", "F1", "All fields right"],
        [[r["name"] + (" (file names)" if r["file_names"] else ""), r["names"], _number(r["f1"]),
          _number(r["exact"])] for r in rows]
    ) + f"\n{files}\n"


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
          lambda r: f"{r['name'].replace('_', ' and ')} ({r['names']}{', file names' if r['file_names'] else ''})")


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
