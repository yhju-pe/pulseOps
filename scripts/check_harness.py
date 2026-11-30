"""Checks that keep the harness itself consistent.

- required entry files exist, AGENTS.md stays short, CLAUDE.md imports it
- relative Markdown links resolve
- smoke check ids and docs/TEST-PLAN.md list the same ids
- project skills have frontmatter and are listed in AGENTS.md
- no test is skipped, marked fixme or focused
- no .env file is tracked or about to be tracked
"""

import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DOCS = ("PROJECT", "ARCHITECTURE", "CONVENTIONS", "SPRINT", "PROGRESS",
        "DECISIONS", "PV-SPEC", "TEST-PLAN", "LEARNING", "OPEN-SOURCE")
SCRIPTS = ("bootstrap", "doctor", "dev", "verify", "smoke-test")
AGENTS_MAX_LINES = 150
CHECK_ID = re.compile(r"\b(?:EPICS|STATE|ELEC|DATA)-\d{2}\b")
LINK = re.compile(r"\[[^\]]*\]\(([^)\s]+)\)")

SKILL = re.compile(r"\.claude/skills/([a-z-]+)/SKILL\.md")
# Markers that let a test pass without running.
SKIPPED_TEST = re.compile(
    r"\b(?:test|it|describe)(?:\.\w+)*\.(?:skip|skipIf|fixme|fail|only|todo)\b"
    r"|pytest\.(?:mark\.)?(?:skip|skipif|xfail|importorskip)")
TEST_FILE = re.compile(
    r"^(?:tests|backend/tests)/.*\.(?:py|ts|tsx)$|\.(?:test|spec)\.tsx?$")


def read(path: Path) -> str:
    return path.read_text(encoding="utf-8")


def main() -> int:
    problems: list[str] = []
    required = ["AGENTS.md", "CLAUDE.md", "README.md",
                *(f"docs/{name}.md" for name in DOCS),
                *(f"scripts/{name}.ps1" for name in SCRIPTS)]
    # Compare exact file names: Windows would accept the wrong case.
    listed = subprocess.run(
        ["git", "-c", "core.quotepath=off", "ls-files", "--cached", "--others",
         "--exclude-standard"],
        cwd=ROOT, capture_output=True, encoding="utf-8", check=True).stdout.splitlines()
    files = {name for name in listed if (ROOT / name).exists()}
    problems += [f"missing file: {name}" for name in required if name not in files]

    if "AGENTS.md" in files:
        count = len(read(ROOT / "AGENTS.md").splitlines())
        if count > AGENTS_MAX_LINES:
            problems.append(f"AGENTS.md has {count} lines (max {AGENTS_MAX_LINES})")
    if "CLAUDE.md" in files and "@AGENTS.md" not in read(ROOT / "CLAUDE.md"):
        problems.append("CLAUDE.md must import @AGENTS.md")

    for name in sorted(f for f in files if f.endswith(".md")):
        source = ROOT / name
        for link in LINK.findall(read(source)):
            target = link.split("#")[0]
            if not target or "://" in target:
                continue
            resolved = (source.parent / target).resolve()
            if not resolved.is_relative_to(ROOT) or (
                    resolved.is_file()
                    and resolved.relative_to(ROOT).as_posix() not in files
            ) or not resolved.exists():
                problems.append(f"{name}: broken link {link}")

    for name in sorted(files):
        skill = SKILL.fullmatch(name)
        if skill:
            head = read(ROOT / name).split("---")
            if (len(head) < 3 or f"name: {skill[1]}\n" not in head[1]
                    or "description:" not in head[1]):
                problems.append(f"{name}: frontmatter needs name and description")
            if "AGENTS.md" in files and name not in read(ROOT / "AGENTS.md"):
                problems.append(f"{name}: not listed in AGENTS.md")
        if TEST_FILE.search(name):
            if SKIPPED_TEST.search(read(ROOT / name)):
                problems.append(f"{name}: skipped, fixme or focused test marker")

    plan = ROOT / "docs" / "TEST-PLAN.md"
    smoke = ROOT / "tests" / "smoke" / "smoke_test.py"
    if plan.exists() and smoke.exists():
        planned, coded = set(CHECK_ID.findall(read(plan))), set(
            CHECK_ID.findall(read(smoke)))
        # Textual comparison only; the smoke test itself fails on unreported ids.
        problems += [f"{i}: in smoke test but not in TEST-PLAN.md"
                     for i in sorted(coded - planned)]
        problems += [f"{i}: in TEST-PLAN.md but not in smoke test"
                     for i in sorted(planned - coded)]

    problems += [f"secret file would be committed: {name}" for name in sorted(files)
                 if Path(name).name.startswith(".env")
                 and not name.endswith(".example")]

    for problem in problems:
        print(problem)
    print(f"harness check: {len(problems)} problem(s)")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
