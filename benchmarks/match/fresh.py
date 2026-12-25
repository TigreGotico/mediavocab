"""Draw 200 pairs of works that pairs.jsonl does not hold: 100 same, 100 not.

python benchmarks/match/fresh.py CACHE_DIR DATA_DIR

Run it once, after the rules under test are written. A rule that is written
after its output was read is not confirmed by it.
"""
import json
import sys
from pathlib import Path

import build
import hard

SEED = "fresh-1:"
EACH = 100


def main(cache: Path, data: Path):
    used = set()
    for name in ("pairs.jsonl", "hard.jsonl"):
        with (build.HERE / name).open(encoding="utf-8") as lines:
            used |= {json.dumps(row[s]["outside_ids"], sort_keys=True)
                     for row in map(json.loads, lines) for s in "ab"}
    build.SEED = SEED
    base = build.collect(cache, data)
    rows = list(base.values()) + hard.collect(cache, data, set(base))
    new = [row for row in rows if not used & {json.dumps(row[s]["outside_ids"], sort_keys=True) for s in "ab"}]
    drawn = []
    for same in (True, False):
        # One medium after the other, so that a large one cannot fill the sample.
        media = {}
        for row in build.take([r for r in new if r["same"] is same], len(new),
                              lambda r: (r["a"]["id"], r["b"]["id"])):
            media.setdefault(row["medium"], []).append(row)
        turns = [row for i in range(len(new)) for _, rows in sorted(media.items()) for row in rows[i:i + 1]]
        drawn += turns[:EACH]
    build.write(build.HERE / "fresh.jsonl", drawn)


if __name__ == "__main__":
    main(Path(sys.argv[1]), Path(sys.argv[2]))
