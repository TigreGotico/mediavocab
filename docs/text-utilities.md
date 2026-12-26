# Text utilities
<!-- agent-hint
covers: normalisation, comparison, hashing and the ISO helpers
source: mediavocab/text/
generated: no
verify: python -c 't=open("docs/text-utilities.md", encoding="utf-8").read().split("\n-" + "->\n", 1)[1]; import inspect, re, mediavocab.text as x; from mediavocab.text import compare as _, IDENTITY_FIELDS; from mediavocab.text.normalize import normalize; import sys; c=sys.modules["mediavocab.text.compare"]; n=lambda s: set(re.findall(r"`([a-z_]+)`", s)); assert n(t.split("strict merge):")[1].split("Import via")[0]) == IDENTITY_FIELDS and "set of %d field" % len(IDENTITY_FIELDS) in t; assert n(re.search(r"manifestation-level identity \((.*?)\)", t, re.S)[1]) == set(c._RELEASE_HASH_FIELDS); assert all(getattr(x, k) == float(v) for k, v in re.findall(r"^([A-Z_]+) += ([0-9.]+)$", t, re.M)); bad=[f for f, a in re.findall(r"^([a-z_0-9]+)\(([^)]*)\) *->", t, re.M) if not [p.strip(" *").split("=")[0] for p in re.split(r",\s*", a)] == list(inspect.signature(getattr(x, f)).parameters)[:a.count(",") + 1]]; ex=re.findall(r"^([a-z_]+)\(\w+\) +# (.*?) → \x27([^\x27]*)\x27", t, re.M); bad+=[(f, q) for f, a, r in ex for q in re.findall(r"\x27([^\x27]*)\x27", a) if getattr(x, f)(q) != r]; assert len(ex) == 1 and not bad, (ex, bad); exec(re.search(r"^```python\n(from typing.*?)^```$", t, re.S | re.M)[1]); r=x.parse_title("Blade Runner (1982) [Director\x27s Cut] [4K UHD]"); assert (r.title, r.year, r.source_format) == ("Blade Runner", 1982, "4K UHD")' && python -m pytest -q tests/text
see: stability.md
-->

`mediavocab.text` has six modules for normalisation, comparison, parsing,
classification and validation. It needs the two dependencies of the package,
`pydantic` and `ovos-spec-tools`.

## `mediavocab.text.normalize`

```text
strip_diacritics(text)         # 'café' → 'cafe'
normalize(text)                # full pipeline; suitable for fuzzy comparison
fuzzy_ratio(a, b) -> float     # SequenceMatcher on normalised strings, [0, 1], same in both orders
best_match(query, candidates)  # → (best, score)
title_words(text)              # tokenise, strip articles
```

`normalize()` strips diacritics, lowercases, removes featured-artist
credits (`(feat. Drake)`, `ft. Someone`), removes parenthetical /
bracketed suffixes, collapses non-word characters, and trims
whitespace. Output is canonical for fuzzy matching.

## `mediavocab.text.identity`

`FIELDS` says, for each identity field, when two values agree and which form of
a value `work_hash` and `signal_hash` read. A field can have a second entry for
an operation that compares it by another rule.

Some rules stay outside the table: the `S` and `E` prefixes and the
`content_form` part of `signal_hash`, the format parts of `release_hash`, and
the bonuses of `score`.

A value that one side does not have never disagrees. A hash and a comparison
read a value differently: two values can agree and give two hashes.

| Field | Two values agree when |
| :--- | :--- |
| `title`, `series_title` | the fuzzy ratio or the token-sort ratio is 0.92 or more, and the sequel numbers are equal |
| `artist` | each name of one side is a name of the other, or the fuzzy ratio is 0.90 or more |
| `year` | they differ by 1 at most; always between two books |
| `runtime` | see the table below |
| `edition`, `source_format` | they are equal when case, accents, spaces and punctuation are ignored; a dot between two digits and a "+" after a digit count |
| `fanedit_subtype` | they are equal when case is ignored |
| `country`, `language` | they name the same ISO code |

| Medium | Two runtimes agree when |
| :--- | :--- |
| `MOVIE`, `SHORT_FILM` | they differ by 10 % of the longer one at most |
| no medium on either side | they differ by 5 seconds at most |
| `EPISODIC_SERIES`, `PLAYLIST` | always: the runtime is not compared |
| all others | they differ by `RUNTIME_HASH_QUANTUM_S[medium]` seconds at most |

The runtime tolerance of `compare` is a rule of the comparison. It is not the
rounding of `work_hash`.

A sequel number is a number at the end of a title: 1 to 999, or a Roman number
up to XXXIX, or C. `score` and `match_quality` give 0 for the title of another
sequel. A title without a number is the same as number 1 only after a word
such as "part": "Dune" and "Dune: Part One" agree. For a bare 1 at the end the
title ratio alone decides, so "Taxi" and "Taxi 1" do not agree. "Rocky II" and "Rocky 2"
agree. One Roman letter counts only when the rest of the two titles is equal.
When only one title has a number, the two differ by it only when the other title
is the rest of the numbered one. Two titles that are equal apart from one number
at the same place also differ: "Symphony No. 3 in D" and "Symphony No. 5 in D".
When the one number is in digits in one title and the same Roman number in the
other, up to XXXIX, and it is not the first word, the two agree: "Witchcraft 13: Blood of the
Chosen" and "Witchcraft XIII: Blood of the Chosen".
A year and a tag such as "1080p" or "4K" are no number. An ordinal next to a
word such as "part" is a number: "Deuxième partie" is "Partie 2". An English
ordinal in digits is a number wherever it stands: "Friday the 13th" and
"Friday the 12th" do not agree.

One to ten are numbers after a word such as "part", "volume", "chapter",
"book" or "season", in English, Danish, Portuguese, Spanish, French, German and
Italian: "Part Two" is "Part 2". Two titles that differ in spaces and signs only
agree: "Area 51" and "Area51".
A year, a number with a leading zero and a number in brackets are no sequel
numbers.

One number can follow different words. "Vol. 3", "Volume 3", "v. 3", "Tome 3",
"Band 3", "nº 3" and "#3" are one form, and so are "Part 2" and "Pt. 2". A
volume and a part stay different. When both titles have such a word and a
number, 0 counts, and the number also counts with a leading zero or in
brackets: "(Vol 02)" is "Vol. 2", "(Part One)" is "Part 1", and "(Vol 1)" is not
"(Vol 2)". "(Book 2)", "(Vol 2.5)", "(Vol. 1-3)" and "(Volume 2 of 5)" are not
read.

Two titles that are equal apart from a different year at the end, such as
"annual 2009" and "annual 2010", do not agree. `score` and `match_quality` give
0 for them. A year in brackets is not part of the title.

A bracket that holds only a year or only a country counts when both titles, or
both series titles, have one. "Battlestar Galactica (1978)" and "Battlestar
Galactica (2004)" conflict. A country counts only for series: "The Office (UK)"
and "The Office (US)" are two shows, and "Sonic the Hedgehog (Japan)" and
"(USA)" are two releases of one game. `score` gives 0 for two such titles and
halves for two such series titles. A bracket on one side only, or with other
words, says nothing. Years one apart are one year. A year in a title says
nothing for two books, which have one year for each edition, or for two records
whose `year` fields agree. The codes for a country are US, USA, UK, GB, AU, NZ
and CA, in capitals, and "U.S.", "U.S.A." and "U.K." are read too. Give any
other country its name in full: "(DE)" and "(FR)" often name a dub, and they say
nothing. "(Reunion)" says nothing, because it is most often an episode word.

"Song feat. X Part 1" and "Song feat. X Part 2" are two titles, though
`normalize` drops all that follows the guest credit. `work_hash` is one for the
two, and a chapter or a bare number behind a credit is not read.

For a book, a title with a subtitle on one side only, such as "Dune" and
"Dune: Part One", is a conflict. A tail that names a release or a binding ("A Novel", "EP",
"Single", "TB", "Remastered") is no subtitle. `compare_signals` lets the two
agree when both sides have the year and the artist, and these agree. `compare`
reads no creator, so for it the pair always conflicts. Music, films and series
have no subtitle rule: the title ratio and the sequel numbers decide. A tail
that is long for the title ("Song - Live", "Requiem: Lacrimosa") gives a
conflict, and a short tail after a long title does not. A "live" or "remix"
mark of music is a conflict at any length. A tail that is no subtitle, as in "Educated: A
Memoir", is left to the title ratio. `score` and `match_quality` do not know the
subtitle rule.

`Signals.aka` holds other titles. `compare_signals` and `match_quality` compare a
main title with each title of the other side. Two other titles are never compared
with each other, because a source often puts the name of a series or a franchise
there. An other title with no letter or digit, or of one Latin letter, does not
count; `score` leaves it out also. So a main title "V" does not agree with an
other title "V". `match_quality` takes an equal title, else the
best ratio over the main title and the first five others of each side, so the
order of `aka` counts. `compare` reads the main title only. `match_keys(record)` gives the candidate
keys of a `Work` or `Signals`: the medium and each known title without a leading
English article.

One artist field can name several artists with `,`, `;`, `&`, `+`, "and" or
"feat.". "A & B" agrees with "A". A leading "The", "Dr", "Sir" and such, and a
trailing "CBE", "OBE" or "MBE", do not count. A name that
is only a part of another name is another artist: "Prince" is not "Prince
Royce".

These forms of one name agree:

- "P!nk" and "Pink": a "!" between two letters is an "i".
- "AC/DC" and "ACDC": spaces and signs do not count, if each word has two
  letters or more. "May-a" is not "Maya", and "H.O.S.T." is not "The Host".
- "Bach, Johann Sebastian" and "Johann Sebastian Bach", word for word.

An initial is not a form of a given name: "J. Smith" reaches too many people.
`compare_signals` alone takes two or more initials in place of the given names
("J. R. R. Tolkien" and "John Ronald Reuel Tolkien"), and an initial beside the
same first name in full ("Robert M. Young" and "Robert Milton Young"). The
family name and the number of given names must be equal. `merge`, credits,
external IDs and hashes do not read initials.

"Various Artists", "Various Artist", "Various", "VA" and "V.A." name no artist.
They agree with each other, not with a name. "V & A" is a name.

Two forms with different external IDs of one kind are two artists. `merge`
holds one credit for two forms only when neither has an external ID, or when
they have an equal one. Else it keeps both credits, so no ID moves. So `merge`
of "Pink" with an ID and "P!nk" without one holds two credits, and its
`work_hash` is not that of "Pink". An exact name joins its own credit before a
form of it: "Lina" and "Li Na" stay two credits when one record has both and
the other has one of them. Two names with no script in common, such as "Katya
Lel" and "Катя Лель", cannot be compared. `compare_signals` then lets the artist
agree only when both records have a year or a runtime that agrees. Such a pair does not
vouch for a subtitle.

### Spellings of one title

The same operations read these spellings of the main titles as one. They do not
read them in `aka`. A main title as it is given also agrees with the same text
in `aka`. No hash reads these spellings.

- "&" and "and" or "e", when the other title writes the word.
- For a book, "A Novel" after ":" or "," at the end.
- A number word and its digits, one to ninety-nine in English, when the two
  titles have two words or more and are else equal: "Three Kings" and "3 Kings",
  "The Thirty-Nine Steps" and "The 39 Steps", but not "Seven" and "7".

`match_keys` does not read these spellings.

### Episode titles

For an episode, `compare`, `compare_signals`, `score` and `match_quality` read
two titles in one form:

- A number in front of the title is dropped when it is the number of the
  episode: `Chapter 3 "Schooltown Follies"` is "Schooltown Follies".
- "(1)", ", Part I" and "(Part One)" at the end are one spelling. Two parts
  with other numbers do not agree.

A title with a part and a title without one are compared as they are.

### Live and remix marks

For music, a title whose trailing bracket or " - " tail says "live" or "remix"
does not agree with a title that has no such mark: "Lover" and "Lover (Live
from Paris)" are two recordings. `compare`, `compare_signals`, `score` and
`match_quality` all read the mark. "live" counts alone, at the end of the
tail, or before a place or a year, so "(Live and Let Die)" is a name. "live"
after "I", "we", "they", "to" or "long" is part of a phrase, so "(The Place
Where We Live)" is no mark. "I" after a word such as "part" or "disc" is a
number, so "(Part I Live)" is a mark; with "the", "every" or "this" before
that word it is not. Only the last 8 brackets and tails of a title are read
for a mark, and only the first 8 subtitle marks of a book title. The record
without the mark agrees when its `edition` says "live" or "remix". The words
are in the `version_*.voc` files of each locale.

Two marked titles are compared as titles: "Live in Paris" and "Live in Tokyo"
agree. `signal_hash` and `match_keys` do not read the mark.

### Known limits

- One artist in two scripts conflicts when no year and no runtime is on both
  sides. Two artists in two scripts agree when a year or a runtime is near by
  chance.
- Two releases of one artist with the same title and no mark agree, such as a
  single and an album. No field of `Signals` tells them apart.
- A live album whose title one catalogue writes without "Live" does not agree
  with the title that has it.

## `mediavocab.text.compare`

```text
TITLE_MIN  = 0.92
ARTIST_MIN = 0.90
YEAR_WINDOW = 1

# Per-MediaType hash quantum (spec §6.2).
# A positive integer N rounds runtime to the nearest N seconds before hashing.
# `QUANTUM_SKIP` (-1) excludes runtime from the hash entirely. Films and series
# are compared by another rule.
RUNTIME_HASH_QUANTUM_S: dict[MediaType, int]

compare(a, b) -> List[Conflict]   # only overlapping disagreements
score(query, candidate) -> float  # [0, 1] match quality
match_keys(record) -> set[str]    # candidate keys of a Work or Signals
merge(*works) -> Work             # longest agreeing title, else first value; lists joined
merge_releases(*releases) -> Release
# providers=[...] with MergeStrategy(provider_priority=[...]) puts the preferred source first
work_hash(w) -> str               # SHA-256 fingerprint of the Work identity fields
release_hash(r) -> str            # stable SHA-256 over Release identity fields

IDENTITY_FIELDS: frozenset[str]   # fields that trigger IdentityConflict on disagreement
```

`score` compares the main title of each work with each title of the other, its
`aka` and `localized_titles` included. It does not compare two other titles.

`IDENTITY_FIELDS` is the authoritative set of 13 field names whose disagreement
constitutes two different Works (and can raise `IdentityConflict` in strict merge):
`title`, `media_type`, `content_form`, `year`, `country`, `language`, `runtime`,
`season`, `episode`, `series_title`, `variant_kind`, `edition`, `source_format`.
Import via `from mediavocab.text import IDENTITY_FIELDS` or
`from mediavocab.text.compare import IDENTITY_FIELDS`.

`merge` and `merge_releases` compare each record with the result so far, by
`compare`. For music, two artists that share no name and no
external ID are a conflict too. The `work_hash` still reads the names.
A value that only one record has is no conflict. A conflict raises
`IdentityConflict`. `.fields` names the fields in conflict, `.field` is the
first of them, and `.values` holds its two values. With `strict=False`, the
first value stays, and one warning names both titles and the field. `merge` also
logs a warning for a dropped external ID of one kind, in strict mode too.

A list holds one credit for a person and role, and one track for a work. When a
credit or a track that is not added holds another role text, note, name, track
title or slot, the merge logs a warning, in strict mode too. Each list gives one
warning for each kind of loss: it names a single loss, else it gives the count
and the first three. A loss of `relation_role`, of the `kind` of the entity, of
`section`, `offset`, `length_override`, `is_bonus`, `attributed_to`, or of
another field of the work of a dropped track, gives no warning. An equal line
comes once in a process.

Without a `strategy`, `merge` takes the longest of two titles that `compare`
takes as equal, and keeps the first `title` and `edition` on a conflict. The
spaces at the ends do not count and are not stored. Of two titles that differ
in case only, the first stays. A
`MergeStrategy` that you give is followed on a conflict too. A second merge of
the same record can then change the result.

The result of `merge`, `merge_all` or `merge_releases` shares nested values,
such as the external IDs of a credit or a dictionary in `extra`, with the
other records. Take a deep copy before you change one in place.

Two main titles that differ are no conflict when nothing else differs, they
carry no other live or remix mark, and one is a known title of the other
record. Then `merge` keeps one title and puts the other into `aka`.

The lists of two records are joined only when the records have no conflict.
An item of the second record is added when the first has no equal item:

| List | Two items are equal when |
|---|---|
| `credits` | the role and the person are equal |
| `tracklist`, `contents` | `compare` finds no conflict between the works |
| `relations` | the kind is equal, and the targets have no conflict |
| `localized_titles` | the language and the normalised title are equal |
| `chapters` | the offset is equal |
| `accessibility` | `kind`, `language`, `sdh` and `forced` are equal |
| `aka`, `content_genres`, `original_languages`, `subtitle_languages`, `regions_available` | the strings are equal |

`extra` is joined by key. On a key that both records have, the first value stays, without a warning.

A person is equal by external ID. Two different IDs of one kind are two persons.
Without an ID of one kind on both sides, the name decides, without case. A role
is equal by `relation_role`, or by the `role` text when one side has none.
`creator` and `performer` are two roles.

Two track lists are joined only when each slot (disc, position) that both fill
holds the same works. A join of two filled lists sorts tracks by slot and
chapters by offset. `merge_releases` keeps the `work` of the first release. With a
priority that work holds the single values of the preferred work and the lists of
the first, and `region_locked` and `regions_available` both follow the priority
order.

`work_hash` is a fingerprint, not an ID: it changes when a record learns a
year, a runtime or another identity field. Do not use it as a stored key.
It excludes `credits`, `aka` and `content_genres`, with one exception: for
music it reads the artist, because two songs with one title by two artists are
two works. It includes `series_title` to prevent S01E01 collisions across
different shows.

`release_hash` combines `work_hash(release.work)` with the
manifestation-level identity (`region`, `container`, `codec`, `bitrate`,
`platform`, `resolution`, `audio_language`). Two Releases of
the same Work that differ only in `uri` / `image` /
`accessibility` / `release_status` hash identically. A director's
cut on Blu-ray vs DVD does not. Use as a per-edition dedup seed.

`score` halves on year mismatch beyond `YEAR_WINDOW`, halves on
`MediaType` mismatch (with `GENERIC` permissive on either side),
halves on `country` and `language` mismatch (when both sides specify
them; codes and names are compared in the same form as `compare` uses, so
`UK` and `GB` agree), and: for episodic media (`EPISODIC_SERIES` / `PODCAST` /
`RADIO` / `AUDIO_DRAMA`): it also halves on `series_title`
mismatch and on differing `season` / `episode`. It adds small bonuses
for matching `variant_kind` and overlapping `content_genres`.

### Find candidates

`match_keys` is a fast index, and it is not complete. Two records of one work
share no key when their titles differ in more than a leading English article
("the", "a", "an"), or when their media differ. A record without a medium shares
no key with one that has it. Search each medium, or fill it first.

In the match set (`benchmarks/match/`), one true pair in four shares no key
without `aka`. Where `aka` holds the titles of the sources on both sides, about
one in fifty shares none. Fill `aka` with every known title before you use keys.
When no key matches, search by an outside id or with the title search of the
catalogue, and compare the results with `compare_signals`. A missing shared key
does not mean another work, and a pair that shares a key can still conflict.

## `mediavocab.text.title_parse`

```text
parse_title(raw, lang=None) -> TitleParseResult
```

Pure regex + locale-vocab parser. Lifts `title`, `year`, `season`,
`episode`, `variant_kind` (a `mediavocab.VariantKind`), `edition`,
`source_format`, `language_hint`, and `aka` from raw title strings
like `"Blade Runner (1982) [Director's Cut] [4K UHD]"`. The
`lang` parameter selects the locale vocabulary: see
`mediavocab.locale` and `docs/patterns/...` for available languages.

`parse_title` does not split an artist from a title: "Queen - Bohemian Rhapsody" stays one title.

The input is a title as a person writes it: a search result, a page or an
upload name. Names of files belong to [guessit](https://github.com/guessit-io/guessit),
for example `guessit.guessit("Show.Name.S01E02.720p.WEB-DL.x264-GRP.mkv")`.
[metadatarr](https://github.com/TigreGotico/metadatarr) reads the names of video
files with guessit when its extra `tag` is installed.

A live or remix mark in a bracket or a " - " tail stays in `title`, as in
"Song (Live at Wembley)" or "Song - Live at Wembley": it names another
recording, and `compare_signals` reads it there. Such a mark gives no `aka` and
no edition. A tail stays only when nothing else is read in it: no season,
episode, year, edition, upload mark, language or format. Otherwise the tail is
read as any other text, so "Song - 2011 Remix" gives "Song - Remix" and the year
2011. A bracket stays with what it holds, and a year after a comma in it, as in
"(Live at Paris, 1972)", is the `year`. After "Live," a bracket holds only a
month, a date or a year, so "(Live, Episode 5)" is read as any other bracket. A
mark in another piece between pipes leaves with that piece.

What a bracket does depends on its content. The first row that fits counts:

| Content of the bracket | `title` | Also |
| :--- | :--- | :--- |
| a year, or, in a round bracket, a name with a country and a year | leaves | `year`; the name goes to `aka` |
| a language mark, as in "(Spanish Dub)" | leaves | `language_hint` |
| a format, as in "(DVD)" | leaves | `source_format` |
| two or three letters in a square bracket, as in "[Foo]" or "[HD]" (which gives `hd`), but not "[REC]" | leaves | `language_hint`, none for "[ISO]" |
| a picture size or a codec, as in "(1080p)", "[1080p]", "[8K]", "[Full HD]", "[10bit]" or "[FLAC]" | leaves | no field |
| a season or an episode, as in "(Season 2)" or "(Episode 5)" | leaves | `season` or `episode` |
| an edition that the lists know, as in "(Director's Cut)" | leaves | `edition` |
| an upload mark, as in "(Official Video)"; "(Movie)" and "(Complete)" only in a round bracket | leaves | |
| a tag in a round bracket, as in "(Trailer)": an entry of `tag_bracket.voc`, `tag_language.voc`, `trailer_keywords.voc`, `marker_promo.voc` or `music_video_keywords.voc`, but not of `tag_except.voc` | leaves | `aka` |
| a live or remix mark | stays | |
| "from" or "feat" words in a round bracket | stays | |
| other content of fewer than four characters in a round bracket, not three digits | stays | |
| three or more digits in a round bracket, not a year | leaves; stays when it starts the name | |
| other words in a round bracket | stays | `aka` |
| other words in a square bracket | stays | |

Other words in a round bracket also leave the title in two cases, and stay in
`aka`. The first case is a script change: the bracket has Latin letters only and
the rest of the line does not, or the reverse. The second case is a line with a
year, a language or a format, when the bracket does not start the name. So the
title depends on the rest of the line: "Sweet Dreams (Are Made of This)" keeps
its bracket, and "Sweet Dreams (Are Made of This) (1983)" gives "Sweet Dreams".

The title ends at an upload mark: a language, a picture size, a codec, a
season or an episode. Most of these words are also words of names, as in
"Street Fighter 2 HD Remix". Such a mark counts only in a bracket, at the end,
before a separator or before another mark. A trailer mark and `S01E02` always
count. The words are in `mediavocab/locale`, and the language words of all
locales are read for each name.

An article before a trailer mark belongs to it, at the start or after a
separator: "Dune - Il Trailer Ufficiale" gives "Dune". After such an article,
"for" or "of" after the mark leaves too, as in "The Official Trailer for Dune".
At the start of a title, the article belongs to the mark only with such a word:
"O Official Trailer" gives "O". Between pipes, a part that holds only the name
of a service, such as "Netflix", is not the title.

A year after a name is read up to 2029, also when it is part of the name, as in
"Wonder Woman 1984". A later number without brackets is part of the name, as in
"Agenda 2030". The limit is a constant, so the answer for a title is the same in
each year.

## `mediavocab.text.classify`

```text
classify_video(title, description="", length=0,
               is_live=False, is_upcoming=False,
               is_official_artist=False, is_podcast=False,
               channel_tags=None, lang=None) -> ClassificationResult
extract_tags(title, description="", lang=None) -> List[str]
```

Title / description / metadata classifier returning a multi-axis
`ClassificationResult` with typed mediavocab fields:

| Field | Type | Notes |
|---|---|---|
| `media_type` | `Optional[MediaType]` | Inferred canonical type, or `None` |
| `content_form` | `ContentForm` | `PRIMARY` / `TRAILER` / `EXCERPT` / … |
| `content_genres` | `List[str]` | Genre tags from `GENRE_*` |
| `programme_format` | `Optional[ProgrammeFormat]` | Documentary / concert / news / … |
| `confidence` | `float` | Rough [0.0, 1.0] hint, not a guarantee |

All fields are optional or have safe defaults: partial results are
valid. `extract_tags` returns orthogonal genre / era / format labels
(horror, full-album, narrated, silent-era, …). Both are locale-aware
via the optional `lang` parameter.

`classify_video` answers only when the input holds evidence:

- With no evidence, `media_type` is `None` and `confidence` is 0.0.
- A `length` is evidence: up to one hour gives `short_film`, more gives `movie`.
- A season word with a number of one or two digits in the title gives
  `episodic_series`. The words of all locales are read, because the language of
  a title is not the language of the caller: "Saison 1", "2. Staffel",
  "1ª Temporada".
- An episode word without a season numbers an instalment of any medium, so
  "Folge 12" gives no medium. The English "episode 12" gives `podcast`.
- "(Lyrics)" or "[Lyrics]" in the title gives `music_video`.
- A title with a phrase of `talk_keywords.voc`, such as "how to play",
  "drum cover" or "review", gets no answer from "(Lyrics)".
- The reaction words of all locales are read in the title, not in the
  description. Outside `lang="da-dk"`, only "første reaktion" and "blind
  reaktion" count from the Danish words on their own. The other Danish words,
  and "responds to", count beside a trailer word.
- "Movie CLIP" and "Movieclips" in the title give the content form `excerpt`.
- "FM" with a station frequency, or an AM station, gives `radio`. "Rádio" also
  needs a frequency or a station word such as "Web" or "Online".
- With `is_live=True`, a TV word in the title ("TV", "Televisión", "Canal 5")
  gives `tv` with confidence 0.7. With no evidence the confidence is 0.5,
  because a live stream is often not a television channel.

## `mediavocab.text.isbn`

```text
normalize_isbn(value) -> Optional[str]   # strips formatting; preserves trailing X
isbn10_to_13(isbn10)  -> Optional[str]
isbn13_to_10(isbn13)  -> Optional[str]   # None for 979-prefixed (no ISBN-10 form)
```

Used by `ExternalIds` to auto-pair ISBN-10 / ISBN-13
representations on construction so two providers using different
conventions don't produce divergent records.

## `IsoDate`: annotated date/datetime validator

`mediavocab.text.IsoDate` (also `from mediavocab.text import IsoDate`) is a
pydantic `Annotated[str, AfterValidator]` type from `mediavocab/_iso_date.py`.
Use it on any model field that carries an ISO-8601 date or datetime string.

```python
from typing import Optional

from mediavocab.text import IsoDate
from pydantic import BaseModel

class MyModel(BaseModel):
    release_date: Optional[IsoDate] = None
```

Accepted forms: `YYYY`, `YYYY-MM`, `YYYY-MM-DD`, `YYYY-MM-DDTHH:MM[:SS[.fff]][Z|±HH:MM]`.
Empty string and `None` pass unchanged (absence is not a value: A2).
The string is returned verbatim. It is never normalised, so dedup hashes remain
stable even when sources provide different precisions.

`parse_iso_date(value) -> Optional[str]` is the
underlying validator function, callable directly when pydantic validation is not
in scope.

## `mediavocab.text.iso`

```python
from mediavocab.text import (
    normalize_country, normalize_language, validate_country, validate_language,
)

print(validate_language("eng"))             # en
print(validate_language("grc"))             # grc
print(validate_country("us"))               # US
print(normalize_language("English"))        # en
print(normalize_country("United States"))   # US
```

`validate_language` also takes the codes "qaa" to "qtz", which ISO 639-2 keeps
for local use.

Validation is strict: these helpers raise `ValueError` on unknown
input. `Work` and `Signals` keep `country` as a code, and leave a value that is
no country empty. No model checks `language` or `region`. Call these helpers
for those fields.

The embedded ISO data was generated from `pycountry` once at build
time. `pycountry` is **not** a runtime dependency.

---
[← Models reference](models.md) · [Home](index.md) · [Benchmarks →](benchmarks.md)
