# Match set

`pairs.jsonl`, `hard.jsonl`, `hand.jsonl` and `aka.jsonl` hold pairs of records. The answer of each pair is `same`: the two
records are the same work, or they are not. `results.json` holds the scores of
`compare_signals` on these pairs.

```bash
PYTHONPATH=. python benchmarks/match/run.py
```

The script measures the mediavocab that Python imports, and prints its path.

| Line in `results.json` | Precision | Recall | F1 |
| :--- | ---: | ---: | ---: |
| `headline` | 0.991 | 0.894 | 0.940 |
| `headline_without_one_side_lacks` | 0.980 | 0.812 | 0.888 |
| `headline_without_hard` | 0.989 | 0.884 | 0.934 |
| `headline_without_hard_or_one_side_lacks` | 0.973 | 0.764 | 0.856 |

The `without_hard` lines score `pairs.jsonl` alone. A `one_side_lacks` pair is easy,
because a field that is absent on one side cannot disagree.

Judge a rule by `false_matches` in `results.json`: for each medium and kind, the
negative pairs that `compare_signals` takes as one work. The number of pairs of a
kind is a choice of the builder, so a precision over the whole set depends on it.
The book precision is not a figure for books in general.

## A row

| Field | Content |
| :--- | :--- |
| `medium` | `film`, `series`, `anime`, `episode`, `music`, `book` or `game` |
| `same` | the answer |
| `kind` | the reason that the pair is in the set |
| `a`, `b` | one record each: `source`, `id`, `licence`, `outside_ids`, `signals` |

`signals` are the fields of `Signals`. A record holds only what its source gives.

| Source | Fields that a record cannot have, or that the builder does not ask for |
| :--- | :--- |
| Wikidata | artist of a series or an episode: the builder does not ask for it |
| TVmaze | artist; an episode also has no country and no language |
| MusicBrainz | country and language; a release group has no runtime |
| Open Library | runtime, country and language |
| DBpedia | country and language |

A field is absent too when the source has no value, or more than one value.

## Which id decides

Only an outside id decides `same`. The title, the code of mediavocab and the
opinion of a person do not decide it.

| Medium | Level of a work | Id |
| :--- | :--- | :--- |
| film | the film | IMDb title |
| series, anime | the whole series | IMDb title |
| episode | one episode | series, season and episode number, with the same air date |
| music, album | all editions in one release group | MusicBrainz release group |
| music, track | one recording | MusicBrainz recording |
| book | the work, not an edition | Open Library work |
| game | the game | Wikidata item, which DBpedia names with `owl:sameAs` |

An ISBN names an edition, so the set does not use it.

## Pairs that the set does not hold

- A value that two Wikidata items hold, or an item that holds two of the values
  that the builder asks for. An item can hold a second id that the builder does
  not ask for. Such an item stays, with the id that it was asked by.
- An IMDb id that two TVmaze shows or two DBpedia films hold.
- A Wikidata item whose class (P31) does not fit the medium of the record. A
  `cut` pair is exempt: a version of a film has its own classes.
- An episode of two parts that aired on one date, when the two sources give it
  different part numbers.
- A second comparison of the same two works, whichever side stands first.
- In `pairs.jsonl`, two books, unless each has one author, the authors share no
  name, both have a year and the years differ, and both ids are work ids. Open
  Library holds many works twice.
- A MusicBrainz remix group in a positive pair.
- A negative pair that a person read and found to be one work. `ONE_WORK` in
  `build.py` lists it.
- Two release groups of one artist and one title with the same type and year.
  They can be a double entry.
- Two recordings of one title by one artist. They can be the same song.
- An episode whose air date differs between the two sources. As a result, the
  year never differs in a positive episode pair.
- A trailer against its film. No source gives an id for one.

## Positive pairs

The two records of a positive pair come from two sources. The kinds below are
those of `pairs.jsonl`. `hard.jsonl` has its own positive kinds.

| `kind` | Meaning |
| :--- | :--- |
| `same_title` | equal titles, and no other difference below |
| `one_side_lacks` | equal titles; one side has no year or no runtime |
| `year_off_by_one`, `year_differs_more` | equal titles, different years |
| `runtime_differs` | equal titles, runtimes more than one minute apart |
| `subtitle_or_article` | only a subtitle, an article, a bracket or a sequel number differs |
| `title_variant` | the titles differ in more, but share a word |
| `other_language` | film only: the DBpedia label is not the English one |
| `different_title` | no word of three letters or more is in both titles |

A `different_title` pair is a true positive that no title comparison can find.
The `headline` scores leave these pairs out. The `all_pairs` scores keep them.
The `by_kind` part of `results.json` gives the size and the share of each kind.
Read it with the headline: `one_side_lacks` is the largest kind, and it is easy.

The builder trims a trailing bracket from a DBpedia label and director name,
for example `(1984 film)`. The bracket is a page name of Wikipedia.

## Negative pairs

Each `same_title_other_author` and `cut_title` book negative has one author and a
year on both sides, and the names of the two authors never overlap. So the artist
always disagrees there, and the titles of the `other_title` pairs disagree. These
kinds cannot show a false match on a book. `same_author_other_volume` below can.

`other_title` pairs are easy: the titles differ. `other_season` pairs are two
episodes of one series with the same number in different seasons, and their
titles also differ. `cut_title` pairs are two works whose titles differ only
after a word that ends in `ft` or `feat`, such as `Left` or `Soft`: a pattern
for featured artists must not cut there. All other kinds have the same or nearly
the same title.

## Hard pairs

`hard.jsonl` holds these. `hard.py` chooses them from titles, names and ids. It
does not ask mediavocab. `run.py` scores them with `pairs.jsonl`.

```bash
python benchmarks/match/hard.py CACHE_DIR DATA_DIR
```

| `kind` | `same` | The two records | From |
| :--- | :--- | :--- | :--- |
| `same_author_other_volume` | no | one author, two volume or year numbers | Open Library |
| `name_inside_name` | no | one title; one artist name is a whole run of words in the other | MusicBrainz |
| `spin_off` | no | "X" and "X: Y" | TVmaze, Wikidata |
| `remake_near_runtime` | no | a film and its remake, runtimes within 10 % | Wikidata |
| `cut` | no | a film and a version of it that has its own IMDb id | Wikidata |
| `two_parts` | no | two parts of one story | TVmaze |
| `volume_spelling` | yes | one book; its volume number is written in two ways | Wikidata, Open Library |
| `number_spelling` | yes | one sequel or other number: Roman, Arabic, a word, "Pt." | Wikidata and TVmaze, DBpedia or Open Library |
| `digits_and_signs` | yes | other signs or spaces beside a figure | the same |
| `and_sign` | yes | "&" and "and" | the same |
| `article_position` | yes | "The" in front, or behind a comma | the same |
| `accent` | yes | a letter with and without its accent | the same |
| `apostrophe` | yes | another apostrophe, or none | the same |
| `packaging_word` | yes | one side has "(Deluxe Edition)", "A Novel" or alike | MusicBrainz; Wikidata and Open Library |

A record keeps only the fields that its source gives, so a side lacks a field
only when the source has none or more than one value. 8 of the 61 remakes lack a
runtime on one side. A comparison that `pairs.jsonl` already holds is not in
`hard.jsonl`. When a service refuses a search, the script stops and does not store
that part.

A version that Wikidata classes as a series has the medium `episodic_series`.
`NOT_A_CUT` in `hard.py` lists links of Wikidata that are left out, because no
source shows one film in two cuts.

`volume_spelling` shows what a rule on volume numbers costs. It takes a Wikidata
item of a series with an Open Library work id, where the two titles give one
number in two forms, for example "Volume 1" and "Vol. 1". It takes at most four
books of one series, chosen by the seed. Most are manga volumes, and most
differ only as "Volume N" and "Vol. N". It can show a loss for 2 of its 12
pairs only, because `compare_signals` does not join the others.

Some true pairs cannot show a loss by a title rule, because their titles agree
and another field conflicts: Nō Otoko, The Naïve and Sentimental Lover, The
Citadel of Chaos, The Island of Sheep and The Last Book in the Universe (year),
A Woman Named Jackie (the author written in two ways) and four Fullmetal
Alchemist volumes (the author in two scripts).

`common.py` chooses the other positive kinds. Both titles are as their source
writes them, and an id of a source joins them. It takes at most four pairs of one
series or one artist. A `packaging_word` pair of music is a release against its
release group. It is not a remaster or a live album.

The sources give fewer pairs than wanted for some kinds:

- `name_inside_name`: 6 music pairs, from 18 answered searches, one for each of
  18 artist names, because two such artists rarely give one title. No book pairs: in Open Library,
  two works of one title under such names are nearly always one book of one person
  ("Miller" and "I. J. Miller"), so no id proves that they differ.
- `cut`: only the films that Wikidata links as a version with its own IMDb id.
- `number_spelling`: the sources rarely write one number in two ways, and about half
  of the pairs are games.
- `packaging_word`: few books carry such a word in an Open Library title and also
  have a Wikidata item.
- `article_position`: the 7 candidates, all books.
- "Selected Poems" and alike, two works by one author: the local Open Library
  files give none, so the set does not hold the kind.

## Hand-written pairs

`hand.jsonl` holds titles that no source of the set has. A person wrote them, and
their ids mean nothing outside the file. `run.py` scores them on their own, in
the `hand` part of `results.json`. No other part counts them.

| `kind` | `same` | The two titles |
| :--- | :--- | :--- |
| `ft_length` | no | two works with one length in feet, such as "DIY 8 ft Fence" and "DIY 8 ft Table" |
| `ft_credit` | yes | a title with and without its "ft." credit |
| `volume_mark` | no | two volume numbers in brackets, or after a hyphen with a leading zero |
| `volume_form` | yes | one volume number in brackets or with a leading zero, and in plain form |
| `artist_form` | yes | two usual forms of one artist name, such as "P!nk" and "Pink" |
| `other_artist` | no | two artists with names that look alike, such as "May-a" and "Maya", and "Various Artists" against a name |

## Pairs that turn on an other title

The pairs above hold no `aka`. `aka.jsonl` holds 199 pairs that do, from
[Wikidata](https://www.wikidata.org) (CC0 1.0): the films of each film series,
with their English labels and other names. A film is an item whose class at
Wikidata is "film" or a subclass of it, and not "film series". `run.py` scores them on their own,
in the `aka` part of `results.json`. No other part counts them.

| `kind` | `same` | Pairs | Matched | The two records |
| :--- | :--- | ---: | ---: | :--- |
| `only_the_other_title` | yes | 150 | 150 | one film under an other name, and under its label with its other names |
| `shared_other_title` | no | 16 | 4 | two films that share a name, with main titles that differ |
| `series_name` | no | 33 | 31 | a record of a whole series, and a film that lists the name of the series |

```bash
PYTHONPATH=. python benchmarks/match/aka.py             # one query to query.wikidata.org
PYTHONPATH=. python benchmarks/match/aka.py answer.json # or a saved answer, with no request
```

Each true pair was chosen so that `compare_signals` does not join it when `aka`
is taken away from both records. Thus the recall of `compare_signals` on this
part without `aka` was 0 at the draw, and the recall with `aka` shows what the
other names add. `signal_hash_equal` and `match_key_equal` of the true pairs are
0 by the same choice. `match_quality`, the score, still gives 6 of the 150 true
pairs 0.9 or more with no `aka`, and 66 of them 0.6 or more.

Of 902 candidate pairs, `aka.py` drops 272 whose two titles differ only in
accents, signs, articles or the spelling of a numeral. Its own rule finds
these. It drops 62 more that `compare_signals` joins with no `aka`. That is a
function under test, so the choice depends on the rules of the version that drew
the set. 568 pairs are left, and `aka.py` draws 150 of them. It writes these
counts to `aka_counts.json`.

Read the figures with these limits:

- The name of the first record of a true pair is one of the other names of the
  second record. Both come from one item. Thus the recall shows that the rules
  read the name, not how often two sources share one.
- `aka.py` dropped 100 pairs of two films that can be one film: the main titles
  differ in signs only, or one is the other behind a name and a colon. Some of
  them are probably two films, and the rules could join them. Thus the drop
  makes the precision look better. No reader checked the other pairs.
- The precision depends on the choice of 150 true pairs. With more true pairs
  and the same false pairs it is higher.
- A record of a series has `medium: "movie"` and no year. It looks like a
  record of a film with no year.
- `aka.py` takes the earliest year of an item with several years. The other
  builders leave such a field absent.
- Two of the four wrong joins of `shared_other_title` come from what looks like
  a wrong other name in Wikidata: "My Super Psycho Sweet 16" lists the name of
  its part 2, and "Garage Sale Mystery: Picture a Murder" lists the name of
  "The Beach Murder".
- Many series carry the name of their first film. A record of such a series and
  that film count as two works here.
- `aka.py` leaves out newsreel issues with a placeholder for a number, "No. 001"
  included.
- Some names at the source are odd, for true pairs too. No reader checked them
  all.

## A fresh sample

`fresh.jsonl` holds 520 pairs, 260 same and 260 not, that `fresh.py` drew after
the rules were frozen. No id of its records is in `pairs.jsonl` or `hard.jsonl`.
A rule that is written after the publication of this sample is not confirmed by
it.

The sample has the kinds and the builder of the match set, so it tests the rules
on other works, not on other kinds of difference. The mix is a choice, so the
precision is not that of a catalogue.

`fresh.py` had the seed `fresh-1:` before this sample, and it was not run with
that seed. The seed changed to `fresh-2:` together with the number of pairs and
the exclusion of each single id.

| Rules | `aka` | Precision | Recall | F1 |
| :--- | :--- | ---: | ---: | ---: |
| first result, `e6d9ff0f` | yes | 0.962 (0.927 to 0.981) | 0.883 (0.835 to 0.918) | 0.921 (0.893 to 0.945) |
| first result, `e6d9ff0f` | no | 0.968 (0.932 to 0.985) | 0.784 (0.726 to 0.832) | 0.866 (0.829 to 0.900) |
| narrowed rules, `148e52dc` | yes | 0.962 (0.926 to 0.980) | 0.866 (0.816 to 0.904) | 0.911 (0.882 to 0.937) |
| narrowed rules, `148e52dc` | no | 0.967 (0.930 to 0.985) | 0.766 (0.708 to 0.816) | 0.855 (0.815 to 0.891) |
| `dev`, `6b116559` | yes | 0.971 (0.938 to 0.987) | 0.866 (0.816 to 0.904) | 0.915 (0.887 to 0.940) |
| `dev`, `6b116559` | no | 0.967 (0.930 to 0.985) | 0.766 (0.708 to 0.816) | 0.855 (0.815 to 0.891) |

The figures are for the headline pairs (no `different_title`), without the wrong
and the doubtful labels, with the 95 % intervals. 22 of the 1018 records are in
more than one pair (41 of the 520 pairs), so the true intervals are a little
wider.

In rows 127, 163 and 173 the two books have the same title and author. The number
that makes them two volumes stands in the Open Library subtitle, which the record
does not hold, so no title rule can keep them apart. They are 3 of the 6 false
matches on `dev`. In row 127 the two years are equal too.

Read the three results in this order:

- The first result is the measurement. The rules were frozen at `e6d9ff0f` before
  the sample was drawn.
- The rules were narrowed once after the first score, at `148e52dc`: the subtitle
  rule holds for books only. The reason came from outside the sample: "Song" and
  "Song - Karaoke Version", or "Requiem" and "Requiem: Lacrimosa", are two pieces
  of music. Four music pairs of the sample are no longer joined.
- On `dev` at `6b116559`, an `aka` needs the main title of one side. Two false
  matches of the sample are gone. Issue
  [#85](https://github.com/TigreGotico/mediavocab/issues/85) reported their class
  from this sample, so this gain in precision is not confirmed.

### Labels

`build.py` gives each label from the outside ids. One reader, an AI model, then
read all the pairs before the first score, in two passes: the titles, years and
artists of each pair, and then the source records of the unclear pairs.
`fresh_labels.tsv` holds the result, with a reason for each row: 2 labels are
wrong and 3 are doubtful. No second reader checked them. The labels and marks
were committed in `007c5862` and the first figures in `03e6874b`, both in pull
request [#109](https://github.com/TigreGotico/mediavocab/pull/109). Neither file
changed after that.

### Other titles

`fresh_titles.json` holds the other titles that `aka` takes: the labels, other
names and title statements of Wikidata, the labels of DBpedia, the other show
names of TVmaze, the work and edition titles of Open Library, and the aliases of
MusicBrainz. Each title has the licence of its source. The titles were asked for
only where a pair had no conflict other than title or artist at `e6d9ff0f`. So
four music pairs that the later rules keep apart have none, and the recall with
`aka` of those rules can be low by these four pairs.

### Files

`fresh_score.py` scores the mediavocab that Python imports, and sends no request:

```bash
PYTHONPATH=. python benchmarks/match/fresh_score.py fresh_results_<commit>.json
```

Each `fresh_results_<commit>.json` also has the figures with the doubtful labels,
and without the `one_side_lacks` pairs. `fresh_compare_<commit>.txt` has the
figures for each medium at the two frozen commits. `fresh.py` draws a sample
again. It sends requests to the sources.

## How far to trust the film pairs

DBpedia and Wikidata are not independent: the two take facts from Wikipedia.
A film pair can agree because both copied one page, so its recall is higher than
the recall on two records from unrelated catalogues. The series, anime, episode,
music and book pairs compare catalogues that have their own editors, but
Wikidata also imports from them.

## Sources and licences

| Source | Used for | Licence |
| :--- | :--- | :--- |
| [Wikidata](https://www.wikidata.org) | all media | CC0 1.0 |
| [MusicBrainz](https://musicbrainz.org) core data | music | CC0 1.0 |
| [Open Library](https://openlibrary.org) | books | Open Library asserts no new rights on its records |
| [TVmaze](https://www.tvmaze.com) | series, anime, episodes | [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/) |
| [DBpedia](https://www.dbpedia.org) | films, games | [CC BY-SA 3.0](https://creativecommons.org/licenses/by-sa/3.0/) |

Each record names its licence. The TVmaze and DBpedia records stay under CC BY-SA.
Credit TVmaze and DBpedia when you copy them. The licence of the package does
not cover this folder's data. Changes: fields were selected, and a trailing
bracket of a DBpedia label or director name was removed.

The `licence` of an Open Library record reads `Open Library`. That is the name of
the source, not of a licence. Its terms are on the
[licensing page of Open Library](https://openlibrary.org/developers/licensing).

## Build it again

```bash
python benchmarks/match/build.py CACHE_DIR DATA_DIR
```

`DATA_DIR` holds the Parquet files of the Hugging Face datasets
`LeData/media-metadata-tvmaze-shows` and `LeData/media-metadata-openlibrary-books`,
named `tvmaze-shows-<file>` and `openlibrary-books-<file>`. The other records come
from the public services of the sources. The script needs `pyarrow` and
`requests`. It keeps each answer in `CACHE_DIR`. The sources change, so a build
with an empty cache gives other pairs. Commit the new `results.json` with a new
`pairs.jsonl`.
