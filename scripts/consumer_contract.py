"""Run tests/contract against this checkout and the consumers published on PyPI.

    python3 scripts/consumer_contract.py [venv]

Needs uv and network access. The consumers are the rows of
``tests/contract/adapters.py`` that have a PyPI name.
"""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import urllib.request
import xml.etree.ElementTree as ET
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


def newest(distribution: str) -> str:
    """The newest release on PyPI that is not yanked, prereleases included."""
    from packaging.version import Version
    url = f"https://pypi.org/pypi/{distribution}/json"
    with urllib.request.urlopen(url, timeout=60) as response:
        releases = json.load(response)["releases"]
    return str(max(Version(v) for v, files in releases.items()
                   if any(not f["yanked"] for f in files)))


def failed_tests(junit: Path) -> set:
    """The names of the tests that a junit report gives as failed."""
    return {case.get("name") for case in ET.parse(junit).iter("testcase")
            if case.find("failure") is not None or case.find("error") is not None}


def summarise(text: str) -> None:
    print(text, flush=True)
    if summary := os.environ.get("GITHUB_STEP_SUMMARY"):
        with open(summary, "a", encoding="utf-8") as out:
            out.write(text + "\n")


def report() -> None:
    """Write the consumer table. Runs inside the venv."""
    from importlib.metadata import requires, version
    from packaging.version import Version

    import mediavocab
    from contract.adapters import CONSUMERS

    # The venv can lie inside the checkout, so compare the package folder itself.
    if Path(mediavocab.__file__).resolve().parent != ROOT / "mediavocab":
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
        installed, latest = version(consumer.pypi), newest(consumer.pypi)
        if Version(installed) != Version(latest):
            installed += f" (not the newest: {latest})"
        for pin in pins:
            status = pin_status(pin, checkout)
            if status == "pinned":
                status = "pinned, installed with an override"
            rows.append(f"| {consumer.pypi} | {installed} | `{pin}` | {status} |")
    summarise("\n".join(rows) + "\n")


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
        head = Path(scratch) / "head.xml"
        code = subprocess.run([str(python), "-m", "pytest", "tests/contract", "-rf",
                               f"--junitxml={head}"], cwd=ROOT, env=env).returncode
        if code and head.exists() and (failed := failed_tests(head)):
            compare_with_release(install, python, failed, Path(scratch), env)
        return code


def compare_with_release(install, python: Path, failed: set, scratch: Path, env: dict) -> None:
    """Run the failed tests with the released mediavocab and say which fail there too."""
    released = newest("mediavocab")
    install("--no-deps", "--reinstall-package", "mediavocab", f"mediavocab=={released}")
    # A copy, so that the checkout is not on sys.path.
    shutil.copytree(ROOT / "tests" / "contract", scratch / "release" / "contract")
    junit = scratch / "release.xml"
    names = [name.partition("[")[2].rstrip("]") for name in failed]
    subprocess.run([str(python), "-m", "pytest", "contract", "-q", f"--junitxml={junit}",
                    "-k", " or ".join(sorted(set(names)))], cwd=scratch / "release", env=env)
    also = failed & failed_tests(junit)
    summarise(f"\nFailed tests, compared with mediavocab {released}:\n")
    for name in sorted(failed):
        verdict = ("also fails with the release: not this change" if name in also
                   else "passes with the release")
        summarise(f"- {name}: {verdict}")


if __name__ == "__main__":
    if sys.argv[1:] == ["--report"]:
        report()
    else:
        sys.exit(main(Path(sys.argv[1] if sys.argv[1:] else ROOT / "build/consumer-venv").resolve()))
