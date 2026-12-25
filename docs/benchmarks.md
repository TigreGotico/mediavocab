# Benchmarks
<!-- agent-hint
covers: the measured quality of compare_signals and parse_title
source: benchmarks/match/results.json, benchmarks/titles/results.json
generated: the blocks between `figure:` comments and docs/img/, by scripts/bench_plots.py
verify: python -m pytest -q tests/test_bench_plots.py
see: patterns/matching.md
-->

Two committed sets measure how well mediavocab matches records and reads names. The test
suite fails when the committed results differ from the results of the code.

## Matching records

The match set holds pairs of records from public catalogues. An outside ID, such as an IMDb or
MusicBrainz ID, says for each pair if the two records are one work. The figure shows
`compare_signals` for each medium:

- **Precision**: of the pairs that it matches, the share that are one work.
- **Recall**: of the pairs that are one work, the share that it matches.

The figure leaves out the pairs of one work whose titles share no word of three letters or
more, because no title comparison can match them. Different pairs of that kind stay in, and
they are easy. Some more pairs are written by hand. They have a score of their own and are not
in this figure. A pair in which one record lacks a year or a runtime is easy, and such pairs
are part of the figure. The game pairs hold no different pairs, so they have no precision.
After each medium, the figure gives the number of pairs of one work and the number of different
pairs, as in "(125 / 89)".

<!-- figure: match -->
![compare_signals has its lowest precision on music (0.96); recall goes from 0.79 (anime) to 0.99 (episode) in the media that have different pairs](img/match-by-medium.png)

| Medium | Same pairs | Different pairs | Precision | Recall |
| :--- | ---: | ---: | ---: | ---: |
| anime | 125 | 89 | 1.000 | 0.792 |
| book | 159 | 217 | 1.000 | 0.868 |
| music | 148 | 171 | 0.956 | 0.885 |
| series | 142 | 178 | 0.985 | 0.894 |
| film | 380 | 363 | 0.997 | 0.916 |
| episode | 82 | 124 | 1.000 | 0.988 |
| game | 21 | 0 | none | 1.000 |
<!-- /figure -->

The two film sources both take facts from Wikipedia, so the film recall is higher than on
unrelated catalogues. The number of pairs of each kind is a choice of the set, so these figures
are not the error rate of a catalogue. The [match
set](https://github.com/TigreGotico/mediavocab/blob/dev/benchmarks/match/README.md) gives the
false matches of each kind of pair, and the figures without the easy pairs.

## Reading names

The title set holds names of media as they occur, with the values that a reader finds in the
text. The names come from Wikipedia, MusicBrainz, the Internet Archive and the test data of
guessit and anitopy. One reader made the labels, and a second reader checked a sample. The
figure shows `parse_title` for each kind of name. **F1** is the balance of precision
and recall over all fields. **All fields right** is the share of names with no wrong and no
missed field.

<!-- figure: titles -->
![parse_title has an F1 of 0.95 on the titles without file names, lowest on plain names (0.89); on file names it has 0.25 (anime) and 0.53 (scene)](img/title-score-by-kind.png)

| Kind of name | Names | F1 | All fields right |
| :--- | ---: | ---: | ---: |
| titles without file names | 461 | 0.954 | 0.933 |
| plain | 137 | 0.886 | 0.861 |
| video | 71 | 0.968 | 0.958 |
| japanese | 79 | 0.974 | 0.975 |
| podcast and radio | 74 | 0.975 | 0.960 |
| portuguese | 100 | 0.978 | 0.960 |
| anime (file names) | 71 | 0.255 | 0.014 |
| scene (file names) | 69 | 0.528 | 0.000 |

The anime and scene names are file names, so the first row leaves them out.
Over all 601 names, the same parser has an F1 of 0.752. The difference
from 0.954 comes from the names in the figure, not from the parser.
The title is right in 2 of 71 anime names and 1 of 69 scene names. In the
same names, the source format has an F1 of 0.920 and 0.897.
<!-- /figure -->

The [title set](https://github.com/TigreGotico/mediavocab/blob/dev/benchmarks/titles/README.md)
gives the labelling rules.

---
[← Text utilities](text-utilities.md) · [Home](index.md) · [Match two records →](patterns/matching.md)
