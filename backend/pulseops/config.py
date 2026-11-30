"""Monitoring target definitions.

The PoC reads targets from a JSON file. SQLite replaces this in the DB step.
"""

import json
import re
from dataclasses import dataclass
from pathlib import Path

# The id becomes part of a PV name, so the character set is restricted.
ID_PATTERN = re.compile(r"[A-Za-z0-9_-]{1,20}")


@dataclass(frozen=True)
class Target:
    id: str
    name: str
    kind: str  # "http" | "tcp"
    url: str = ""  # http only
    host: str = ""  # tcp only
    port: int = 0  # tcp only
    interval_s: float = 5.0
    timeout_s: float = 3.0
    degraded_ms: float = 1000.0
    failure_threshold: int = 3

    def __post_init__(self) -> None:
        if not ID_PATTERN.fullmatch(self.id):
            raise ValueError(f"invalid target id: {self.id!r}")
        if self.kind == "http":
            if not self.url.startswith(("http://", "https://")):
                raise ValueError(f"{self.id}: url must start with http:// or https://")
        elif self.kind == "tcp":
            if not self.host or not 0 < self.port < 65536:
                raise ValueError(f"{self.id}: tcp target needs host and port")
        else:
            raise ValueError(f"{self.id}: unknown kind {self.kind!r}")
        if self.interval_s <= 0 or self.timeout_s <= 0 or self.degraded_ms <= 0:
            raise ValueError(
                f"{self.id}: interval, timeout and threshold must be positive")
        if self.failure_threshold < 1:
            raise ValueError(f"{self.id}: failure_threshold must be >= 1")


def load_targets(path: Path) -> list[Target]:
    raw = json.loads(path.read_text(encoding="utf-8"))
    targets = [Target(**item) for item in raw]
    ids = [t.id for t in targets]
    if len(ids) != len(set(ids)):
        raise ValueError("target ids must be unique")
    return targets
