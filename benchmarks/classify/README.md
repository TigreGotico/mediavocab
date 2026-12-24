# Video classifiers

`names.jsonl` holds 400 names. `run.py` scores `mediavocab.text.classify_video`
and the keyword backend of `ovos-media-classifier` on them, and writes
`results.json`.

```bash
pip install ovos-media-classifier
python benchmarks/classify/run.py
```

`ovos-media-classifier` is not a dependency of mediavocab. Without it, the
script scores `classify_video` only.

## The two jobs

| | `classify_video` | `ovos-media-classifier` |
| :--- | :--- | :--- |
| Made for | the title of a video or a feed item | a spoken command, such as "play some jazz" |
| Input | title, description, length, live, upcoming, artist and podcast flags, channel tags | command, language, player state, entities of the user |
| Output | media type, content form, genres, programme format, confidence | domain, media type, playback type, structure, genres, control action |
| Vocabularies | English, Danish | 13 languages |
| Model | rules and word lists | word lists (the default). A trained model is an option that the package does not include |

The test gives each classifier the name alone, which is the input that they
share. The other inputs of `classify_video` are empty.

## Names

Each row has a name, a language, a medium, a content form, two flags, a source
and a licence.

- `lang` is the language of the store, directory or channel that the name comes
  from. It is not the language of the name: a German store sells English titles.
- `medium` is what the source says the name is. It is empty for trailers and
  clips.
- `medium_said` is true when the name itself says the medium. When it is false,
  the right answer is "unknown", and each guess is an error.
- `form_said` is true when the name itself says the content form.

A release file name says its medium with a season and episode mark or with the
word "movie". A picture size or a disc source alone does not separate a film
from a series. "feat." marks music.

| Source | Names | Licence or terms |
| :--- | :--- | :--- |
| Wikipedia categories | films, series | CC BY-SA 4.0 |
| [guessit](https://github.com/guessit-io/guessit) test data, through `../titles` | film and episode release names | LGPL-3.0 |
| Internet Archive items, through `../titles` | music videos, trailers | the licence of each item, mostly not stated |
| Apple iTunes Search API | seasons, podcasts, music, audiobooks, games | no licence stated |
| [Radio Browser](https://api.radio-browser.info/) | radio stations | public domain |
| [iptv-org](https://github.com/iptv-org/database) | television channels | Unlicense |
| YouTube channel feeds | trailers, clips | no licence stated, the YouTube terms of service apply |

The `licence` column holds the licence of each row.

## Results

"Precision" is the share of the answers that are right. "Recall" is the share of
the names that say their medium for which the answer is right. "Unknown" is the
share of all 320 names with a medium that get no answer. 200 of them do not say
their medium, so a classifier that always answers "unknown" scores 0.63.

| Classifier | Right | Precision | Recall | Unknown |
| :--- | ---: | ---: | ---: | ---: |
| `classify_video` | 0.17 | 0.17 | 0.46 | 0.00 |
| `classify_video`, confidence 0.65 or more | 0.78 | 0.98 | 0.42 | 0.84 |
| `ovos-media-classifier` 0.2.10a1 | 0.81 | 0.91 | 0.56 | 0.77 |

`classify_video` always gives a media type, or none for a trailer. Its default is
`episodic_series` with confidence 0.3. The second row drops the answers below
0.65, which is what metadatarr does.

| Class (precision / recall) | `classify_video`, 0.65 | `ovos-media-classifier` |
| :--- | :--- | :--- |
| movie (one name says it) | no answer / 0.00 | 0.50 / 1.00 |
| series | 1.00 / 0.80 | 0.50 / 0.04 |
| music | 1.00 / 0.59 | 0.91 / 0.59 |
| radio (see Limits) | no answer / 0.00 | 0.91 / 0.87 |
| podcast | 0.92 / 0.80 | 1.00 / 1.00 |
| TV channel (see Limits) | no answer / 0.00 | 1.00 / 0.70 |
| audiobook | 1.00 / 1.00 | no answer / 0.00 |
| game | no answer / 0.00 | 1.00 / 0.50 |
| trailer | 1.00 / 1.00 | 1.00 / 1.00 |
| clip | no answer / 0.00 | 1.00 / 0.39 |

`results.json` has all the numbers, by class and by language, and ten mistakes of
each classifier.

On one laptop, `classify_video` takes 0.05 ms for a name and
`ovos-media-classifier` takes 11 ms. The import takes 0.27 s and 0.41 s.
`ovos-media-classifier` and its dependencies add 18 MB to an environment that
has mediavocab.

## Limits

- All 40 trailers and all clips are English.
- Each class says its medium in few ways: "Official Video" or "feat." for music,
  "(Unabridged)" for audiobooks, a season mark or a release name for series. A
  recall of 1.00 for audiobooks means that the classifier knows that phrase, not
  the class. The recall of 0.59 for music is one of the two phrases.
- Only one film name says that it is a film.
- `classify_video` reads its radio and television rules only with `is_live=True`,
  which the script does not pass. Its zeros for radio and television come from
  this. The flag gives a part of the label away, so the tables have no run with
  it.
  With it, the answer is `radio` for 21 of the 23 radio names that say it, and
  `tv` for 23 of the 23 television names that say it. It is also `tv`, with
  confidence 0.70, for all 34 radio and television names that do not say it.
- The two flags are set by hand from the name alone, and checked against a word
  pattern. They are a judgement.
- The names test a video title, not a spoken command. The scores say nothing
  about the accuracy of `ovos-media-classifier` on its own job. Its
  `benchmarks/` folder measures that.
- The test does not use a description, a length or a channel. `classify_video`
  can do better with them.
