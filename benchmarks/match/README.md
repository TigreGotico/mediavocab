# Match set

`pairs.jsonl` holds pairs of records. The answer of each pair is `same`: the two
records are the same work, or they are not. `results.json` holds the scores of
`compare_signals` on these pairs.

```bash
python benchmarks/match/run.py
```

## A row

| Field | Content |
| :--- | :--- |
| `medium` | `film`, `series`, `anime`, `episode`, `music` or `book` |
| `same` | the answer |
| `kind` | the reason that the pair is in the set |
| `a`, `b` | one record each: `source`, `id`, `licence`, `outside_ids`, `signals` |

`signals` are the fields of `Signals`. A record holds only what its source gives.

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

An ISBN names an edition, so the set does not use it.

## Pairs that the set does not hold

- A value that two Wikidata items hold, or an item that holds two values.
- An IMDb id that two TVmaze shows or two DBpedia films hold.
- Two books with different work ids and an author name in common. Open Library
  holds some works twice.
- Two release groups of one artist and one title with the same type and year.
  They can be a double entry.
- Two recordings of one title by one artist. They can be the same song.
- An episode whose air date differs between the two sources. As a result, the
  year never differs in a positive episode pair.
- A trailer or a cut against its film. No source gives an id for one.

## Positive pairs

The two records of a positive pair come from two sources.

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

`other_title` pairs are easy: the titles differ. `other_season` pairs are two
episodes of one series with the same number in different seasons, and their
titles also differ. All other kinds have the same or nearly the same title.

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
| [TVmaze](https://www.tvmaze.com) | series, anime, episodes | CC BY-SA 4.0 |
| [DBpedia](https://www.dbpedia.org) | films | CC BY-SA 3.0 |

Each record names its licence. The TVmaze and DBpedia records stay under CC BY-SA.
Credit TVmaze and DBpedia when you copy them. The licence of the package does
not cover this folder's data.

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
