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
        # True from DOWN until a successful check, matching the open incident.
        self.outage = False

    def restore_outage(self) -> None:
        """Continue an incident that was open when the IOC stopped."""
        self.outage = True
        self.failures = self.failure_threshold

    def apply(self, result: CheckResult) -> Status:
        """Fold one check result into the current state."""
        if self.status is Status.PAUSED:
            return self.status
        if result.ok:
            assert result.latency_ms is not None  # a successful check is measured
            self.failures = 0
            self.outage = False
            slow = result.latency_ms > self.degraded_ms
            self.status = Status.DEGRADED if slow else Status.UP
        else:
            self.failures += 1
            # A single lost request is a warning, not an outage.
            down = self.outage or self.failures >= self.failure_threshold
            self.outage = down
            self.status = Status.DOWN if down else Status.DEGRADED
        return self.status

    def pause(self) -> None:
        self.status = Status.PAUSED
        self.failures = 0
        self.outage = False

    def reset(self, paused: bool = False) -> None:
        """Forget earlier results, for example after the address changed."""
        self.status = Status.PAUSED if paused else Status.UNKNOWN
        self.failures = 0
        self.outage = False

    def resume(self) -> None:
        """Old results are stale after a pause, so start again from UNKNOWN."""
        if self.status is Status.PAUSED:
            self.status = Status.UNKNOWN
