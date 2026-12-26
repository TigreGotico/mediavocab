"""Draw pairs of works that the set does not hold: at least 200 same, 200 not.

python benchmarks/match/fresh.py CACHE_DIR DATA_DIR

Run it once, after the rules under test are written. A rule that is written
after its output was read is not confirmed by it. No id of a drawn record is in
pairs.jsonl or hard.jsonl.
"""
import json
import sys
from pathlib import Path

import build
import hard

SEED = "fresh-2:"
EACH = 260  # more than 200, for the labels that a reading marks as wrong


def main(cache: Path, data: Path):
    for name in ("pairs.jsonl", "hard.jsonl"):
        with (build.HERE / name).open(encoding="utf-8") as lines:
            for row in map(json.loads, lines):
                build.USED |= build.ids(row["a"]) | build.ids(row["b"])
    build.SEED = SEED
    base = build.collect(cache, data)
    hard_rows = [r for r in hard.collect(cache, data, set(base)) if not build.used(r["a"], r["b"])]
    print("drawn from the steps", len(base), "from the hard parts", len(hard_rows))
    drawn = []
    for same in (True, False):
        wanted = [r for r in hard_rows if r["same"] is same]
        # Then one medium and kind after the other, so that a large one cannot fill the sample.
        groups = {}
        for row in build.take([r for r in base.values() if r["same"] is same], len(base),
                              lambda r: (r["a"]["id"], r["b"]["id"])):
            groups.setdefault((row["medium"], row["kind"]), []).append(row)
        turns = [rows[i] for i in range(len(base)) for _, rows in sorted(groups.items()) if i < len(rows)]
        drawn += wanted + turns[:max(0, EACH - len(wanted))]
    build.write(build.HERE / "fresh.jsonl", drawn)


if __name__ == "__main__":
    main(Path(sys.argv[1]), Path(sys.argv[2]))
