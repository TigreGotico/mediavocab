"""What is on disk, and the hashes of the records that each change of identity touches.

``data/stored_0_32`` holds the sidecars that media-archivist 0.32.0a1 wrote.
``data/hashes.jsonl`` holds one record a row with its hashes. A change that
moves a hash rewrites the table, so that its diff names each record that moved:
``PYTHONPATH=. python tests/test_stored_data.py``.
"""
import json
from pathlib import Path

import pytest

from mediavocab import ExternalIds, SignalConflict, Signals, Work, signal_hash
from mediavocab.text import work_hash

DATA = Path(__file__).parent / "data"
TABLE = DATA / "hashes.jsonl"
STORED = sorted((DATA / "stored_0_32").glob("*.json"))


def stored(path):
    """Each model that the file holds, with its name."""
    sidecar = json.loads(path.read_text(encoding="utf-8"))
    for group in ("records", "entries", "entities"):
        for key, record in sidecar.get(group, {}).items():
            for field, model in (("signals", Signals), ("proposed_signals", Signals), ("external_ids", ExternalIds)):
                if record.get(field) is not None:
                    yield f"{path.name}:{key}:{field}", model.model_validate(record[field])
            for conflict in record.get("conflicts", []):
                yield f"{path.name}:{key}:conflict", SignalConflict.model_validate(conflict)


def hashes(row):
    out = {}
    if "work" in row:
        out["work_hash"] = work_hash(Work.model_validate(row["work"]))
    if "signals" in row:
        out["signal_hash"] = signal_hash(Signals.model_validate(row["signals"]))
    return out


def rows():
    return [json.loads(line) for line in TABLE.read_text(encoding="utf-8").splitlines()]


@pytest.mark.parametrize("path", STORED, ids=[p.name for p in STORED])
def test_a_stored_file_of_0_32_loads(path):
    assert list(stored(path))


@pytest.mark.parametrize("row", rows(), ids=[r["case"] for r in rows()])
def test_the_hashes_of_the_table(row):
    assert hashes(row) == {k: row[k] for k in ("work_hash", "signal_hash") if k in row}


if __name__ == "__main__":
    kept = [{k: v for k, v in row.items() if k not in ("work_hash", "signal_hash")} for row in rows()]
    TABLE.write_text("".join(json.dumps({**row, **hashes(row)}, ensure_ascii=False) + "\n" for row in kept),
                     encoding="utf-8")
