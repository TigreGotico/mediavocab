"""Run tests/contract against this checkout and the consumers published on PyPI.

    python3 scripts/consumer_contract.py [venv]

Needs uv and network access. The consumers are the rows of
``tests/contract/adapters.py`` that have a PyPI name.
"""
import os
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tests"))


def pin_status(requirement: str, version: str) -> str:
    """"pinned" when the requirement has a ceiling or does not accept ``version``."""
    from packaging.requirements import Requirement
    specifier = Requirement(requirement).specifier
    capped = any(s.operator in ("<", "<=", "==", "~=", "===") for s in specifier)
    accepted = specifier.contains(version, prereleases=True)
    return "ok" if accepted and not capped else "pinned"


def report() -> None:
    """Write the consumer table. Runs inside the venv."""
    from importlib.metadata import requires, version

    import mediavocab
    from contract.adapters import CONSUMERS

    if not Path(mediavocab.__file__).is_relative_to(ROOT):
        sys.exit(f"mediavocab is {mediavocab.__file__}, not this checkout")
    checkout = version("mediavocab")
    rows = [f"mediavocab checkout {checkout}", "",
            "| consumer | version | requires | status |", "| --- | --- | --- | --- |"]
    for consumer in CONSUMERS:
        if not consumer.pypi:
            rows.append(f"| {consumer.name} | | | not in this job |")
            continue
        pins = [r for r in requires(consumer.pypi)
                if r.startswith("mediavocab") and "extra ==" not in r]
        for pin in pins:
            status = pin_status(pin, checkout)
            if status == "pinned":
                status = "pinned, installed with an override"
            rows.append(f"| {consumer.pypi} | {version(consumer.pypi)} | `{pin}` | {status} |")
    table = "\n".join(rows) + "\n"
    print(table, flush=True)
    if summary := os.environ.get("GITHUB_STEP_SUMMARY"):
        with open(summary, "a", encoding="utf-8") as out:
            out.write(table)


def main(venv: Path) -> int:
    from contract.adapters import CONSUMERS

    python = venv / "bin" / "python"

    def run(*command, **kwargs):
        return subprocess.run(command, cwd=ROOT, check=True, **kwargs)

    def install(*args):
        run("uv", "pip", "install", "-p", str(python), "--prerelease=allow", *args)

    run("uv", "venv", "--clear", "--python", sys.executable, str(venv))
    install("-e", ".[test]")
    with tempfile.TemporaryDirectory() as scratch:
        # The override lifts every consumer's own mediavocab requirement.
        override = Path(scratch) / "override.txt"
        override.write_text(f"mediavocab @ {ROOT.as_uri()}\n")
        install("--override", str(override),
                *(c.pypi for c in CONSUMERS if c.pypi))
        install("--no-deps", "--reinstall-package", "mediavocab", "-e", ".")
        # Consumers read and write user files: give them an empty home.
        env = {**os.environ, "HOME": scratch, "CONTRACT_STRICT": "1"}
        env.update({f"XDG_{d}_HOME": f"{scratch}/{d.lower()}"
                    for d in ("CONFIG", "DATA", "CACHE", "STATE")})
        run(str(python), __file__, "--report", env=env)
        return subprocess.run([str(python), "-m", "pytest", "tests/contract", "-rf"],
                              cwd=ROOT, env=env).returncode


if __name__ == "__main__":
    if sys.argv[1:] == ["--report"]:
        report()
    else:
        sys.exit(main(Path(sys.argv[1] if sys.argv[1:] else ROOT / "build/consumer-venv").resolve()))
