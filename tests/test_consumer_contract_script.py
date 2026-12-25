"""``scripts/consumer_contract.py``: the pin table, and proof that its tests can fail.

The proof needs the venv that the script makes, and runs the contract tests
once for each change::

    CONTRACT_VENV=build/consumer-venv pytest tests/test_consumer_contract_script.py -s
"""
import os
import re
import runpy
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = runpy.run_path(str(ROOT / "scripts" / "consumer_contract.py"))
pin_status, verdicts = SCRIPT["pin_status"], SCRIPT["verdicts"]

def test_the_comparison_needs_no_packaging_outside_the_venv(tmp_path, monkeypatch):
    """CI runs the script with an interpreter that has no ``packaging``."""
    for name in ("packaging", "packaging.version"):
        monkeypatch.setitem(sys.modules, name, None)
    ran = []

    def fake_run(command, **kwargs):
        ran.append(command)
        return subprocess.CompletedProcess(command, 0, stdout="9.9.9\n")

    monkeypatch.setattr(subprocess, "run", fake_run)
    installed, summary = [], tmp_path / "summary.md"
    monkeypatch.setenv("GITHUB_STEP_SUMMARY", str(summary))
    SCRIPT["compare_with_release"](lambda *args: installed.append(args), Path("venv/bin/python"),
                                   {"test_a": "boom"}, tmp_path, {})
    assert installed == [("--no-deps", "--reinstall-package", "mediavocab", "mediavocab==9.9.9")]
    assert ran[0][0] == "venv/bin/python" and ran[0][2:] == ["--newest", "mediavocab"]
    assert "compared with mediavocab 9.9.9" in summary.read_text()


# change: (files under mediavocab/, pattern, replacement)
CHANGES = {
    "none": ("*.py", "$^", ""),
    "renamed field Release.stream_mode": ("**/*.py", r"\bstream_mode\b", "stream_mode_2"),
    "renamed field Work.external_ids": ("models/work.py", r"\bexternal_ids:", "external_ids_2:"),
    "renamed field Work.tracklist": ("**/*.py", r"\btracklist\b", "tracklist_2"),
    "renamed field Entity.aliases": ("models/entity.py", r"\baliases:", "aliases_2:"),
    "renamed field Entity.org_kind": ("models/entity.py", r"\borg_kind:", "org_kind_2:"),
    "renamed field Appearance.disc": ("models/*.py", r"\bdisc:", "disc_2:"),
    "removed name compare_signals": ("**/*.py", r"\bcompare_signals\b", "compare_signals_2"),
    "changed enum value MediaType.MOVIE": ("taxonomy/media_type.py", 'MOVIE = "movie"', 'MOVIE = "film"'),
    "changed default Release.stream_mode": ("models/work.py", r"= StreamMode\.ON_DEMAND", "= StreamMode.LIVE"),
}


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


def test_a_test_that_fails_on_both_is_not_cleared():
    # tunein is broken by its own release, and the change renames Release.audio_channels.
    name = "test_consumer_conversion_is_valid[tunein]"
    other = "test_consumer_conversion_is_valid[radiosoma]"
    text = verdicts({name: "audio_channels: Extra inputs are not permitted", other: "x", "ok": None},
                    {name: "KeyError: 'stream'", other: None}, "1.0")
    assert f"- {name}: also fails with the release; this change can still be at fault" in text
    assert "this change: `audio_channels: Extra inputs are not permitted`" in text
    assert "release: `KeyError: 'stream'`" in text
    assert f"- {other}: passes with the release" in text
    assert "- ok:" not in text and "not this change" not in text


def test_a_release_that_cannot_collect_the_tests_clears_nothing():
    text = verdicts({"test_a[x]": "boom"}, {"contract.test_consumer_contract": "ImportError"}, "1.0")
    assert "not run with the release" in text and "passes" not in text


@pytest.mark.skipif("CONTRACT_VENV" not in os.environ, reason="needs the consumer venv")
@pytest.mark.parametrize("change", CHANGES)
def test_contract_turns_red(change, tmp_path):
    shutil.copytree(ROOT / "mediavocab", tmp_path / "mediavocab")
    shutil.copytree(ROOT / "tests" / "contract", tmp_path / "contract")
    files, pattern, replacement = CHANGES[change]
    hits = 0
    for file in (tmp_path / "mediavocab").glob(files):
        text, count = re.subn(pattern, replacement, file.read_text(encoding="utf-8"))
        file.write_text(text, encoding="utf-8")
        hits += count
    assert hits or change == "none"
    python = Path(os.environ["CONTRACT_VENV"]).resolve() / "bin" / "python"
    env = {**os.environ, "HOME": str(tmp_path), "CONTRACT_STRICT": "1"}
    env.update({f"XDG_{d}_HOME": str(tmp_path / d.lower())
                for d in ("CONFIG", "DATA", "CACHE", "STATE")})
    run = subprocess.run([str(python), "-m", "pytest", "contract", "-q", "-p", "no:cacheprovider"],
                         cwd=tmp_path, env=env, capture_output=True, text=True, timeout=200)
    print(f"| {change} | {run.stdout.strip().splitlines()[-1]} |")
    assert run.returncode == (0 if change == "none" else 1), run.stdout[-3000:]
