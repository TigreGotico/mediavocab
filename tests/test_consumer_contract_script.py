"""``scripts/consumer_contract.py`` names each consumer pin that shuts this checkout out."""
import runpy
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "consumer_contract.py"
pin_status = runpy.run_path(str(SCRIPT))["pin_status"]


@pytest.mark.parametrize("requirement,expected", [
    ("mediavocab>=2.0.0a0", "ok"),
    ("mediavocab>=1.0.0", "ok"),
    ("mediavocab<2.0.0,>=1.3.0a3", "pinned"),
    ("mediavocab<3.0.0,>=1.3.0a2", "pinned"),
    ("mediavocab~=2.0.0", "pinned"),
    ("mediavocab==2.0.1a3", "pinned"),
    ("mediavocab>=2.1.0", "pinned"),
])
def test_pin_status(requirement, expected):
    assert pin_status(requirement, "2.0.1a3") == expected
