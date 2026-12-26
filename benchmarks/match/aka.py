"""Draw aka.jsonl, the pairs that turn on an other title, from Wikidata (CC0 1.0).

PYTHONPATH=. python benchmarks/match/aka.py [answer.json]

It sends one query for the films of each film series with their English labels
and other names. With a saved answer of that query it sends nothing.
"""
import json
import random
import re
import sys
import unicodedata
import urllib.parse
import urllib.request
from collections import Counter, defaultdict
from itertools import combinations
from pathlib import Path

from mediavocab import Signals, compare_signals

HERE = Path(__file__).parent
# a film is an item of the class "film" (Q11424) or of a subclass, and not of "film series" (Q24856)
QUERY = """SELECT DISTINCT ?film ?filmLabel ?series ?seriesLabel ?year ?alias WHERE {
  ?series wdt:P31 wd:Q24856 . ?film wdt:P179 ?series .
  ?film wdt:P31 ?class . ?class wdt:P279* wd:Q11424 .
  FILTER NOT EXISTS { ?film wdt:P31/wdt:P279* wd:Q24856 }
  ?series rdfs:label ?seriesLabel FILTER(lang(?seriesLabel)="en")
  ?film rdfs:label ?filmLabel FILTER(lang(?filmLabel)="en")
  OPTIONAL { ?film skos:altLabel ?alias FILTER(lang(?alias)="en") }
  OPTIONAL { ?film wdt:P577 ?date BIND(YEAR(?date) AS ?year) }
}"""
SEED = "aka-1"
TRUE_PAIRS = 150
# an issue of a newsreel with no number of its own
PLACEHOLDER = re.compile(r"\?\?|\bNo\.? +001\b")
NUMERALS = {word: str(n) for words in ("i ii iii iv v vi vii viii ix x xi xii",
                                       "one two three four five six seven eight nine ten eleven twelve")
            for n, word in enumerate(words.split(), 1)}


def answer() -> list:
    if len(sys.argv) > 1:
        text = Path(sys.argv[1]).read_text(encoding="utf-8")
    else:
        request = urllib.request.Request(
            "https://query.wikidata.org/sparql?" + urllib.parse.urlencode({"query": QUERY}),
            headers={"Accept": "application/sparql-results+json", "User-Agent": "mediavocab-match-set"})
        with urllib.request.urlopen(request, timeout=90) as response:
            text = response.read().decode()
    return json.loads(text)["results"]["bindings"]


def records(rows: list) -> tuple:
    """The films and the series of the answer, each by its Wikidata id."""
    films, series = {}, {}
    for row in rows:
        ident = row["film"]["value"].rsplit("/", 1)[1]
        parent = row["series"]["value"].rsplit("/", 1)[1]
        film = films.setdefault(ident, {"title": row["filmLabel"]["value"], "years": set(), "aka": set()})
        series.setdefault(parent, {"title": row["seriesLabel"]["value"], "films": set()})["films"].add(ident)
        if "year" in row:
            film["years"].add(int(row["year"]["value"]))
        if "alias" in row:
            film["aka"].add(row["alias"]["value"])
    return films, series


def side(ident: str, title: str, aka=(), years=()) -> dict:
    signals = {"medium": "movie", "title": title}
    if years:
        signals["year"] = min(years)
    others = sorted(set(aka) - {title})
    if others:
        signals["aka"] = others
    return {"source": "wikidata", "id": ident, "licence": "CC0-1.0", "outside_ids": {"wikidata": ident},
            "signals": signals}


def pair(kind: str, same: bool, a: dict, b: dict) -> dict:
    return {"medium": "film", "kind": kind, "same": same, "a": a, "b": b}


def letters(title: str) -> str:
    return "".join(filter(str.isalnum, title.casefold()))


def headed(a: str, b: str) -> bool:
    """One title is the other behind a name and a colon, as in "Welt im Film:
    Nr. 1/1945" and "Nr. 1/1945". The two items can be one film."""
    return a.casefold().endswith(": " + b.casefold()) or b.casefold().endswith(": " + a.casefold())


def folded(title: str) -> str:
    """The title without accents, signs, articles and the spelling of a numeral."""
    plain = unicodedata.normalize("NFKD", title.casefold().replace("&", " and "))
    plain = "".join(c for c in plain if not unicodedata.combining(c))
    return "".join(NUMERALS.get(word, word) for word in re.findall(r"[^\W_]+", plain)
                   if word not in ("the", "a", "an"))


def joined_without_aka(row: dict) -> bool:
    a, b = (Signals(**{k: v for k, v in row[side]["signals"].items() if k != "aka"}) for side in ("a", "b"))
    return not compare_signals(a, b)


def used_ids() -> set:
    """The ids of the other parts of the set, which no row may share."""
    used = set()
    for name in ("pairs.jsonl", "hard.jsonl", "fresh.jsonl"):
        for line in (HERE / name).read_text(encoding="utf-8").splitlines():
            row = json.loads(line)
            for record in (row["a"], row["b"]):
                used |= {str(record["id"]), str(record["outside_ids"].get("wikidata"))}
    return used


def build() -> list:
    films, series = records(answer())
    used = used_ids()
    names_of = {ident: (film["title"], *film["aka"]) for ident, film in films.items()}
    films = {ident: film for ident, film in films.items()
             if ident not in used and not any(PLACEHOLDER.search(name) for name in names_of[ident])}
    dropped = Counter()
    pairs, names = [], defaultdict(set)
    for ident, film in films.items():
        for name in (film["title"], *film["aka"]):
            names[name.casefold()].add(ident)

    # Two films that share a name, with main titles that differ.
    shared = {tuple(sorted(two)) for found in names.values() for two in combinations(found, 2)}
    for one, two in sorted(shared):
        a, b = films[one], films[two]
        # Two titles that differ in signs only can be two items for one film.
        if letters(a["title"]) == letters(b["title"]) or headed(a["title"], b["title"]):
            dropped["one film"] += 1
        else:
            pairs.append(pair("shared_other_title", False, side(one, a["title"], a["aka"], a["years"]),
                              side(two, b["title"], b["aka"], b["years"])))

    # A record of a whole series, and a film that lists the name of the series.
    for parent, found in sorted(series.items()):
        name = found["title"].casefold()
        for ident in sorted(found["films"] & set(films)):
            film = films[ident]
            if name != film["title"].casefold() and name in {other.casefold() for other in film["aka"]}:
                pairs.append(pair("series_name", False, side(parent, found["title"]),
                                  side(ident, film["title"], film["aka"], film["years"])))

    # One film under an other name, where neither title holds the other one.
    true = []
    for ident, film in sorted(films.items()):
        title = film["title"].casefold()
        others = [name for name in sorted(film["aka"])
                  if name.casefold() not in title and title not in name.casefold() and len(names[name.casefold()]) == 1]
        if others and film["years"]:
            other = random.Random(f"{SEED}:{ident}").choice(others)
            row = pair("only_the_other_title", True, side(ident, other, years=film["years"]),
                       side(ident, film["title"], film["aka"], film["years"]))
            if folded(other) == folded(film["title"]):
                dropped["folded"] += 1
            elif joined_without_aka(row):
                dropped["joined"] += 1
            else:
                true.append(row)
    counts = {"candidate_true_pairs": dropped["folded"] + dropped["joined"] + len(true),
              "dropped_by_folding": dropped["folded"], "dropped_by_compare_signals": dropped["joined"],
              "true_pairs_left": len(true), "dropped_films_that_can_be_one": dropped["one film"]}
    (HERE / "aka_counts.json").write_text(json.dumps(counts, indent=1) + "\n", encoding="utf-8")
    pairs += random.Random(SEED).sample(true, min(TRUE_PAIRS, len(true)))
    return pairs


if __name__ == "__main__":
    rows = build()
    (HERE / "aka.jsonl").write_text(
        "".join(json.dumps(row, ensure_ascii=False, sort_keys=True) + "\n" for row in rows), encoding="utf-8")
    print(len(rows), "pairs")
