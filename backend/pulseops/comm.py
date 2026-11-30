"""Is the data from the IOC current? Pure logic with an injected clock.

This is the *communication* state. It says nothing about the monitored service:
that is the STATE PV, decided by the IOC. The subscriber has to decide this one,
because a dead or frozen IOC cannot report on itself.
"""

import time
from collections.abc import Callable
from enum import StrEnum

HEARTBEAT_STALE_AFTER_S = 3.0


class CommState(StrEnum):
    CONNECTED = "CONNECTED"
    STALE = "STALE"  # connected, but the IOC stopped updating
    DISCONNECTED = "DISCONNECTED"


class CommMonitor:
    def __init__(self, stale_after_s: float = HEARTBEAT_STALE_AFTER_S,
                 clock: Callable[[], float] = time.monotonic) -> None:
        self.stale_after_s = stale_after_s
        self._clock = clock
        self._connected = False
        self._connected_at = 0.0
        self._value: int | None = None
        self._changed_at: float | None = None  # last proof that the IOC is alive

    def connection(self, connected: bool) -> None:
        self._connected = connected
        self._connected_at = self._clock()
        self._value = None
        self._changed_at = None

    def heartbeat(self, value: int) -> None:
        """Only a *change* counts: a new subscription also receives the old value
        of a frozen IOC. The IOC's clock is deliberately not used."""
        if self._value is not None and value != self._value:
            self._changed_at = self._clock()
        self._value = value

    def evaluate(self) -> CommState:
        if not self._connected:
            return CommState.DISCONNECTED
        since = self._changed_at
        if since is None:
            # Waiting for the first change. Report STALE if it never comes.
            overdue = self._clock() - self._connected_at > self.stale_after_s
            return CommState.STALE if overdue else CommState.DISCONNECTED
        if self._clock() - since > self.stale_after_s:
            return CommState.STALE
        return CommState.CONNECTED
