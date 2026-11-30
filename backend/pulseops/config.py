"""Monitoring target definition and validation.

This is the authoritative check: targets arrive from the UI (through the Electron
main process), from a JSON file and from the database.
"""

import json
import re
from dataclasses import asdict, dataclass
from pathlib import Path
from urllib.parse import urlsplit

# The id becomes part of a PV name, so the character set is restricted.
ID_PATTERN = re.compile(r"[A-Za-z0-9_-]{1,20}")
NAME_MAX = 60
URL_MAX = 500
MAX_TARGETS = 50

# JSON key used by the UI -> dataclass field
PARAM_FIELDS = {
    "name": "name", "kind": "kind", "url": "url", "host": "host", "port": "port",
    "intervalS": "interval_s", "timeoutS": "timeout_s", "degradedMs": "degraded_ms",
    "failureThreshold": "failure_threshold",
}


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
        if not isinstance(self.id, str) or not ID_PATTERN.fullmatch(self.id):
            raise ValueError(f"invalid target id: {self.id!r}")
        for field in ("name", "kind", "url", "host"):
            if not isinstance(getattr(self, field), str):
                raise ValueError(f"{self.id}: {field} must be text")
        if not self.name.strip() or len(self.name) > NAME_MAX:
            raise ValueError(f"{self.id}: name needs 1 to {NAME_MAX} characters")
        _check_integer(self.id, "port", self.port, 0, 65535)
        _check_integer(self.id, "failure_threshold", self.failure_threshold, 1, 20)
        _check_number(self.id, "interval_s", self.interval_s, 0.2, 3600)
        _check_number(self.id, "timeout_s", self.timeout_s, 0.1, 60)
        _check_number(self.id, "degraded_ms", self.degraded_ms, 1, 600_000)
        if self.kind == "http":
            _check_url(self.id, self.url)
        elif self.kind == "tcp":
            host_ok = 0 < len(self.host) <= 253 \
                and not any(c.isspace() for c in self.host)
            if not host_ok or self.port == 0:
                raise ValueError(f"{self.id}: tcp target needs host and port")
        else:
            raise ValueError(f"{self.id}: unknown kind {self.kind!r}")

    def endpoint(self) -> tuple[str, str, str, int]:
        """What is being checked. A change invalidates earlier results."""
        return (self.kind, self.url, self.host, self.port)

    def to_params(self) -> dict:
        values = asdict(self)
        return {"id": self.id,
                **{key: values[field] for key, field in PARAM_FIELDS.items()}}


def _check_number(target_id: str, field: str, value: object,
                  low: float, high: float) -> None:
    # bool is a subclass of int and must not pass as a number.
    if isinstance(value, bool) or not isinstance(value, (int, float)) \
            or not low <= value <= high:
        raise ValueError(f"{target_id}: {field} must be between {low} and {high}")


def _check_integer(target_id: str, field: str, value: object,
                   low: int, high: int) -> None:
    if not isinstance(value, int):
        raise ValueError(f"{target_id}: {field} must be a whole number")
    _check_number(target_id, field, value, low, high)


def _check_url(target_id: str, url: str) -> None:
    parts = urlsplit(url)
    if parts.scheme not in ("http", "https") or not parts.hostname or len(url) > URL_MAX:
        raise ValueError(f"{target_id}: url must be a http:// or https:// address")
    if parts.username or parts.password:
        # They would be stored in plain text and shown on screen.
        raise ValueError(f"{target_id}: url must not contain a user name or password")
    _ = parts.port  # raises ValueError for an invalid port


def target_from_params(target_id: str, params: object) -> Target:
    """Build a target from UI input. Unknown keys are rejected."""
    if not isinstance(params, dict):
        raise ValueError("target must be an object")
    unknown = set(params) - set(PARAM_FIELDS)
    if unknown:
        raise ValueError(f"unknown fields: {', '.join(sorted(unknown))}")
    if "name" not in params or "kind" not in params:
        raise ValueError("name and kind are required")
    values = {PARAM_FIELDS[key]: value for key, value in params.items()}
    # Fields of the other kind are dropped so stale input is not stored.
    if values["kind"] == "http":
        values.update(host="", port=0)
    elif values["kind"] == "tcp":
        values["url"] = ""
    return Target(id=target_id, **values)


def load_targets(path: Path) -> list[Target]:
    raw = json.loads(path.read_text(encoding="utf-8"))
    targets = [Target(**item) for item in raw]
    ids = [t.id for t in targets]
    if len(ids) != len(set(ids)):
        raise ValueError("target ids must be unique")
    return targets
