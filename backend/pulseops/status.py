"""Target state machine. Pure logic: no network, no EPICS, no clock."""

from enum import IntEnum

from .probes import CheckResult


class Status(IntEnum):
    """The integer value is the index in the STATE PV's enum strings."""

    UNKNOWN = 0
    UP = 1
    DEGRADED = 2
    DOWN = 3
    PAUSED = 4


class StatusEvaluator:
    def __init__(self, degraded_ms: float, failure_threshold: int) -> None:
        self.degraded_ms = degraded_ms
        self.failure_threshold = failure_threshold
        self.status = Status.UNKNOWN
        self.failures = 0

    def apply(self, result: CheckResult) -> Status:
        """Fold one check result into the current state."""
        if self.status is Status.PAUSED:
            return self.status
        if result.ok:
            assert result.latency_ms is not None  # a successful check is measured
            self.failures = 0
            slow = result.latency_ms > self.degraded_ms
            self.status = Status.DEGRADED if slow else Status.UP
        else:
            self.failures += 1
            # A single lost request is a warning, not an outage.
            down = self.failures >= self.failure_threshold
            self.status = Status.DOWN if down else Status.DEGRADED
        return self.status

    def pause(self) -> None:
        self.status = Status.PAUSED
        self.failures = 0

    def resume(self) -> None:
        """Old results are stale after a pause, so start again from UNKNOWN."""
        if self.status is Status.PAUSED:
            self.status = Status.UNKNOWN
