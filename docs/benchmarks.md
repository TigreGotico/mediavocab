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

The pairs of this figure leave out those whose titles share no word of three letters or more,
because no title comparison can match them. A pair in which one record lacks a year or a
runtime is easy, and such pairs are part of the figure. The game pairs hold no different pairs,
so they have no precision.

<!-- figure: match -->
![compare_signals has a precision of 0.96 or more in each medium that has different pairs; there, recall goes from 0.79 (anime) to 0.99 (episode)](img/match-by-medium.png)

| Medium | Same pairs | Different pairs | Precision | Recall |
| :--- | ---: | ---: | ---: | ---: |
| anime | 125 | 89 | 1.00 | 0.79 |
| book | 159 | 217 | 1.00 | 0.87 |
| music | 148 | 171 | 0.96 | 0.89 |
| series | 142 | 178 | 0.98 | 0.89 |
| film | 380 | 363 | 1.00 | 0.92 |
| episode | 82 | 124 | 1.00 | 0.99 |
| game | 21 | 0 | none | 1.00 |
<!-- /figure -->

The number of pairs of each kind is a choice of the set, so these figures are not the error
rate of a catalogue. The [match set](https://github.com/TigreGotico/mediavocab/blob/dev/benchmarks/match/README.md)
gives the false matches of each kind of pair, and the figures without the easy pairs.

## Reading names

The title set holds names of media as they occur, with the values that a reader finds in the
text. The figure shows `parse_title` for each kind of name. **F1** is the balance of precision
and recall over all fields. **All fields right** is the share of names with no wrong and no
missed field.

<!-- figure: titles -->
![parse_title has an F1 of 0.89 or more on 5 kinds of name, and 0.25 on anime names and 0.53 on scene names](img/title-score-by-kind.png)

| Kind of name | Names | F1 | All fields right |
| :--- | ---: | ---: | ---: |
| anime | 71 | 0.25 | 0.01 |
| scene | 69 | 0.53 | 0.00 |
| plain | 137 | 0.89 | 0.86 |
| video | 71 | 0.97 | 0.96 |
| japanese | 79 | 0.97 | 0.97 |
| podcast and radio | 74 | 0.98 | 0.96 |
| portuguese | 100 | 0.98 | 0.96 |
<!-- /figure -->

The [title set](https://github.com/TigreGotico/mediavocab/blob/dev/benchmarks/titles/README.md)
gives the labelling rules.

---
[← Text utilities](text-utilities.md) · [Home](index.md) · [Match two records →](patterns/matching.md)
