"""Compare the installed packages with the pinned requirement files."""

import sys
from importlib.metadata import PackageNotFoundError, version
from pathlib import Path

BACKEND = Path(__file__).resolve().parents[1] / "backend"


def pinned() -> dict[str, str]:
    pins = {}
    for name in ("requirements.txt", "requirements-dev.txt"):
        for line in (BACKEND / name).read_text(encoding="utf-8").splitlines():
            if "==" in line and not line.startswith("#"):
                package, wanted = line.split("==")
                pins[package.strip()] = wanted.strip()
    return pins


def main() -> int:
    problems = []
    for package, wanted in pinned().items():
        try:
            found = version(package)
        except PackageNotFoundError:
            problems.append(f"{package} missing (want {wanted})")
            continue
        if found != wanted:
            problems.append(f"{package} {found} (want {wanted})")
    print("; ".join(problems) if problems else f"{len(pinned())} pinned packages match")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
