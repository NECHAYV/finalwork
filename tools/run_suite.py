"""Run from a regular Windows terminal; token stays in child-process memory only."""

import argparse
import getpass
import hashlib
import json
import os
import platform
import re
import subprocess
import sys
import xml.etree.ElementTree as ET
from datetime import datetime
from importlib.metadata import version
from pathlib import Path


def source_manifest(root: Path) -> dict[str, str]:
    excluded = {"artifacts", "__pycache__", ".pytest_cache", ".ruff_cache", ".git", ".venv"}
    return {
        path.relative_to(root).as_posix(): hashlib.sha256(path.read_bytes()).hexdigest()
        for path in sorted(root.rglob("*"))
        if path.is_file()
        and not excluded.intersection(path.relative_to(root).parts)
        and path.suffix in {".py", ".ini", ".toml", ".txt"}
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--suite", choices=["all", "api", "ui"], default="all")
    parser.add_argument("--headed", action="store_true", help="Show the test browser")
    parser.add_argument("--channel", choices=["chrome", "msedge"])
    args = parser.parse_args()
    root = Path(__file__).resolve().parents[1]
    environment = os.environ.copy()
    environment["PYTHONIOENCODING"] = "utf-8"
    if args.suite in {"api", "all"}:
        token = environment.get("POISKKINO_TOKEN", "").strip()
        while not token or re.fullmatch(r"[A-Za-z0-9_-]{16,256}", token) is None:
            print(
                "Enter the API key VALUE only, without quotes or {{token}}. "
                "Empty input is rejected."
            )
            token = getpass.getpass("PoiskKino API key (hidden; not saved to file): ").strip()
        environment["POISKKINO_TOKEN"] = token
    run = root / "artifacts" / datetime.now().astimezone().strftime("run-%Y%m%d-%H%M%S-%f")
    run.mkdir(parents=True)
    sources_before = source_manifest(root)
    (run / "sources.json").write_text(json.dumps(sources_before, indent=2), encoding="utf-8")
    environment["DIPLOMA_ARTIFACTS_DIR"] = str(run)
    command = [
        sys.executable,
        "-m",
        "pytest",
        "-m",
        args.suite,
        "-v",
        "--tb=short",
        f"--alluredir={run / 'allure-results'}",
        f"--junitxml={run / 'junit.xml'}",
    ]
    if args.headed:
        command.append("--headed")
    if args.channel:
        command.extend(["--channel", args.channel])
    started = datetime.now().astimezone().isoformat()
    process = subprocess.Popen(
        command,
        cwd=root,
        env=environment,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    assert process.stdout is not None
    with (run / "pytest.log").open("w", encoding="utf-8") as log:
        for line in process.stdout:
            log.write(line)
            log.flush()
            # Keep draining pytest even if the terminal cannot render a Unicode character.
            try:
                print(line, end="")
            except UnicodeEncodeError:
                print(line.encode("ascii", errors="replace").decode("ascii"), end="")
    exit_code = process.wait()
    sources_changed = source_manifest(root) != sources_before
    counts = {"tests": 0, "failures": 0, "errors": 0, "skipped": 0}
    cases = []
    junit = run / "junit.xml"
    if junit.exists():
        for suite in ET.parse(junit).getroot().iter("testsuite"):
            for key in counts:
                counts[key] += int(suite.get(key, "0"))
        for case in ET.parse(junit).getroot().iter("testcase"):
            outcome = "passed"
            reason = ""
            for tag in ("failure", "error", "skipped"):
                element = case.find(tag)
                if element is not None:
                    outcome = tag
                    reason = element.get("message", "")
                    break
            cases.append({"name": case.get("name"), "outcome": outcome, "reason": reason})
    passed = counts["tests"] - counts["failures"] - counts["errors"] - counts["skipped"]
    summary = {
        "started": started,
        "finished": datetime.now().astimezone().isoformat(),
        "os": platform.platform(),
        "python": platform.python_version(),
        "versions": {
            name: version(name) for name in ("pytest", "playwright", "requests", "allure-pytest")
        },
        "suite": args.suite,
        "pytest_exit_code": exit_code,
        "sources_changed_during_run": sources_changed,
        "passed": passed,
        **counts,
        "cases": cases,
    }
    (run / "summary.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    details = "\n".join(f"| {case['name']} | {case['outcome']} |" for case in cases)
    (run / "summary.md").write_text(
        f"# Фактический прогон автотестов\n\nНачало: {started}\n\n"
        f"Всего: {counts['tests']}; Passed: {passed}; Failed: {counts['failures']}; "
        f"Errors: {counts['errors']}; Skipped: {counts['skipped']}.\n\n"
        "Skipped/Blocked не означают успешное прохождение. "
        "Причины — в summary.json, pytest.log и Allure.\n\n"
        f"| Тест | Статус |\n|---|---|\n{details}\n",
        encoding="utf-8",
    )
    print(f"\nResults: {run}\nPassed: {passed}, blocked/skipped: {counts['skipped']}")
    # A fully skipped suite must never look like a successful run to the caller.
    return (
        exit_code
        if exit_code
        else (2 if counts["skipped"] or not counts["tests"] or sources_changed else 0)
    )


if __name__ == "__main__":
    raise SystemExit(main())
