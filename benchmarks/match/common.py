"""Common true pairs that a strict rule can lose: one work, two real spellings.

``hard.py`` runs these parts. Each pair is joined by an id that a source gives,
and both titles are as their source writes them.
"""
import re
import unicodedata
from collections import defaultdict

import build as kit
import pyarrow.parquet as pq

PER_GROUP = 4  # pairs of one series or one artist
UNCONFIRMED = {"a0149abc-0e81-4987-9ae7-6caf997daaf3"}  # a release with no check against MusicBrainz
ROMAN = ["ii", "iii", "iv", "v", "vi", "vii", "viii", "ix", "x", "xi", "xii",
         "xiii", "xiv", "xv"]
WORDS = ["one", "two", "three", "four", "five", "six",
         "seven", "eight", "nine", "ten", "eleven", "twelve"]
NUMBER = {w: str(n) for n, w in enumerate(ROMAN, 2)} | {w: str(n) for n, w in enumerate(WORDS, 1)}
MARKS = {"pt": "part", "vol": "volume"}
APOSTROPHES = re.compile("['’‘ʼ`´]")
# The signs between a figure and the word or figure next to it.
BESIDE_DIGIT = re.compile(r"(?<=[^\W_])[\W_]*(?=\d)|(?<=\d)[\W_]*(?=[^\W_])")
# The kinds of each share of the set, and how many pairs the share takes.
SHARES = (
    (("number_spelling",), 40),
    (("digits_and_signs",), 15),
    (("and_sign", "accent", "apostrophe"), 20),
    (("article_position",), 7),
)
PACKAGING = r"deluxe(?: edition| version)?|reissue|box set|expanded edition|special edition|limited edition"
BOOK_PACKAGING = r"(?i)\s*(?:[(\[](?:paperback|unabridged|a novel)[)\]]|[:,] a novel)$"


def numbered(title):
    """The words of a title, with each number and part mark in one spelling."""
    out = []
    for word in kit.fold(title).split():
        word = MARKS.get(word, word)
        if word == "i" and out and out[-1] in ("part", "volume", "chapter"):
            word = "1"
        out.append(NUMBER.get(word, word))
    return " ".join(out)


def bare(text):
    """Case-folded text without combining marks."""
    return "".join(c for c in unicodedata.normalize("NFKD", text).casefold() if not unicodedata.combining(c))


def fronted(title):
    return re.sub(r"(?i)^(.*), (the|a|an)$", r"\2 \1", title)


def spelled(a, b):
    """The kind of the one difference in spelling between two titles, or None."""
    x, y = (unicodedata.normalize("NFC", t).casefold().strip() for t in (a, b))
    if x == y:
        return None
    if fronted(x) == fronted(y):
        return "article_position"
    if " ".join(x.replace("&", " and ").split()) == " ".join(y.replace("&", " and ").split()):
        return "and_sign"
    if APOSTROPHES.sub("", x) == APOSTROPHES.sub("", y):
        return "apostrophe"
    if bare(x) == bare(y):
        return "accent"
    if re.sub(r"[\W_]", "", x) == re.sub(r"[\W_]", "", y) and BESIDE_DIGIT.findall(x) != BESIDE_DIGIT.findall(y):
        return "digits_and_signs"
    # "Vol." and "Volume" alone say nothing about the number.
    if re.sub(r"\bvol\b", "volume", kit.fold(a)) != re.sub(r"\bvol\b", "volume", kit.fold(b)) and numbered(a) == numbered(b):
        return "number_spelling"
    return None


def stem(title):
    return " ".join(w for w in numbered(title).split() if not w.isdigit() and w not in MARKS.values())


def labels(f, prop, values):
    """(value, English label) of the Wikidata items that hold one of ``values``."""
    for start in range(0, len(values), 400):
        block = " ".join(f'"{v}"' for v in values[start:start + 400])
        for row in f.sparql(f"""SELECT ?v ?l WHERE {{ VALUES ?v {{ {block} }}
 ?i wdt:{prop} ?v ; rdfs:label ?l . FILTER(lang(?l) = "en") }}"""):
            yield row["v"], row["l"]


def unbracketed(text):
    # A trailing bracket of Wikipedia is a page name, not part of the title.
    return re.sub(r"\s*\((?:[^()]*\b(?:film|video game|series)|\d{4})\)$", "", text)


# -- each source gives (medium, value, other record) where the titles differ --

def series(f, data):
    shows = defaultdict(list)
    table = pq.read_table(data / "tvmaze-shows-train-00000-of-00001.parquet").to_pylist()
    for row in table:
        if row["imdb_id"] and row["name"]:
            shows[row["imdb_id"]].append(row)
    seen = {}
    for kind in ("Q5398426", "Q1259759", "Q63952888", "Q581714", "Q526877"):
        for row in f.sparql(f"""SELECT ?v ?l WHERE {{ ?i wdt:P31 wd:{kind} ; wdt:P345 ?v ;
 rdfs:label ?l . FILTER(lang(?l) = "en") }}"""):
            seen[row["v"]] = row["l"]
    for imdb, label in seen.items():
        if len(shows.get(imdb, ())) == 1 and spelled(label, shows[imdb][0]["name"]):
            row = shows[imdb][0]
            japanese = row["type"] == "Animation" and row["language"] == "Japanese"
            yield "anime" if japanese else "series", imdb, label, kit.tvmaze_show(row)


def dbpedia_labels(f, kind, link, only=""):
    """(page, label, id) of the DBpedia pages of one class whose label has a figure or a sign."""
    for offset in range(0, 30000, 10000):
        # Virtuoso pages a sorted result only from a subquery.
        rows = kit.dbpedia(f, f"""SELECT ?p ?label ?id WHERE {{ {{ SELECT DISTINCT ?p ?label ?id WHERE {{
 ?p a dbo:{kind} ; {link} ?id ; rdfs:label ?label .
 FILTER(lang(?label) = 'en' && regex(?label, "[0-9&']| (II|III|IV|VI) |[^ ] (II|III|IV)$")) {only} }}
 ORDER BY ?p ?label ?id }} }} LIMIT 10000 OFFSET {offset}""")
        yield from ((r["p"], unbracketed(r["label"]), r["id"]) for r in rows)
        if len(rows) < 10000:
            return
    raise SystemExit(f"more {kind} rows than the pages hold: add pages")


def dbpedia_record(page, title, outside, medium):
    return kit.record("dbpedia", page.rsplit("/", 1)[1] + "@en", outside, title=title, medium=medium)


def films(f, data):
    pages = defaultdict(set)
    for page, title, digits in dbpedia_labels(f, "Film", "dbo:imdbId"):
        digits = digits.removeprefix("tt")
        if digits.isdigit():
            pages["tt" + digits.zfill(7)].add((page, title))
    pages = {imdb: next(iter(found)) for imdb, found in pages.items() if len(found) == 1}
    for imdb, label in labels(f, "P345", sorted(pages)):
        page, title = pages[imdb]
        if spelled(label, title):
            yield "film", imdb, label, dbpedia_record(page, title, {"imdb": imdb}, "movie")


def games(f, data):
    pages = defaultdict(set)
    link = "<http://www.w3.org/2002/07/owl#sameAs>"
    only = "FILTER(STRSTARTS(STR(?id), 'http://www.wikidata.org/entity/'))"
    for page, title, uri in dbpedia_labels(f, "VideoGame", link, only):
        pages[uri.rsplit("/", 1)[1]].add((page, title))
    pages = {item: next(iter(found)) for item, found in pages.items() if len(found) == 1}
    ids = sorted(pages)
    for start in range(0, len(ids), 400):
        block = " ".join(f"wd:{i}" for i in ids[start:start + 400])
        for row in f.sparql(f"""SELECT ?i ?l WHERE {{ VALUES ?i {{ {block} }}
 ?i wdt:P31 wd:Q7889 ; rdfs:label ?l . FILTER(lang(?l) = "en") }}"""):
            item = row["i"].rsplit("/", 1)[1]
            page, title = pages[item]
            if spelled(row["l"], title):
                yield "game", item, row["l"], dbpedia_record(page, title, {"wikidata": item}, "game")


def open_library(data, **filters):
    columns = ["olid", "title", "authors", "first_publish_year"]
    for part in sorted(data.glob("openlibrary-books-*.parquet")):
        for row in pq.read_table(part, columns=columns, **filters).to_pylist():
            if row["olid"] and row["olid"].endswith("W") and row["title"] and len(row["authors"] or []) == 1:
                yield row


def book_record(row):
    return kit.record("openlibrary", row["olid"], {"openlibrary_work": row["olid"]}, title=row["title"],
                      artist=row["authors"][0], medium="book", year=row["first_publish_year"] or None)


def books(f, data):
    seen = {r["v"]: r["l"] for r in f.sparql("""SELECT ?v ?l WHERE {
 ?i wdt:P31 wd:Q7725634 ; wdt:P648 ?v ; rdfs:label ?l . FILTER(STRENDS(?v, "W") && lang(?l) = "en") }""")}
    for row in open_library(data, filters=[("olid", "in", sorted(seen))]):
        if row["olid"] not in kit.NOT_ONE_BOOK and spelled(seen[row["olid"]], row["title"]):
            yield "book", row["olid"], seen[row["olid"]], book_record(row)


# -- the parts --

def wikidata_side(f, medium, values):
    """The Wikidata record of each value, built as the other parts build it."""
    if medium == "book":
        found = kit.wikidata(f, "P648", values, "openlibrary_work", who="P50", language_prop="P407")
        name = "book"
    else:
        found = kit.wikidata(f, "P345", values, "imdb", who="P57" if medium == "film" else None)
        name = "movie" if medium == "film" else "episodic_series"
    return {v: kit.with_medium(r, name) for v, r in found.items()}


def spellings(f, pairs, data, cache):
    found = defaultdict(list)
    for source in (series, films, games, books):
        for medium, value, label, other in source(f, data):
            if kit.USED & kit.ids(other):
                continue
            found[spelled(label, other["signals"]["title"])].append((medium, value, label, other))
    for kinds, count in SHARES:
        # One kind and medium after the other, so that a large one cannot fill the share.
        turns, used = defaultdict(list), defaultdict(int)
        for kind in kinds:
            rows = kit.take(found[kind], len(found[kind]), lambda c: (c[0], c[1]))
            print(kind, len(rows), "candidates")
            for row in rows:
                key = (row[0], stem(row[2]))
                if used[key] < PER_GROUP:
                    used[key] += 1
                    turns[kind, row[0]].append(row)
        order = [rows[i] for i in range(count) for _, rows in sorted(turns.items()) if i < len(rows)]
        chosen = order[:count + 10]  # spare, for values that two items hold
        sides = {}
        for medium in {c[0] for c in chosen} - {"game"}:
            sides[medium] = wikidata_side(f, medium, sorted(c[1] for c in chosen if c[0] == medium))
        taken = 0
        for medium, value, label, other in chosen:
            if medium == "game":
                a = kit.record("wikidata", value, {"wikidata": value}, title=label, medium="game")
            else:
                a = sides[medium].get(value)
            if a and taken < count and spelled(a["signals"]["title"], other["signals"]["title"]):
                pairs.add(medium, a, other, True, spelled(a["signals"]["title"], other["signals"]["title"]))
                taken += 1


def book_packaging(f, pairs, data, cache):
    marked = {r["olid"]: r for r in open_library(data) if re.search(BOOK_PACKAGING, r["title"])}
    print("open library titles with a packaging word", len(marked))
    plain = {}
    for olid, label in labels(f, "P648", sorted(marked)):
        if kit.fold(label) == kit.fold(re.sub(BOOK_PACKAGING, "", marked[olid]["title"])):
            plain[olid] = label
    wd = wikidata_side(f, "book", sorted(plain))
    groups = defaultdict(list)
    for olid in set(plain) & set(wd):
        if ("openlibrary", olid) in kit.USED:
            continue
        groups[marked[olid]["authors"][0]].append(olid)
    few = [o for ids in groups.values() for o in kit.take(ids, PER_GROUP, str)]
    for olid in kit.take(few, 20, str):
        pairs.add("book", wd[olid], book_record(marked[olid]), True, "packaging_word")


def release_packaging(f, pairs, data, cache):
    """A release "X (Deluxe Edition)" and its release group "X"."""
    groups = {}
    for words in ("deluxe edition", "deluxe version", "reissue", "box set", "expanded edition",
                  "special edition", "limited edition"):
        query = f'release:"{words}" AND primarytype:album AND status:official'
        for item in kit.mb_search(f, "release", query):
            group, credit = item["release-group"], item.get("artist-credit", [])
            found = re.fullmatch(rf"(?i)(.+?)\s*[(\[](?:{PACKAGING})[)\]]", item["title"])
            if (found and len(credit) == 1 and not group.get("secondary-types")
                    and "remaster" not in (item.get("disambiguation", "") + item["title"]).lower()
                    and kit.fold(found[1]) == kit.fold(group["title"])):
                groups.setdefault(group["id"], (item, credit[0]))
    ids = sorted(groups)
    firsts = {}
    for start in range(0, len(ids), 80):
        query = " OR ".join(f"rgid:{i}" for i in ids[start:start + 80])
        for item in kit.mb_search(f, "release-group", query):
            if len(item.get("artist-credit", [])) == 1:
                made = kit.release_group(item)
                made.pop("type")
                firsts[item["id"]] = made
    artists = defaultdict(list)
    for ident, first in firsts.items():
        item, credit = groups[ident]
        year = kit.year(item.get("date"))
        # A later year would add a second difference to the title.
        if ("musicbrainz_release_group", ident) not in kit.USED and (year is None or year == first["signals"].get("year")):
            other = kit.record("musicbrainz", item["id"], {"musicbrainz_release_group": ident},
                               title=item["title"], artist=credit["name"], medium="music", year=year)
            artists[credit["artist"]["id"]].append((first, other))
    few = [p for rows in artists.values() for p in kit.take(rows, PER_GROUP, lambda p: p[0]["id"])]
    for a, b in kit.take(few, 40, lambda p: p[0]["id"]):
        if b["id"] not in UNCONFIRMED:
            pairs.add("music", a, b, True, "packaging_word")


PARTS = {"spellings": spellings, "book_packaging": book_packaging, "release_packaging": release_packaging}
