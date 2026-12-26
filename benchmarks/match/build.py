"""Build pairs.jsonl from the sources that README.md names.

python benchmarks/match/build.py CACHE_DIR DATA_DIR

The outside id of each side decides ``same``. Nothing here imports mediavocab,
so the set does not depend on the code that it measures.
"""
import hashlib
import itertools
import json
import re
import sys
import unicodedata
from collections import Counter, defaultdict
from pathlib import Path

import pyarrow.parquet as pq
from fetch import Fetcher

HERE = Path(__file__).parent
SEED = ""  # fresh.py sets one, to draw other works
USED = set()  # fresh.py fills it with the ids that no drawn record may have

LICENCES = {
    "wikidata": "CC0-1.0",
    "musicbrainz": "CC0-1.0",
    "openlibrary": "Open Library",
    "tvmaze": "CC-BY-SA-4.0",
    "dbpedia": "CC-BY-SA-3.0",
}
MB = "https://musicbrainz.org/ws/2/"
DBPEDIA = "https://dbpedia.org/sparql"
TVMAZE_LANGUAGES = {
    "English": "en", "Japanese": "ja", "Portuguese": "pt", "Spanish": "es",
    "French": "fr", "German": "de", "Russian": "ru", "Korean": "ko",
    "Chinese": "zh", "Italian": "it", "Dutch": "nl", "Swedish": "sv",
    "Norwegian": "no", "Danish": "da", "Turkish": "tr", "Arabic": "ar",
    "Hindi": "hi", "Thai": "th", "Polish": "pl",
}
# Negative pairs read by hand and found to be one work.
ONE_WORK = [
    {("tvmaze", "8191"), ("wikidata", "Q10294428")},  # "Helena", Brazil, 1987
    {("openlibrary", "OL14874301W"), ("openlibrary", "OL18620389W")},
    {("openlibrary", "OL17412999W"), ("openlibrary", "OL17444835W")},
]
# Open Library works that Wikidata links to another work: P648 proves nothing for them.
NOT_ONE_BOOK = {
    "OL20403008W",  # a novel and a manga, both with a volume 7
    "OL4088364W",  # a short story and the collection that takes its title
}
# The classes that a Wikidata item must have, or have a subclass of.
CLASSES = {
    "film": ["Q11424"],
    "series": ["Q5398426", "Q526877", "Q220898"],
    "episode": ["Q21191270"],
    "music": ["Q2188189", "Q482994", "Q134556", "Q169930", "Q7366", "Q7302866"],
    "book": ["Q7725634", "Q47461344", "Q571"],
    "game": ["Q7889"],
}
ARTICLES = {"the", "a", "an", "o", "os", "as", "um", "uma", "el", "la", "los",
            "las", "le", "les", "der", "die", "das", "il", "lo"}


# -- titles: the builder's own folding, to choose candidates and name kinds --

def fold(title: str) -> str:
    text = unicodedata.normalize("NFKD", title).casefold()
    text = "".join(c for c in text if not "\u0300" <= c <= "\u036f")
    return " ".join(re.sub(r"[^\w\u3099\u309a]|_", " ", text).split())


def markless(text: str) -> str:
    """Case-folded text without any combining mark."""
    return "".join(c for c in unicodedata.normalize("NFKD", text).casefold()
                   if unicodedata.category(c)[0] != "M")


def cut(title: str) -> str:
    """The title up to a word end that reads as a featured-artist mark."""
    found = re.search(r"(?i)(ft|feat)\.?\s", title)
    return fold(title[:found.end()]) if found else ""


def near(title: str) -> str:
    """Title without bracketed text, subtitle, article and sequel number."""
    text = re.sub(r"[(\[].*?[)\]]", " ", title.replace("_", " "))
    text = re.split(r":| [-–—] ", text)[0]
    words = [w for w in fold(text).split() if w not in ARTICLES]
    while len(words) > 1 and re.fullmatch(
            r"\d+(st|nd|rd|th)?|[ivx]+|season|part|series", words[-1]):
        words.pop()
    return " ".join(words)


def order(key) -> str:
    """A fixed pseudo-random order, so that the same input gives the same set."""
    return hashlib.sha1((SEED + str(key)).encode()).hexdigest()


def take(items, count, key):
    return sorted(items, key=lambda item: order(key(item)))[:count]


def record(source, ident, outside, **signals):
    return {"source": source, "id": str(ident), "licence": LICENCES[source],
            "outside_ids": outside,
            "signals": {k: v for k, v in signals.items() if v not in (None, "")}}


def one(values):
    values = set(values)
    return values.pop() if len(values) == 1 else None


def year(text):
    return int(text[:4]) if text and text[:4].isdigit() and int(text[:4]) else None


def positive_kind(a, b):
    x, y = a["signals"], b["signals"]
    tx, ty = x["title"], y["title"]
    if near(tx) != near(ty):
        shared = {w for w in fold(tx).split() if len(w) > 2} & set(fold(ty).split())
        if not shared:
            return "different_title"
        return "title_variant"
    if fold(tx) != fold(ty):
        return "subtitle_or_article"
    if "year" in x and "year" in y and x["year"] != y["year"]:
        return "year_off_by_one" if abs(x["year"] - y["year"]) == 1 else "year_differs_more"
    if "runtime" in x and "runtime" in y and abs(x["runtime"] - y["runtime"]) > 60:
        return "runtime_differs"
    if any((f in x) != (f in y) for f in ("year", "runtime")):
        return "one_side_lacks"
    return "same_title"


def works(a, b) -> tuple:
    """The two works that a pair compares, whichever side stands first."""
    return tuple(sorted(json.dumps(r["outside_ids"], sort_keys=True) for r in (a, b)))


def ids(item) -> set:
    """Every single id of a record; an episode is one id of show, season and number."""
    outside = item["outside_ids"]
    if "episode" in outside:
        keys = {("episode", outside["tvmaze_show"], outside["season"], outside["episode"])}
    else:
        keys = {(scheme, str(value)) for scheme, value in outside.items()}
    return keys | {(item["source"], str(item["id"]))}


def used(a, b) -> bool:
    return bool(USED & (ids(a) | ids(b)))


class Pairs:
    def __init__(self):
        self.rows = {}

    def add(self, medium, a, b, same, kind=None):
        key = works(a, b)
        if {(a["source"], a["id"]), (b["source"], b["id"])} in ONE_WORK:
            return
        if key not in self.rows and not used(a, b):
            self.rows[key] = {"medium": medium, "same": same,
                              "kind": kind or positive_kind(a, b), "a": a, "b": b}

    def negatives(self, medium, groups, kind, count, differs=lambda a, b: True):
        """Up to ``count`` pairs inside ``groups``, at most two from one group."""
        found = []
        for name, records in sorted(groups.items()):
            records = take(records, 6, lambda r: (r["source"], r["id"]))
            pairs = [(a, b) for a, b in itertools.combinations(records, 2)
                     if a["id"] != b["id"] and differs(a, b) and not used(a, b)]
            pairs.sort(key=lambda p: (p[0]["source"] == p[1]["source"],
                                      order((p[0]["id"], p[1]["id"]))))
            distinct = {}
            for a, b in pairs:
                if works(a, b) not in self.rows:
                    distinct.setdefault(works(a, b), (a, b))
            found += [(name, a, b) for a, b in list(distinct.values())[:2]]
        for _, a, b in take(found, count, lambda t: (t[0], t[1]["id"], t[2]["id"])):
            self.add(medium, a, b, False, kind)

    def easy(self, medium, records, count):
        ordered = take(records, len(records), lambda r: (r["source"], r["id"]))
        for a, b in list(zip(ordered[::2], ordered[1::2]))[:count]:
            if a["outside_ids"] != b["outside_ids"] and near(a["signals"]["title"]) != near(b["signals"]["title"]):
                self.add(medium, a, b, False, "other_title")


def grouped(records, key=lambda r: near(r["signals"]["title"])):
    groups = defaultdict(list)
    for item in records:
        if key(item):
            groups[key(item)].append(item)
    return {k: v for k, v in groups.items() if len(v) > 1}


# -- Wikidata ----------------------------------------------------------------

def wikidata(f, prop, values, scheme, who=None, language_prop="P364"):
    """Records of the items that hold one of ``values`` in ``prop``, by value.

    A value that two items hold, or an item with two values, decides nothing.
    """
    artist = (f"OPTIONAL {{ ?item wdt:{who} ?p . ?p rdfs:label ?who "
              "FILTER(lang(?who)='en') }" if who else "")
    rows = []
    for start in range(0, len(values), 150):
        block = " ".join(f'"{v}"' for v in values[start:start + 150])
        rows += f.sparql(f"""SELECT ?item ?value ?en ?title ?date ?seconds ?who ?cc ?lang WHERE {{
 VALUES ?value {{ {block} }} ?item wdt:{prop} ?value .
 OPTIONAL {{ ?item rdfs:label ?en FILTER(lang(?en)='en') }}
 OPTIONAL {{ ?item wdt:P1476 ?title }}
 OPTIONAL {{ ?item wdt:P577|wdt:P580 ?date }}
 OPTIONAL {{ ?item p:P2047/psn:P2047/wikibase:quantityAmount ?seconds }}
 {artist}
 OPTIONAL {{ ?item wdt:P495/wdt:P297 ?cc }}
 OPTIONAL {{ ?item wdt:{language_prop}/wdt:P218 ?lang }} }}""")
    items = defaultdict(lambda: defaultdict(set))
    for row in rows:
        for field, value in row.items():
            items[row["item"]][field].add(value)
    holders = defaultdict(list)
    for uri, data in items.items():
        for value in data["value"]:
            holders[value].append(uri)
    out = {}
    for value, uris in holders.items():
        data = items[uris[0]]
        if len(uris) != 1 or len(data["value"]) != 1:
            continue
        title = min(data["en"] or data["title"], default=None)
        if not title:
            continue
        seconds = one(data["seconds"])
        out[value] = record(
            "wikidata", uris[0].rsplit("/", 1)[1], {scheme: value}, title=title,
            year=min(filter(None, map(year, data["date"])), default=None),
            runtime=float(seconds) if seconds else None,
            artist=one(data["who"]), country=one(data["cc"]),
            language=one(data["lang"]))
    return out


def with_medium(item, medium):
    item["signals"]["medium"] = medium
    return item


# -- film: DBpedia against Wikidata ------------------------------------------

def dbpedia(f, query):
    rows = f.get(DBPEDIA, {"query": query, "format": "application/sparql-results+json"})
    return [{k: v["value"] for k, v in row.items()} for row in rows["results"]["bindings"]]


def dbpedia_films(f) -> dict:
    """The DBpedia pages of each IMDb id."""
    listed = []
    for offset in (0, 9000, 21000, 33000, 45000, 57000):
        listed += dbpedia(f, f"""SELECT ?f ?imdb WHERE {{ ?f a dbo:Film ; dbo:imdbId ?imdb }}
 LIMIT 1500 OFFSET {offset}""")
    ids = {}
    for row in listed:
        digits = row["imdb"].removeprefix("tt")
        if digits.isdigit():
            ids.setdefault(row["f"], set()).add("tt" + digits.zfill(7))
    holders = defaultdict(list)
    for uri, values in ids.items():
        if len(values) == 1:
            holders[next(iter(values))].append(uri)
    return holders


def films(f, pairs):
    holders = dbpedia_films(f)
    chosen = take((i for i, uris in holders.items() if len(uris) == 1), 450, str)
    wd = wikidata(f, "P345", chosen, "imdb", who="P57")

    details = defaultdict(lambda: defaultdict(set))
    uris = [holders[i][0] for i in chosen]
    for start in range(0, len(uris), 75):
        block = " ".join(f"<{u}>" for u in uris[start:start + 75])
        for row in dbpedia(f, f"""SELECT ?f ?label (lang(?label) AS ?l) ?seconds ?date ?who WHERE {{
 VALUES ?f {{ {block} }} ?f rdfs:label ?label .
 FILTER(lang(?label) IN ('en','pt','es','fr','de','it','ja','ru','zh','ar','ko','pl'))
 OPTIONAL {{ ?f dbo:runtime ?seconds }}
 OPTIONAL {{ ?f dbo:releaseDate ?date }}
 OPTIONAL {{ ?f dbo:director/rdfs:label ?who FILTER(lang(?who)='en') }} }}"""):
            data = details[row["f"]]
            data["label:" + row["l"]].add(row["label"])
            for field in ("seconds", "date", "who"):
                if field in row:
                    data[field].add(row[field])

    for start in range(0, len(uris), 75):
        block = " ".join(f"<{u}>" for u in uris[start:start + 75])
        for row in dbpedia(f, f"SELECT ?f ?date WHERE {{ VALUES ?f {{ {block} }} ?f dbp:released ?date }}"):
            if year(row["date"]) and year(row["date"]) > 1880:
                details[row["f"]]["released"].add(row["date"])

    def bare(text):
        # A trailing bracket is Wikipedia's page disambiguator, not the name.
        return re.sub(r"\s*[(（][^()（）]*[)）]$", "", text) if text else text

    def db_record(imdb, language):
        uri = holders[imdb][0]
        data = details[uri]
        seconds = one(data["seconds"])
        return record(
            "dbpedia", uri.rsplit("/", 1)[1] + "@" + language, {"imdb": imdb},
            title=bare(min(data["label:" + language])), medium="movie",
            year=min(filter(None, map(year, data["date"] or data["released"])), default=None),
            runtime=float(seconds) if seconds else None, artist=bare(one(data["who"])))

    both = [i for i in chosen if i in wd and details[holders[i][0]]["label:en"]]
    for imdb in both:
        with_medium(wd[imdb], "movie")
    for number, imdb in enumerate(take(both, len(both), str)):
        others = sorted(k[6:] for k in details[holders[imdb][0]] if k.startswith("label:") and k != "label:en")
        language = "en"
        if others and number % 2:
            wanted = [x for x in ("pt", "ja", "es", "ru", "zh", "ar", "ko") if x in others] or others
            language = wanted[int(order(imdb), 16) % len(wanted)]
        other = db_record(imdb, language)
        kind = positive_kind(wd[imdb], other)
        if language != "en" and kind != "different_title":
            kind = "other_language"
        pairs.add("film", wd[imdb], other, True, kind)

    # Films that Wikidata links by "based on" or "follows": remakes and sequels.
    for prop, kind, count in (("P144", "remake", 90), ("P155", "sequel", 90)):
        linked = f.sparql(f"""SELECT ?x ?y WHERE {{
 ?a wdt:P31 wd:Q11424 ; wdt:{prop} ?b ; wdt:P345 ?x ; rdfs:label ?m .
 ?b wdt:P31 wd:Q11424 ; wdt:P345 ?y ; rdfs:label ?n .
 FILTER(lang(?m)='en' && lang(?n)='en')
 FILTER(STRSTARTS(LCASE(STR(?m)), LCASE(STR(?n))) || STRSTARTS(LCASE(STR(?n)), LCASE(STR(?m)))) }}""")
        links = take({(r["x"], r["y"]) for r in linked}, count * 2, str)
        records = wikidata(f, "P345", sorted({i for link in links for i in link}), "imdb", who="P57")
        groups = {}
        for x, y in links:
            if x != y and x in records and y in records:
                a, b = records[x], records[y]
                if near(a["signals"]["title"]) == near(b["signals"]["title"]):
                    groups[(x, y)] = [with_medium(a, "movie"), with_medium(b, "movie")]
        pairs.negatives("film", groups, kind, count)

    pairs.negatives("film", grouped([wd[i] for i in both] + [db_record(i, "en") for i in both]),
                    "same_title_film", 60, lambda a, b: a["outside_ids"] != b["outside_ids"])
    pairs.easy("film", [wd[i] for i in both], 25)


# -- series, anime, episodes: TVmaze against Wikidata -------------------------

def tvmaze_show(row):
    premiered = row["premiered"]
    runtime = row["runtime"] or row["average_runtime"]
    return record(
        "tvmaze", row["tvmaze_id"], {"imdb": row["imdb_id"]}, title=row["name"],
        medium="episodic_series", year=year(premiered),
        runtime=runtime * 60.0 if runtime else None,
        country=row["network_country"],
        language=TVMAZE_LANGUAGES.get(row["language"]))


def series(f, pairs, data):
    table = pq.read_table(data / "tvmaze-shows-train-00000-of-00001.parquet").to_pylist()
    holders = defaultdict(list)
    for row in table:
        if row["imdb_id"]:
            holders[row["imdb_id"]].append(row)
    shows = [rows[0] for rows in holders.values() if len(rows) == 1 and rows[0]["name"]]
    anime = [r for r in shows if r["type"] == "Animation" and r["language"] == "Japanese"]
    other = [r for r in shows if r["type"] == "Scripted"]

    for medium, rows, count in (("series", other, 130), ("anime", anime, 130)):
        names = grouped([tvmaze_show(r) for r in rows])
        twins = take(names, 150, str)
        sample = take(rows, count + 40, lambda r: r["imdb_id"])
        wanted = {r["imdb_id"] for r in sample} | {x["outside_ids"]["imdb"] for n in twins for x in names[n]}
        wd = wikidata(f, "P345", sorted(wanted), "imdb")
        for item in wd.values():
            with_medium(item, "episodic_series")
        matched = [r for r in sample if r["imdb_id"] in wd]
        for row in matched[:count]:
            pairs.add(medium, wd[row["imdb_id"]], tvmaze_show(row), True)
        groups = {n: names[n] + [wd[x["outside_ids"]["imdb"]] for x in names[n] if x["outside_ids"]["imdb"] in wd]
                  for n in twins}
        kind = "remake_or_namesake" if medium == "series" else "sequel_season_or_remake"
        pairs.negatives(medium, groups, kind, count, lambda a, b: a["outside_ids"] != b["outside_ids"])
        pairs.easy(medium, [tvmaze_show(r) for r in matched], 12)

        # A film and a series that share the English title.
        titles = sorted({r["name"] for r in take(rows, 1200, lambda r: r["name"]) if '"' not in r["name"] and "\\" not in r["name"]})
        found = []
        for start in range(0, 600, 150):
            block = " ".join(f'"{t}"@en' for t in titles[start:start + 150])
            found += f.sparql(f"""SELECT ?imdb WHERE {{ VALUES ?t {{ {block} }}
 ?item rdfs:label ?t ; wdt:P31 wd:Q11424 ; wdt:P345 ?imdb . }}""")
        wd_films = wikidata(f, "P345", take({r["imdb"] for r in found}, 100, str), "imdb", who="P57")
        by_title = grouped([with_medium(x, "movie") for x in wd_films.values()]
                           + [tvmaze_show(r) for r in rows],
                           key=lambda r: fold(r["signals"]["title"]))
        pairs.negatives("film", by_title, "film_and_series", 25 if medium == "series" else 15,
                        lambda a, b: a["signals"]["medium"] != b["signals"]["medium"]
                        and a["outside_ids"] != b["outside_ids"])
    marked = [r for r in other if cut(r["name"])] + [r for r in shows if r["type"] != "Scripted" and r["type"] != "Animation" and cut(r["name"])]
    wd = wikidata(f, "P345", sorted(r["imdb_id"] for r in take(marked, 450, lambda r: r["imdb_id"])), "imdb")
    for row in take([r for r in marked if r["imdb_id"] in wd], 16, lambda r: r["imdb_id"]):
        pairs.add("series", with_medium(wd[row["imdb_id"]], "episodic_series"), tvmaze_show(row), True)
    groups = defaultdict(list)
    for row in marked:
        groups[cut(row["name"])].append(tvmaze_show(row))
    pairs.negatives("series", groups, "cut_title", 12,
                    lambda a, b: a["outside_ids"] != b["outside_ids"]
                    and fold(a["signals"]["title"]) != fold(b["signals"]["title"]))
    episodes(f, pairs, {int(r["tvmaze_id"]): r for r in shows})


def part(title):
    """The number of a part in an episode title, or None."""
    found = re.search(r"(?i)\bpart\s+(\d+|one|two|three|iv|i{1,3})\b|\((\d)\)\s*$", title)
    if not found:
        return None
    text = (found[1] or found[2]).lower()
    return {"one": 1, "two": 2, "three": 3, "i": 1, "ii": 2, "iii": 3, "iv": 4}.get(text) or int(text)


def episodes(f, pairs, shows):
    rows = f.sparql("""SELECT ?e ?show ?snum ?num ?date ?label WHERE {
 ?e wdt:P31 wd:Q21191270 ; wdt:P179 ?s ; wdt:P577 ?date ; p:P4908 ?st ; rdfs:label ?label .
 ?s wdt:P8600 ?show . ?st ps:P4908 ?season ; pq:P1545 ?num . ?season p:P179/pq:P1545 ?snum .
 FILTER(lang(?label)='en') } LIMIT 12000""")
    by_episode = defaultdict(set)
    for row in rows:
        if row["show"].isdigit() and row["snum"].isdigit() and row["num"].isdigit():
            key = (int(row["show"]), int(row["snum"]), int(row["num"]))
            by_episode[key].add((row["e"].rsplit("/", 1)[1], row["date"][:10], row["label"]))
    count = defaultdict(int)
    for key in by_episode:
        count[key[0]] += 1
    chosen = take((s for s, n in count.items() if n >= 8 and s in shows), 25, str)

    records, theirs, both = [], [], []
    for show in chosen:
        listing = f.get(f"https://api.tvmaze.com/shows/{show}/episodes", {})
        matched = []
        aired = Counter(ep["airdate"] for ep in listing)
        for ep in listing:
            if ep["number"] is None:
                continue
            key = (show, ep["season"], ep["number"])
            outside = {"tvmaze_show": str(show), "season": ep["season"], "episode": ep["number"]}
            runtime = ep["runtime"]
            tv = record("tvmaze", f"e{ep['id']}", outside, title=ep["name"],
                        medium="episodic_series", season=ep["season"], episode=ep["number"],
                        year=year(ep["airdate"]), runtime=runtime * 60.0 if runtime else None)
            theirs.append(tv)
            found = by_episode.get(key, set())
            if len(found) != 1:
                continue
            qid, date, label = next(iter(found))
            if date != ep["airdate"]:
                continue
            # Two parts that aired together: the sources may number them apart.
            numbers = {part(label), part(ep["name"])}
            if aired[date] > 1 and None not in numbers and len(numbers) > 1:
                continue
            wd = record("wikidata", qid, outside, title=label, medium="episodic_series",
                        season=key[1], episode=key[2], year=year(date))
            matched.append((wd, tv))
        both += take(matched, 4, lambda p: p[0]["id"])

    block = " ".join(sorted(f"wd:{wd['id']}" for wd, _ in both))
    facts = defaultdict(lambda: defaultdict(set))
    for row in f.sparql(f"""SELECT ?item ?seconds ?cc ?lang WHERE {{ VALUES ?item {{ {block} }}
 OPTIONAL {{ ?item p:P2047/psn:P2047/wikibase:quantityAmount ?seconds }}
 OPTIONAL {{ ?item wdt:P495/wdt:P297 ?cc }}
 OPTIONAL {{ ?item wdt:P364/wdt:P218 ?lang }} }}"""):
        for field in ("seconds", "cc", "lang"):
            if field in row:
                facts[row["item"].rsplit("/", 1)[1]][field].add(row[field])
    for wd, tv in both:
        data = facts[wd["id"]]
        seconds = one(data["seconds"])
        extra = {"runtime": float(seconds) if seconds else None,
                 "country": one(data["cc"]), "language": one(data["lang"])}
        wd["signals"].update({k: v for k, v in extra.items() if v})
        pairs.add("episode", wd, tv, True)
        records.append(wd)

    def other(a, b):
        return a["outside_ids"] != b["outside_ids"]

    def same_show(r):
        return f"{r['outside_ids']['tvmaze_show']}:{r['signals']['episode']}"

    pairs.negatives("episode", grouped(records + theirs, same_show), "other_season", 40, other)
    pairs.negatives("episode", grouped(theirs, lambda r: fold(r["signals"]["title"])),
                    "same_episode_title", 50, other)


# -- music: MusicBrainz against Wikidata --------------------------------------

def credit(item):
    return "".join(c["name"] + c.get("joinphrase", "") for c in item.get("artist-credit", []))


def release_group(item):
    out = record("musicbrainz", item["id"], {"musicbrainz_release_group": item["id"]},
                 title=item["title"], artist=credit(item), medium="music",
                 year=year(item.get("first-release-date")))
    out["type"] = (item.get("primary-type"), tuple(item.get("secondary-types", [])))
    return out


def recording(item):
    length = item.get("length")
    return record("musicbrainz", item["id"], {"musicbrainz_recording": item["id"]},
                  title=item["title"], artist=credit(item), medium="music",
                  year=year(item.get("first-release-date")),
                  runtime=length / 1000 if length else None)


def mb_search(f, entity, query):
    return f.get(MB + entity, {"query": query, "limit": 100, "fmt": "json"})[entity + "s"]


def music(f, pairs):
    for prop, scheme, entity, field, make, count in (
            ("P436", "musicbrainz_release_group", "release-group", "rgid", release_group, 100),
            ("P4404", "musicbrainz_recording", "recording", "rid", recording, 45)):
        ids = []
        for language in (None, "Q5146", "Q5287", "Q7737"):
            where = f"; wdt:P407 wd:{language}" if language else ""
            rows = f.sparql(f"SELECT ?v WHERE {{ ?i wdt:{prop} ?v {where} }} LIMIT {1500 if not language else 200}")
            ids += take({r["v"] for r in rows if re.fullmatch(r"[0-9a-f-]{36}", r["v"])},
                        count // 2 if not language else count // 4, str)
        ids = sorted(set(ids))
        wd = wikidata(f, prop, ids, scheme, who="P175", language_prop="P407")
        found = []
        for start in range(0, len(ids), 80):
            found += mb_search(f, entity, f"{field}:({' OR '.join(ids[start:start + 80])})")
        matched = 0
        for item in take(found, len(found), lambda i: i["id"]):
            remix = "Remix" in item.get("release-group", item).get("secondary-types", [])
            if item["id"] in wd and matched < count and not remix:
                matched += 1
                other = make(item)
                other.pop("type", None)
                pairs.add("music", with_medium(wd[item["id"]], "music"), other, True)

    def apart(a, b):
        return fold(a["signals"]["artist"]) != fold(b["signals"]["artist"])

    for title in ("Greatest Hits", "Christmas", "Home", "Revolution"):
        found = [release_group(i) for i in mb_search(f, "release-group", f'releasegroup:"{title}"')]
        for item in found:
            item.pop("type")
        pairs.negatives("music", grouped(found, lambda r: near(r["signals"]["title"]) + str(order(r["id"])[0])),
                        "same_title_other_artist", 12, apart)
    for title in ("Intro", "Interlude", "Hallelujah"):
        found = [recording(i) for i in mb_search(f, "recording", f'recording:"{title}"')]
        pairs.negatives("music", grouped(found, lambda r: near(r["signals"]["title"]) + order(r["id"])[:1]),
                        "same_title_other_artist", 14, apart)

    # One artist, one title, two release groups. Type or year must differ,
    # or the two may be a double entry.
    editions = []
    for artist in ("Weezer", "Peter Gabriel", "Led Zeppelin", "Chicago",
                   "Taylor Swift", "Metallica", "Legião Urbana", "Roberto Carlos"):
        editions += [release_group(i) for i in mb_search(f, "release-group", f'artist:"{artist}"')
                     if fold(credit(i)) == fold(artist)]
    pairs.negatives("music", grouped(editions, lambda r: fold(r["signals"]["artist"]) + "|" + near(r["signals"]["title"])),
                    "edition_or_namesake", 60,
                    lambda a, b: a["type"] != b["type"] or a["signals"].get("year") != b["signals"].get("year"))
    for item in editions:
        item.pop("type", None)
    pairs.easy("music", editions, 15)


# -- books: Open Library against Wikidata -------------------------------------

def books(f, pairs, data):
    ids = []
    for language, limit, count in ((None, 4000, 800), ("Q5146", 600, 600),
                                   ("Q5287", 400, 150), ("Q7737", 400, 150)):
        where = f"; wdt:P407 wd:{language}" if language else "; wdt:P31 wd:Q7725634"
        rows = f.sparql(f"SELECT ?v WHERE {{ ?i wdt:P648 ?v {where} FILTER(STRENDS(?v, 'W')) }} LIMIT {limit}")
        ids += take({r["v"] for r in rows}, count, str)
    wanted = set(ids)
    found, titles, shared, prefixed = {}, {}, {}, {}
    columns = ["olid", "title", "authors", "first_publish_year"]
    for path in sorted(data.glob("openlibrary-books-*.parquet")):
        for batch in pq.ParquetFile(path).iter_batches(columns=columns):
            for row in batch.to_pylist():
                if not (row["olid"] and row["title"] and row["authors"]):
                    continue
                if row["olid"] in wanted:
                    found[row["olid"]] = row
                key = " ".join(row["title"].casefold().split())
                if cut(row["title"]):
                    prefixed.setdefault(cut(row["title"]), {})[row["olid"]] = row
                first = titles.setdefault(key, row)
                if first["olid"] != row["olid"]:
                    others = shared.setdefault(key, {first["olid"]: first})
                    if len(others) < 4:
                        others[row["olid"]] = row

    def book(row):
        authors = row["authors"]
        return record("openlibrary", row["olid"], {"openlibrary_work": row["olid"]},
                      title=row["title"], artist=authors[0] if len(authors) == 1 else None,
                      medium="book", year=row["first_publish_year"] or None), set(map(fold, authors))

    wd = wikidata(f, "P648", sorted(found), "openlibrary_work", who="P50", language_prop="P407")
    matched = take([i for i in found if i in wd], 130, str)
    for olid in matched:
        pairs.add("book", with_medium(wd[olid], "book"), book(found[olid])[0], True)

    writers = {}

    def made(rows):
        out = []
        for row in rows:
            item, _ = book(row)
            names = {w for n in row["authors"] for w in re.sub(r"[^\w\s]", " ", markless(n)).split()}
            writers[item["id"]] = (len(row["authors"]), {w for w in names if len(w) > 2})
            out.append(item)
        return out

    def two_books(a, b):
        # Open Library holds double works, so ask for much before they are two.
        (n, x), (m, y) = writers[a["id"]], writers[b["id"]]
        first, second = a["signals"].get("year"), b["signals"].get("year")
        return (n == m == 1 and not x & y and first and second and first != second
                and a["id"].endswith("W") and b["id"].endswith("W"))

    groups = {k: made(shared[k].values()) for k in take(shared, 900, str)}
    pairs.negatives("book", groups, "same_title_other_author", 130, two_books)
    groups = {k: made(take(v.values(), 6, lambda r: r["olid"])) for k, v in
              take(prefixed.items(), 300, lambda i: i[0]) if len(v) > 1}
    pairs.negatives("book", groups, "cut_title", 14,
                    lambda a, b: two_books(a, b) and fold(a["signals"]["title"]) != fold(b["signals"]["title"]))
    pairs.easy("book", [book(found[i])[0] for i in matched], 15)


def medium_of(item):
    signals = item["signals"]
    if signals["medium"] == "episodic_series":
        return "episode" if "episode" in signals else "series"
    return {"movie": "film"}.get(signals["medium"], signals["medium"])


def fitting(f, rows):
    """The pairs whose Wikidata items have a class that fits their medium."""
    items = defaultdict(set)
    for row in rows:
        for side in (row["a"], row["b"]):
            if side["source"] == "wikidata":
                items[medium_of(side)].add(side["id"])
    fit = set()
    for medium, ids in sorted(items.items()):
        ids = sorted(ids)
        roots = " ".join(f"wd:{c}" for c in CLASSES[medium])
        for start in range(0, len(ids), 200):
            block = " ".join(f"wd:{i}" for i in ids[start:start + 200])
            found = f.sparql(f"""SELECT DISTINCT ?item WHERE {{ VALUES ?item {{ {block} }}
 VALUES ?root {{ {roots} }} ?item wdt:P31/wdt:P279* ?root }}""")
            if medium == "series":
                # "Television programme" alone, without its subclasses: those hold films.
                found += f.sparql(f"""SELECT ?item WHERE {{ VALUES ?item {{ {block} }}
 ?item wdt:P31 wd:Q15416 }}""")
            fit |= {(medium, r["item"].rsplit("/", 1)[1]) for r in found}
    unfit = {(m, i) for m, ids in items.items() for i in ids} - fit
    print("wikidata items with another class:", sorted(unfit))
    return [r for r in rows if not any(
        s["source"] == "wikidata" and (medium_of(s), s["id"]) in unfit for s in (r["a"], r["b"]))]


def collect(cache: Path, data: Path) -> dict:
    """The pairs of all steps, keyed by the two works that they compare."""
    f, pairs = Fetcher(cache), Pairs()
    for step in (films, lambda f, p: series(f, p, data), lambda f, p: books(f, p, data), music):
        step(f, pairs)
        print("pairs", len(pairs.rows), "requests sent", f.sent, flush=True)
    kept = fitting(f, list(pairs.rows.values()))
    print("pairs", len(kept), "requests sent", f.sent)
    return {key: row for key, row in pairs.rows.items() if row in kept}


def write(path: Path, rows):
    rows = sorted(rows, key=lambda r: (r["medium"], not r["same"], r["kind"], r["a"]["id"], r["b"]["id"]))
    path.write_text("".join(json.dumps(r, ensure_ascii=False, sort_keys=True) + "\n" for r in rows),
                    encoding="utf-8")


def main(cache: Path, data: Path):
    write(HERE / "pairs.jsonl", collect(cache, data).values())


if __name__ == "__main__":
    main(Path(sys.argv[1]), Path(sys.argv[2]))
