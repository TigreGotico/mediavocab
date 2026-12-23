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

- Dots and underscores that stand for spaces are spaces.
- A number, a year or a word such as "Part", "Live" or "Trailer" that belongs
  to the name stays. "Blade Runner 2049" and "Kill Bill: Volume 1" are titles.
- A film part ("Part 2") is part of the title, not an episode.
- The episode title, the release group, the picture size, the codecs, the file
  type and the checksum are not part of the title.
- A marker of the upload is not part of the title: "Official Video",
  "Official Trailer", "HD", "Full Movie", "Dublado".
- A music name "Artist - Song" stays whole, because the result has no field for
  the artist. A featured artist stays in it.
- A trailer has the title of its film.

### Numbers

- An absolute episode number of an anime is `episode`, with no `season`.
- "2nd Season" and "S2" are `season` 2. A part of a title such as "2nd GIG" or a
  sequel number stays in the title.
- A bare number that is part of a series name, such as a sequel number, stays
  in the title and is not a season. A number set apart after the name, such as
  `- 07`, is an episode.
- A part of a serial upload is an episode. `S00` is season 0. One `E` with four
  digits is one episode.
- A range or two episodes in one name: the row is not in the set.
- A broadcast date gives `year`, and no `season` or `episode`.
- A version mark such as "v2" is not a number of the work.

### Source and language

- `BluRay`, `BDRip`, `BRRip` and `BD` are `Blu-ray`. `UHD BluRay` is `4K UHD`.
- `DVDRip`, `DVD-R` and `DVDSCR` are `DVD`. `WEB-DL` and `WEBRip` are `WEB`.
  `HDTV`, `PDTV`, `TVRip`, `DVB` and `TV` are `HDTV`. `CAM` and `HDCAM` are
  `Cinema`. A channel name is not a source.
- `4K UHD` is a source only for a disc or a rip of a disc.
- With two source words, take the one that says how the file was obtained:
  `WEBRip` before `LDTV`.
- The picture size alone, such as "1080p" or "2160p", names no source.
- A name that marks subtitles gives `subbed`, also when it names the audio
  language. In a tag list with no marks, such as `Jpn_Chs_Cht`, the first code
  is the audio, and `Chs` and `Cht` are subtitles.
- A word for dubbed gives `dubbed`, also when the language is named.
- Two or more audio languages, with no subtitles, give `multi`.

### Edition

The words "Edition" and "Version" do not count in a comparison. `Box`,
`Coffret` and `Trilogy` give the packaging `box_set` and are not words of an
edition.

## A row

| Field | Content |
| :--- | :--- |
| `raw` | the name |
| `kind` | `scene`, `anime`, `portuguese`, `japanese`, `video`, `podcast_radio` or `plain` |
| `source`, `licence` | where the name comes from |
| `title` to `aka` | the labels, one for each field of the result of `parse_title` |

A null label says that the name does not hold the field.

## Scores

For each field, a value of the parser is right or wrong, and a label with no
value of the parser is missed. A value where the label is null is wrong.
`precision` is right over all values of the parser. `recall` is right over all
labels. `exact` is the share of rows with no wrong and no missed field.

## Sources

| Source | Licence | Rows |
| :--- | :--- | :--- |
| Test data of [guessit](https://github.com/guessit-io/guessit) | LGPL-3.0 | scene names |
| Test data of [anitopy](https://github.com/igorcmoura/anitopy) | MPL-2.0 | anime names |
| Wikipedia article titles (en, pt, ja) | CC BY-SA 4.0 | names of works and programmes |
| Item names of the Internet Archive | as each row says | names of uploads |

The rows of each source keep its licence. A disambiguation in brackets at the
end of a Wikipedia title is not part of the name. The names of guessit that
stand for no real work, such as "Show Name", are not in the set.

## Agreement of two readers

A second reader labels rows with the names and the rules only. A first sample
of 60 rows agreed on 77 % of the filled fields, because the script that built
the file put some values in the wrong field. The labels and the test of this
folder hold the repair.

## Limits

- One reader made the labels. The second reader checked a sample.
- The plain names of Wikipedia are clean. A score on them says little about
  names with release or upload marks.
- The set has no field for the episode title, the release group or the picture
  size, because the result of `parse_title` has none.
