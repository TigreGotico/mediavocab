# Title set

`titles.jsonl` holds names of media as they occur, each with the values that a
reader finds in the text. `results.json` holds the scores of `parse_title` on
these names.

```bash
python benchmarks/titles/run.py
```

## Labelling rules

A label says what a reader finds in the text of one name. The reader does not
look up the work. A field that the text does not hold is null, and that is a
label too. When a reader cannot decide a field, the row is not in the set.

| Field | Content |
| :--- | :--- |
| `title` | the name of the work. For an episode, the name of the series or programme |
| `year` | the year of release or of broadcast that the text states |
| `season` | the season number |
| `episode` | the episode number |
| `variant_kind` | `directors`, `extended`, `theatrical`, `remastered`, `colorized`, `upscaled` or `fanedit` |
| `packaging` | `deluxe`, `reissue` (anniversary, Criterion, reissue) or `box_set` |
| `edition` | the words that name the cut or the edition, as written |
| `source_format` | `Blu-ray`, `4K UHD`, `DVD`, `HDTV`, `WEB`, `VHS`, `LaserDisc`, `Cinema`, `CD`, `Vinyl` or `Cassette` |
| `language_hint` | the language of the audio that the text names, as ISO 639-1; `dubbed`, `subbed` or `multi` |
| `aka` | other names of the same work in the text, as a list |

### Title

- Dots and underscores that stand for spaces are spaces. Dots of a name, as in
  "S.W.A.T.", stay.
- A number, a year or a word such as "Part", "Live" or "Trailer" that belongs
  to the name stays. "Blade Runner 2049" and "Kill Bill: Volume 1" are titles.
- A film part ("Part 2") is part of the title, not an episode.
- The episode title, the release group, the picture size, the codecs, the file
  type and the checksum are not part of the title.
- A marker of the upload is not part of the title: "Official Video",
  "Official Trailer", "HD", "Full Movie", "Dublado", a genre, "Complete",
  "New", "Sample".
- A live or remix mark in a bracket or a tail stays in the title, because it
  names another recording.
- The artist of a music name stays in the title, with or without a dash,
  because `title` is the text to search with. A featured artist stays too.
- A second name of the work, such as the original title next to the translated
  one, is `aka`: in brackets, in another script or after a dash. A slash inside
  one script stays in the title.
- A subtitle is part of the name, after a colon or a dash.
- Words in brackets that are no year, language, format, edition, upload mark
  or second name are part of the name, as in "Sweet Dreams (Are Made of This)".
- "(TV)" after the name of an anime marks the series. It is not part of the
  title and it names no source.
- A trailer has the title of its film.

### Numbers

- An absolute episode number of an anime is `episode`, with no `season`.
- "2nd Season" and "S2" are `season` 2. A part of a title such as "2nd GIG" or a
  sequel number stays in the title.
- A bare number that is part of a series name, such as a sequel number, stays
  in the title and is not a season. A number set apart after the name, such as
  `- 07`, is an episode.
- A part of a serial upload is an episode. `S00` is season 0. `E` and digits
  after a series name is an episode, also with four digits. A row where the
  world shows otherwise is not in the set.
- "Part 2" after an episode number belongs to the episode title.
- A range or two episodes in one name: the row is not in the set.
- A broadcast date gives `year`, and no `season` or `episode`.
- A version mark such as "v2" is not a number of the work.

### Source and language

- `BluRay`, `BDRip`, `BRRip` and `BD` are `Blu-ray`. `UHD BluRay` is `4K UHD`.
- `DVDRip`, `DVD-R` and `DVDSCR` are `DVD`. `WEB-DL` and `WEBRip` are `WEB`.
  `HDTV`, `PDTV`, `TVRip`, `DVB` and `TV` are `HDTV`. `CAM` and `HDCAM` are
  `Cinema`. A channel name is not a source.
- `4K UHD` is a source only for a disc or a rip of a disc.
- A source word that is not in this list, such as `DMRip`, gives null.
- With two source words, take the one that says how the file was obtained:
  `WEBRip` before `LDTV`.
- The picture size alone, such as "1080p" or "2160p", names no source.
- A source word that names no source in its place, such as "(TV)" or a
  checksum that starts with "BD", is on a list of exceptions in
  `tests/test_title_set.py`.
- A language code alone, such as "PT-PT", names the language of the audio.
- A name that marks subtitles gives `subbed`, also when it names the audio
  language. In a tag list with no marks, such as `Jpn_Chs_Cht`, the first code
  is the audio, and `Chs` and `Cht` are subtitles.
- A word for dubbed gives `dubbed`, also when the language is named.
- Two or more audio languages give `multi`, and so does `DL` after a language
  (dual language). A name that says both dubbed and subtitled gives `multi`.

### Edition

The words "Edition" and "Version" do not count in a comparison. `Box`,
`Coffret` and `Trilogy` give the packaging `box_set` and are not words of an
edition. "Uncensored", "IMAX" and "Open-Matte" are words of an edition.

## A row

| Field | Content |
| :--- | :--- |
| `raw` | the name |
| `kind` | `scene`, `anime`, `portuguese`, `japanese`, `video`, `podcast_radio` or `plain` |
| `source`, `licence` | where the name comes from: an address, or the identifier of an item of the Internet Archive |
| `title` to `aka` | the labels, one for each field of the result of `parse_title` |

A null label says that the name does not hold the field.

## Scores

For each field, a value of the parser is right or wrong, and a label with no
value of the parser is missed. A value where the label is null is wrong.
`precision` is right over all values of the parser. `recall` is right over all
labels. `exact` is the share of rows with no wrong and no missed field. `aka` counts
as one value: the whole list is right or wrong.

`headline` and `by_field` cover the titles without the file names. The `scene`
and `anime` names are file names, and their score is in `file_names` and
`by_kind`. `all_names` scores every row. The parser is the same in each figure.
It reads titles well and file names badly: the F1 is 0.954 on the 461 names of
`headline`, 0.413 on the 140 names of files, and 0.752 on all 601 names.

`parse_title` reads a title as a person writes it. In a file name, dots, numbers
and hyphens mean other things, and a file parser such as
[guessit](https://github.com/guessit-io/guessit) reads it.

A change to the parser or to the rows changes `results.json`. Before you merge
such a change, merge `dev` into the branch and run `run.py` again. Two changes
that pass alone can fail together.

## Sources

| Source | Licence | Rows |
| :--- | :--- | :--- |
| Test data of [guessit](https://github.com/guessit-io/guessit) | [LGPL-3.0](https://www.gnu.org/licenses/lgpl-3.0.html) | scene names |
| Test data of [anitopy](https://github.com/igorcmoura/anitopy) | [MPL-2.0](https://www.mozilla.org/en-US/MPL/2.0/) | anime names |
| Wikipedia article titles (en, pt, ja) | CC BY-SA 4.0 | names of works and programmes |
| Item names of the Internet Archive | as each row says | names of uploads |
| Release and release group names of [MusicBrainz](https://musicbrainz.org) | CC0 1.0 | names with a live or remix mark, names with words, a tag or a second name in brackets |

The rows of each source keep its licence. A disambiguation in brackets at the
end of a Wikipedia title is not part of the name. The names of guessit that
stand for no real work, such as "Show Name", are not in the set.

## Agreement of two readers

A second reader labelled 60 rows with the names and the rules only. The sample
was drawn with the seed 20261223: 48 rows that hold a language, a source,
another name, an edition or "part", and 12 other rows. The table counts a field
only when a reader has a value, and compares the labels before any change that
followed.

| Field | Equal |
| :--- | ---: |
| `title` | 60 of 60 |
| `year` | 17 of 17 |
| `season` | 10 of 10 |
| `episode` | 18 of 18 |
| `variant_kind` | 2 of 2 |
| `edition` | 2 of 2 |
| `source_format` | 29 of 29 |
| `language_hint` | 19 of 20 |
| `aka` | 3 of 4 |
| All fields | 160 of 162 (99 %) |

58 of the 60 rows were equal in all fields. The rules above settle the two
differences and the doubts of the reader.

An earlier sample agreed on 77 % of the filled fields, because the script that
built the file put some values in the wrong field. A test now finds that error.

## Limits

- One reader made the labels. The second reader checked a sample.
- The plain names of Wikipedia are clean. A score on them says little about
  names with release or upload marks.
- The set has no field for the episode title, the release group or the picture
  size, because the result of `parse_title` has none.
