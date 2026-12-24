"""Negative pairs that a lenient rule could take for one work.

python benchmarks/match/hard.py CACHE_DIR DATA_DIR

Each kind comes from a rule on titles, names and ids. Nothing here asks
mediavocab what it would answer. Each part keeps its result in CACHE_DIR, so a
stopped run goes on with the next part.
"""
import json
import re
import sys
from pathlib import Path

import build as kit
import pyarrow.parquet as pq
from fetch import Fetcher

SELECTIONS = {"poems", "selected poems", "collected poems", "complete poems", "selected stories",
              "collected stories", "short stories", "selected works", "collected works",
              "selected essays", "essays", "plays", "selected plays", "letters", "selected letters"}
# Short artist names that other artists' names hold, and titles that many artists use.
NAMES = ("Prince", "Queen", "James", "America", "Nelly", "Bush", "Genesis", "Nirvana",
         "Kiss", "Air", "Eve", "Joe", "Sam", "Tiffany", "Usher", "Seal", "Heart", "Muse")
TITLES = ("Love", "Angel", "Alive", "Dreams", "Forever", "Heaven", "Stay", "Hold On", "Home",
          "Gold", "One", "Crazy", "Summer", "Believe", "Freedom", "Paradise", "Tonight", "Run")
SHOWS = 110  # further TVmaze episode lists for the two-part stories


def numbered(title, subtitle):
    """(stem, number) of a volume or a yearly issue, or None."""
    for text, stem in ((title, None), (subtitle or "", title)):
        found = (re.search(r"(?i)^(.*?)[\s,:(\[]*\b(?:vol(?:ume)?\.?|book|part|tome|band)\s*(\d+|[ivx]+)\b[)\]]?\s*$", text)
                 or re.search(r"^(.*?)[\s,:(\[]+((?:19|20)\d\d)[)\]]?\s*$", text))
        if found and kit.fold(stem or found[1]):
            return kit.fold(stem or found[1]), found[2].lower()
    return None


def inside(a, b):
    """True when the shorter name is a whole run of words of the longer one."""
    short, long = sorted([a.split(), b.split()], key=len)
    return 0 < len(short) < len(long) and f" {' '.join(short)} " in f" {' '.join(long)} "


def scan_books(data, cache):
    """Open Library works with one author, grouped for the three book rules."""
    path = cache / "hard-books.json"
    if path.exists():
        return json.loads(path.read_text(encoding="utf-8"))
    volumes, selections, titles = {}, {}, {}
    columns = ["olid", "title", "subtitle", "authors", "author_key", "first_publish_year"]
    for part in sorted(data.glob("openlibrary-books-*.parquet")):
        for batch in pq.ParquetFile(part).iter_batches(columns=columns):
            for row in batch.to_pylist():
                if not (row["olid"] and row["olid"].endswith("W") and row["title"]
                        and row["authors"] and len(row["authors"]) == 1 and row["author_key"]):
                    continue
                writer = kit.fold(row["authors"][0])
                found = numbered(row["title"], row["subtitle"])
                if found:
                    volumes.setdefault(f"{writer}|{found[0]}", {})[found[1]] = row
                if kit.fold(row["title"]) in SELECTIONS and row["subtitle"]:
                    selections.setdefault(f"{writer}|{kit.fold(row['title'])}", {})[kit.fold(row["subtitle"])] = row
                group = titles.setdefault(" ".join(row["title"].casefold().split()), {})
                if len(group) < 4:
                    group.setdefault(writer, row)
    found = {
        "volumes": {k: list(v.values())[:6] for k, v in volumes.items() if len(v) > 1},
        "selections": {k: list(v.values())[:6] for k, v in selections.items() if len(v) > 1},
        "names": {k: list(v.values()) for k, v in titles.items()
                  if any(inside(a, b) for a in v for b in v)},
    }
    path.write_text(json.dumps(found, ensure_ascii=False), encoding="utf-8")
    return found


def books(f, pairs, data, cache):
    found = scan_books(data, cache)

    def made(rows):
        return [kit.record("openlibrary", r["olid"], {"openlibrary_work": r["olid"]},
                           title=r["title"], artist=r["authors"][0], medium="book",
                           year=r["first_publish_year"] or None) for r in rows]

    for name, kind, count in (("volumes", "same_author_other_volume", 60),
                              ("selections", "same_author_other_selection", 30),
                              ("names", "name_inside_name", 40)):
        chosen = kit.take(found[name], 600, str)
        groups = {k: made(found[name][k]) for k in chosen}
        if name == "names":
            def differs(a, b):
                x, y = (kit.fold(r["signals"]["artist"]) for r in (a, b))
                return inside(x, y) and a["signals"].get("year") != b["signals"].get("year")
        else:
            def differs(a, b):
                return a["outside_ids"] != b["outside_ids"]
        pairs.negatives("book", groups, kind, count, differs)


def music_searches(f):
    """The searches of the music part, a part of their own because they are slow."""
    for name in NAMES:
        kit.mb_search(f, "release-group", f'artist:"{name}"')
    for title in TITLES:
        kit.mb_search(f, "release-group", f'releasegroup:"{title}"')


def music(f, pairs):
    def search(entity, query):
        out = []
        for item in kit.mb_search(f, entity, query):
            credit = item.get("artist-credit", [])
            if len(credit) != 1:
                continue
            made = (kit.release_group if entity == "release-group" else kit.recording)(item)
            made.pop("type", None)
            out.append((made, credit[0]["artist"]["id"]))
        return out

    found = []
    for name in NAMES:
        found += search("release-group", f'artist:"{name}"')
    for title in TITLES:
        found += search("release-group", f'releasegroup:"{title}"')
    artist = {made["id"]: ident for made, ident in found}
    groups = kit.grouped([made for made, _ in found])

    def differs(a, b):
        x, y = (kit.fold(r["signals"]["artist"]) for r in (a, b))
        return artist[a["id"]] != artist[b["id"]] and inside(x, y)

    # Keep only the records that have a partner: a group is cut to six.
    groups = {k: [r for r in v if any(differs(r, other) for other in v)] for k, v in groups.items()}
    pairs.negatives("music", groups, "name_inside_name", 40, differs)


def spin_offs(f, pairs, data, cache):
    """A show "X" and a show "X: Y"."""
    table = pq.read_table(data / "tvmaze-shows-train-00000-of-00001.parquet").to_pylist()
    holders = {}
    for row in table:
        if row["imdb_id"] and row["name"] and row["type"] in ("Scripted", "Animation"):
            holders.setdefault(row["imdb_id"], []).append(row)
    shows = [rows[0] for rows in holders.values() if len(rows) == 1]
    named = {}
    for row in shows:
        named.setdefault(kit.fold(row["name"]), []).append(row)
    for medium, wanted in (("series", False), ("anime", True)):
        groups = {}
        for row in shows:
            head = re.split(r": | [-–—] ", row["name"])[0]
            japanese = row["type"] == "Animation" and row["language"] == "Japanese"
            bases = named.get(kit.fold(head), [])
            if head != row["name"] and len(bases) == 1 and japanese == wanted and (wanted or row["type"] == "Scripted"):
                groups[f"{head}|{row['imdb_id']}"] = [kit.tvmaze_show(bases[0]), kit.tvmaze_show(row)]
        pairs.negatives(medium, groups, "spin_off", 35, lambda a, b: a["outside_ids"] != b["outside_ids"])


def dbpedia_records(f, uris):
    """The English record of each IMDb id in ``uris``."""
    data = {uri: {} for uri in uris.values()}
    ordered = sorted(data)
    for start in range(0, len(ordered), 75):
        block = " ".join(f"<{u}>" for u in ordered[start:start + 75])
        for row in kit.dbpedia(f, f"""SELECT ?f ?label ?seconds ?who WHERE {{
 VALUES ?f {{ {block} }} ?f rdfs:label ?label . FILTER(lang(?label) = 'en')
 OPTIONAL {{ ?f dbo:runtime ?seconds }}
 OPTIONAL {{ ?f dbo:director/rdfs:label ?who FILTER(lang(?who)='en') }} }}"""):
            for field, value in row.items():
                data[row["f"]].setdefault(field, set()).add(value)

    def bare(text):
        # A trailing bracket is Wikipedia's page disambiguator, not the name.
        return re.sub(r"\s*\([^()]*\)$", "", text) if text else text

    out = {}
    for imdb, uri in uris.items():
        if "label" in data[uri]:
            seconds = kit.one(data[uri].get("seconds", ()))
            out[imdb] = kit.record(
                "dbpedia", uri.rsplit("/", 1)[1] + "@en", {"imdb": imdb},
                title=bare(min(data[uri]["label"])), medium="movie",
                runtime=float(seconds) if seconds else None,
                artist=bare(kit.one(data[uri].get("who", ()))))
    return out


def films(f, pairs):
    links = f.sparql("""SELECT ?x ?y WHERE {
 ?a wdt:P31 wd:Q11424 ; wdt:P144 ?b ; wdt:P345 ?x ; wdt:P2047 ?r ; rdfs:label ?m .
 ?b wdt:P31 wd:Q11424 ; wdt:P345 ?y ; wdt:P2047 ?s ; rdfs:label ?m .
 FILTER(lang(?m)='en' && ?x != ?y && ABS(?r - ?s) <= 0.1 * ?s) }""")
    links = kit.take({(r["x"], r["y"]) for r in links}, 70, str)
    wd = kit.wikidata(f, "P345", sorted({i for pair in links for i in pair}), "imdb", who="P57")
    # Every second pair takes one side from DBpedia, which often has no year.
    known = {i: uris[0] for i, uris in kit.dbpedia_films(f).items() if len(uris) == 1}
    other = dbpedia_records(f, {y: known[y] for i, (_, y) in enumerate(links) if i % 2 and y in known})
    groups = {}
    for x, y in links:
        b = other.get(y) or wd.get(y)
        if x in wd and b:
            groups[(x, y)] = [kit.with_medium(wd[x], "movie"), kit.with_medium(b, "movie")]
    pairs.negatives("film", groups, "remake_near_runtime", 45)

    for kind, where in (
            ("spin_off", """?a wdt:P31 wd:Q11424 ; wdt:P155|wdt:P144 ?b ; wdt:P345 ?y ; rdfs:label ?m .
 ?b wdt:P31 wd:Q11424 ; wdt:P345 ?x ; rdfs:label ?n .
 FILTER(lang(?m)='en' && lang(?n)='en' && STRSTARTS(STR(?m), CONCAT(STR(?n), ": ")))"""),
            ("cut", """?a wdt:P629 ?b ; wdt:P345 ?x . ?b wdt:P31 wd:Q11424 ; wdt:P345 ?y . FILTER(?x != ?y)""")):
        rows = f.sparql(f"SELECT ?x ?y WHERE {{ {where} }}")
        links = kit.take({(r["x"], r["y"]) for r in rows}, 200, str)
        wd = kit.wikidata(f, "P345", sorted({i for pair in links for i in pair}), "imdb", who="P57")
        groups = {(x, y): [kit.with_medium(wd[x], "movie"), kit.with_medium(wd[y], "movie")]
                  for x, y in links if x in wd and y in wd}
        pairs.negatives("film", groups, kind, 40)


def two_parts(f, pairs, data, cache):
    table = pq.read_table(data / "tvmaze-shows-train-00000-of-00001.parquet",
                          columns=["tvmaze_id", "type", "language"]).to_pylist()
    scripted = [int(r["tvmaze_id"]) for r in table if r["type"] == "Scripted" and r["language"] == "English"
                and int(r["tvmaze_id"]) < 600]  # long-known shows, which have many episodes
    groups = {}
    for show in kit.take(scripted, SHOWS, str):
        for ep in f.get(f"https://api.tvmaze.com/shows/{show}/episodes", {}):
            found = re.search(r"(?i)^(.*?)[\s,:(\[–-]+(?:part\s+(\d+|one|two|i{1,3})|\((\d)\))[)\]]?\s*$", ep["name"] or "")
            if not (found and ep["number"] is not None and kit.fold(found[1])):
                continue
            runtime = ep["runtime"]
            groups.setdefault(f"{show}|{kit.fold(found[1])}", []).append(kit.record(
                "tvmaze", f"e{ep['id']}",
                {"tvmaze_show": str(show), "season": ep["season"], "episode": ep["number"]},
                title=ep["name"], medium="episodic_series", season=ep["season"], episode=ep["number"],
                year=kit.year(ep["airdate"]), runtime=runtime * 60.0 if runtime else None))
    pairs.negatives("episode", {k: v for k, v in groups.items() if len(v) > 1}, "two_parts", 40,
                    lambda a, b: a["outside_ids"] != b["outside_ids"])


PARTS = {
    "books": books,
    "spin_offs": spin_offs,
    "two_parts": two_parts,
    "films": lambda f, pairs, data, cache: films(f, pairs),
    "music_searches": lambda f, pairs, data, cache: music_searches(f),
    "music": lambda f, pairs, data, cache: music(f, pairs),
}


def collect(cache: Path, data: Path, held) -> list:
    """The pairs of all parts. ``held`` are works keys that are already in a set."""
    f, rows = Fetcher(cache), {}
    for name, part in PARTS.items():
        path = cache / f"hard-{kit.SEED}{name}.json"
        if not path.exists():
            pairs = kit.Pairs()
            part(f, pairs, data, cache)
            path.write_text(json.dumps(list(pairs.rows.values()), ensure_ascii=False), encoding="utf-8")
        made = json.loads(path.read_text(encoding="utf-8"))
        print(name, len(made), "pairs, requests sent", f.sent, flush=True)
        for row in made:
            key = kit.works(row["a"], row["b"])
            if key not in held:
                rows.setdefault(key, row)
    # A version of a film is not of the class film: its query already asked for it.
    cuts = [r for r in rows.values() if r["kind"] == "cut"]
    return kit.fitting(f, [r for r in rows.values() if r["kind"] != "cut"]) + cuts


def main(cache: Path, data: Path):
    with (kit.HERE / "pairs.jsonl").open(encoding="utf-8") as lines:
        held = {kit.works(row["a"], row["b"]) for row in map(json.loads, lines)}
    kit.write(kit.HERE / "hard.jsonl", collect(cache, data, held))


if __name__ == "__main__":
    main(Path(sys.argv[1]), Path(sys.argv[2]))
