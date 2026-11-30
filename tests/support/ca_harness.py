"""Run a real IOC process and wait for what a CA subscriber receives."""

import os
import subprocess
import sys
import threading
import time
from collections.abc import Callable
from pathlib import Path

from pulseops.ca_env import LOCAL_DEFAULTS
from pulseops.pvs import target_pv

from .target_server import free_port

BACKEND = Path(__file__).resolve().parents[2] / "backend"
TIMEOUT = 20

Message = dict
Predicate = Callable[[Message], bool]


def isolated_ca_environment() -> dict[str, str]:
    """Private ports so a test never meets a developer's running IOC."""
    server_port, repeater_port = str(free_port()), str(free_port())
    return {
        # Forced, so a user's EPICS_* settings cannot widen a test beyond loopback.
        **LOCAL_DEFAULTS,
        "EPICS_CA_SERVER_PORT": server_port,
        "EPICS_CAS_SERVER_PORT": server_port,
        "EPICS_CA_REPEATER_PORT": repeater_port,
        "EPICS_CAS_BEACON_PORT": repeater_port,
        # Search again quickly after the IOC restarts.
        "EPICS_CA_MAX_SEARCH_PERIOD": "60",
    }


class Recorder:
    """Collects subscriber messages and lets a check wait for one."""

    def __init__(self) -> None:
        self.messages: list[Message] = []
        self._condition = threading.Condition()

    def __call__(self, message: Message) -> None:
        with self._condition:
            self.messages.append(message)
            self._condition.notify_all()

    def mark(self) -> int:
        with self._condition:
            return len(self.messages)

    def wait_for(self, predicate: Predicate, since: int = 0,
                 timeout: float = TIMEOUT) -> Message:
        deadline = time.monotonic() + timeout
        with self._condition:
            while True:
                for message in self.messages[since:]:
                    if predicate(message):
                        return message
                remaining = deadline - time.monotonic()
                if remaining <= 0:
                    raise AssertionError(
                        f"no matching message; last ones: {self.messages[-10:]}")
                self._condition.wait(remaining)


def value_of(prefix: str, target_id: str, field: str,
             expected: object = None) -> Predicate:
    name = target_pv(prefix, target_id, field)
    return lambda m: (m["type"] == "value" and m["pv"] == name
                      and (expected is None or m["value"] == expected))


def connection_of(prefix: str, target_id: str, field: str, state: str) -> Predicate:
    name = target_pv(prefix, target_id, field)
    return lambda m: (m["type"] == "connection" and m["pv"] == name
                      and m["state"] == state)


class IocProcess:
    def __init__(self, config: Path, log: Path, prefix: str) -> None:
        self.config, self.log, self.prefix = config, log, prefix
        self.process: subprocess.Popen | None = None

    def start(self) -> None:
        with self.log.open("a", encoding="utf-8") as output:
            self.process = subprocess.Popen(
                [sys.executable, "-m", "pulseops.ioc",
                 "--config", str(self.config), "--prefix", self.prefix],
                cwd=BACKEND, env=os.environ.copy(),
                stdout=output, stderr=subprocess.STDOUT)

    def is_running(self) -> bool:
        return self.process is not None and self.process.poll() is None

    def stop(self) -> None:
        if self.process is not None and self.process.poll() is None:
            self.process.kill()
            self.process.wait(10)
