"""Pairs that a lenient or a strict rule can get wrong.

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
import common
import pyarrow.parquet as pq
import requests
from fetch import Fetcher

# Short artist names that other artists' names hold, and titles that many artists use.
NAMES = ("Prince", "Queen", "James", "America", "Nelly", "Bush", "Genesis", "Nirvana",
         "Kiss", "Air", "Eve", "Joe", "Sam", "Tiffany", "Usher", "Seal", "Heart", "Muse")
TITLES = ("Love", "Angel", "Alive", "Dreams", "Forever", "Heaven", "Stay", "Hold On", "Home",
          "Gold", "One", "Crazy", "Summer", "Believe", "Freedom", "Paradise", "Tonight", "Run")
NOT_ONE_BOOK = {"OL20403008W"}  # a novel and a manga, both with a volume 7
SHOWS = 110  # further TVmaze episode lists for the two-part stories
# Wikidata links these as versions, but no source shows one film in two cuts.
NOT_A_CUT = [
    {"Q97355548", "Q114678729"},  # a dub
    {"Q124045103", "Q86661381"},  # a film and an older documentary part
    {"Q130477516", "Q126943018"},  # probably a remake
]
# A volume number in a title, and the small numbers that are written as words.
VOLUME = r"(?i)\b(vol\.?|volume|book|part|tome|band)\s*(\d+|[ivx]+|one|two|three|four|five)\b"
NUMBERS = {word: n for n, words in enumerate(
    ("i one", "ii two", "iii three", "iv four", "v five", "vi", "vii", "viii", "ix", "x"), 1)
    for word in words.split()}


def numbered(title, subtitle):
    """(stem, number) of a volume or a yearly issue, or None."""
    for text, stem in ((title, None), (subtitle or "", title)):
        found = (re.search(r"(?i)^(.*?)[\s,:(\[]*\b(?:vol(?:ume)?\.?|book|part|tome|band)\s*(\d+|[ivx]+)\b[)\]]?\s*$", text)
                 or re.search(r"^(.*?)[\s,:(\[]+((?:19|20)\d\d)[)\]]?\s*$", text))
        if found and kit.fold(stem or found[1]):
            return kit.fold(stem or found[1]), found[2].lower()
    return None


def volume(title):
    """(marker and number as written, number) of a title with one volume number."""
    found = re.findall(VOLUME, title)
    if len(found) != 1:
        return None
    marker, number = found[0]
    value = int(number) if number.isdigit() else NUMBERS.get(number.lower())
    return (f"{marker} {number}".casefold(), value) if value else None


def inside(a, b):
    """True when the shorter name is a whole run of words of the longer one."""
    short, long = sorted([a.split(), b.split()], key=len)
    return 0 < len(short) < len(long) and f" {' '.join(short)} " in f" {' '.join(long)} "


def scan_books(data, cache):
    """Numbered Open Library works with one author, grouped by author and stem."""
    path = cache / "scan-volumes.json"  # apart from the result of the part
    if path.exists():
        return json.loads(path.read_text(encoding="utf-8"))
    volumes = {}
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
    found = {
        "volumes": {k: list(v.values())[:6] for k, v in volumes.items() if len(v) > 1},
    }
    path.write_text(json.dumps(found, ensure_ascii=False), encoding="utf-8")
    return found


def books(f, pairs, data, cache):
    found = scan_books(data, cache)

    def made(rows):
        return [kit.record("openlibrary", r["olid"], {"openlibrary_work": r["olid"]},
                           title=r["title"], artist=r["authors"][0], medium="book",
                           year=r["first_publish_year"] or None) for r in rows]

    def two_numbers(a, b):
        # "... to 1946" and "... to 1952" are two editions of one book, not two volumes.
        covers = r"(?i)\b(to|until|since)\s+\(?(19|20)\d\d\)?\s*$"
        return (a["outside_ids"] != b["outside_ids"]
                and not any(re.search(covers, r["signals"]["title"]) for r in (a, b)))

    groups = {k: made(found["volumes"][k]) for k in kit.take(found["volumes"], 600, str)}
    pairs.negatives("book", groups, "same_author_other_volume", 60, two_numbers)


def volume_spelling(f, pairs, data, cache):
    """One book with its volume number written in two ways. P648 gives the id."""
    rows = f.sparql(r"""SELECT ?v ?l WHERE {
 ?i wdt:P179 ?series ; wdt:P648 ?v ; rdfs:label ?l . FILTER(STRENDS(?v, "W") && lang(?l) = "en")
 FILTER(REGEX(?l, "\\b(vol\\.?|volume|book|part|tome|band) *([0-9]+|[ivx]+|one|two|three|four|five)\\b", "i")) }""")
    labels = {r["v"]: volume(r["l"]) for r in rows}
    wanted = sorted(olid for olid, found in labels.items() if found and olid not in NOT_ONE_BOOK)
    local = {}
    columns = ["olid", "title", "authors", "first_publish_year"]
    for part in sorted(data.glob("openlibrary-books-*.parquet")):
        for row in pq.read_table(part, columns=columns, filters=[("olid", "in", wanted)]).to_pylist():
            found = volume(row["title"] or "")
            written, number = labels[row["olid"]]
            if found and found[1] == number and found[0] != written and len(row["authors"] or []) == 1:
                local[row["olid"]] = row
    wd = kit.wikidata(f, "P648", sorted(local), "openlibrary_work", who="P50", language_prop="P407")
    series = {}
    for olid in set(local) & set(wd):
        series.setdefault(kit.fold(re.split(VOLUME, local[olid]["title"])[0]), []).append(olid)
    # At most four books of one series, or two long series would be most of the kind.
    for olid in sorted(o for ids in series.values() for o in kit.take(ids, 4, str)):
        row = local[olid]
        other = kit.record("openlibrary", olid, {"openlibrary_work": olid}, title=row["title"],
                           artist=row["authors"][0], medium="book",
                           year=row["first_publish_year"] or None)
        pairs.add("book", kit.with_medium(wd[olid], "book"), other, True, "volume_spelling")


def music(f, pairs):
    found, refused = [], []
    titles = " OR ".join(f'"{title}"' for title in TITLES)
    for name in NAMES:
        # All artists whose name holds this one, with the titles that many use.
        try:
            items = kit.mb_search(f, "release-group", f'artist:"{name}" AND releasegroup:({titles})')
        except requests.HTTPError:
            refused.append(name)
            continue
        for item in items:
            credit = item.get("artist-credit", [])
            if len(credit) == 1:
                made = kit.release_group(item)
                made.pop("type", None)
                found.append((made, credit[0]["artist"]["id"]))
    if refused:
        # A shorter part would look complete on the next run.
        raise SystemExit(f"the service refused the searches for {refused}: run again later")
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


def series_items(f, ids):
    """The Wikidata items that are a series: a TV version of a film can be one."""
    block = " ".join(f"wd:{i}" for i in ids)
    roots = " ".join(f"wd:{c}" for c in kit.CLASSES["series"])
    rows = f.sparql(f"""SELECT DISTINCT ?item WHERE {{ VALUES ?item {{ {block} }}
 VALUES ?root {{ {roots} }} ?item wdt:P31/wdt:P279* ?root }}""")
    return {r["item"].rsplit("/", 1)[1] for r in rows}


def films(f, pairs):
    links = f.sparql("""SELECT ?x ?y WHERE {
 ?a wdt:P31 wd:Q11424 ; wdt:P144 ?b ; wdt:P345 ?x ; wdt:P2047 ?r ; rdfs:label ?m .
 ?b wdt:P31 wd:Q11424 ; wdt:P345 ?y ; wdt:P2047 ?s ; rdfs:label ?m .
 FILTER(lang(?m)='en' && ?x != ?y && ABS(?r - ?s) <= 0.1 * ?s) }""")
    links = kit.take({(r["x"], r["y"]) for r in links}, 250, str)
    wd = kit.wikidata(f, "P345", sorted({i for pair in links for i in pair}), "imdb", who="P57")
    groups = {(x, y): [kit.with_medium(wd[x], "movie"), kit.with_medium(wd[y], "movie")]
              for x, y in links if x in wd and y in wd}
    pairs.negatives("film", groups, "remake_near_runtime", 120)  # pairs.jsonl has many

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
        if kind == "cut":
            groups = {k: v for k, v in groups.items() if {v[0]["id"], v[1]["id"]} not in NOT_A_CUT}
            series = series_items(f, sorted({r["id"] for pair in groups.values() for r in pair}))
            for record in (r for pair in groups.values() for r in pair if r["id"] in series):
                kit.with_medium(record, "episodic_series")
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
    "volume_spelling": volume_spelling,
    "spin_offs": spin_offs,
    "two_parts": two_parts,
    "films": lambda f, pairs, data, cache: films(f, pairs),
    "music": lambda f, pairs, data, cache: music(f, pairs),
    **common.PARTS,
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
    # A version of a film has its own classes, so no class check fits it.
    cuts = [r for r in rows.values() if r["kind"] == "cut"]
    return kit.fitting(f, [r for r in rows.values() if r["kind"] != "cut"]) + cuts


def main(cache: Path, data: Path):
    with (kit.HERE / "pairs.jsonl").open(encoding="utf-8") as lines:
        held = {kit.works(row["a"], row["b"]) for row in map(json.loads, lines)}
    kit.write(kit.HERE / "hard.jsonl", collect(cache, data, held))


if __name__ == "__main__":
    main(Path(sys.argv[1]), Path(sys.argv[2]))
