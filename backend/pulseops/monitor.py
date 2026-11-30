"""One monitored target: its PVs, check loop, state and incident."""

import asyncio
import time
from collections.abc import Callable
from concurrent.futures import Executor

from caproto import AlarmSeverity, AlarmStatus, ChannelAlarm

from .config import Target
from .db import Database
from .probes import CheckResult, run_check
from .pvs import (
    ENABLED_STRINGS,
    INCIDENT_STRINGS,
    STATE_STRINGS,
    CommandEnum,
    CommandInteger,
    ReadOnlyDouble,
    ReadOnlyEnum,
    ReadOnlyInteger,
    encode_text,
    target_pv,
    text_channel,
)
from .status import Status, StatusEvaluator

STATE_ALARMS = {
    Status.UNKNOWN: (AlarmStatus.UDF, AlarmSeverity.INVALID_ALARM),
    Status.UP: (AlarmStatus.NO_ALARM, AlarmSeverity.NO_ALARM),
    Status.DEGRADED: (AlarmStatus.STATE, AlarmSeverity.MINOR_ALARM),
    Status.DOWN: (AlarmStatus.STATE, AlarmSeverity.MAJOR_ALARM),
    Status.PAUSED: (AlarmStatus.NO_ALARM, AlarmSeverity.NO_ALARM),
}

# Called when an incident is opened, acknowledged or closed.
OnIncident = Callable[[dict], None]


async def publish(channel, value, timestamp: float, alarm=None) -> None:
    """Write a PV value; every subscriber receives a monitor event."""
    metadata = {"timestamp": timestamp}
    if alarm is not None:
        metadata["status"], metadata["severity"] = alarm
    # verify_value is the check for *client* input. Skipping it for IOC writes is
    # required: on numeric channels it resets the alarm to NO_ALARM.
    await channel.write(value, verify_value=False, **metadata)


class TargetMonitor:
    def __init__(self, target: Target, enabled: bool, prefix: str, db: Database,
                 on_incident: OnIncident, executor: Executor | None = None) -> None:
        self.target = target
        self.db = db
        self.on_incident = on_incident
        self.executor = executor
        self.evaluator = StatusEvaluator(target.degraded_ms, target.failure_threshold)
        self.message = "not checked yet"
        if not enabled:
            self.evaluator.pause()
            self.message = "paused"
            # Normally closed by the pause itself; not if the process died then.
            db.close_incident(target.id, "paused", time.time(), "monitoring paused")
        elif db.open_incident_id(target.id):
            self.evaluator.restore_outage()
        # Serializes multi-PV updates so a command cannot land in the middle.
        self.lock = asyncio.Lock()
        # Wakes the loop: pause, resume, reconfigure or "check now".
        self.changed = asyncio.Event()
        # Increases when earlier results become invalid.
        self.generation = 0

        udf_status, udf_severity = STATE_ALARMS[Status.UNKNOWN]
        self.state = ReadOnlyEnum(
            value=self.evaluator.status.name, enum_strings=STATE_STRINGS,
            alarm=ChannelAlarm(status=udf_status, severity=udf_severity))
        self.latency = ReadOnlyDouble(
            value=0.0, units="ms", precision=1,
            alarm=ChannelAlarm(status=udf_status, severity=udf_severity))
        self.failures = ReadOnlyInteger(value=0)
        self.max_failures = ReadOnlyInteger(value=target.failure_threshold)
        self.message_pv = text_channel(self.message)
        self.name = text_channel(target.name)
        self.incident = ReadOnlyEnum(value=db.incident_state(target.id),
                                     enum_strings=INCIDENT_STRINGS)
        self.incident_id = ReadOnlyInteger(value=db.open_incident_id(target.id))
        self.enabled = CommandEnum(
            value=ENABLED_STRINGS[int(enabled)], enum_strings=ENABLED_STRINGS,
            on_put=self._on_enabled_put)
        self.check = CommandInteger(value=0, on_put=self._on_check_put)
        self.ack = CommandInteger(value=0, on_put=self._on_ack_put)
        fields = {
            "STATE": self.state, "LATENCY": self.latency, "FAILS": self.failures,
            "MAXFAILS": self.max_failures, "MESSAGE": self.message_pv,
            "NAME": self.name, "INCIDENT": self.incident,
            "INCIDENTID": self.incident_id, "ENABLED": self.enabled,
            "CHECK": self.check, "ACK": self.ack,
        }
        self.pvdb = {target_pv(prefix, target.id, key): value
                     for key, value in fields.items()}

    # publishing

    async def _publish_sample(self, latency_ms: float | None) -> None:
        """The four PVs of one sample share a timestamp; STATE is written last."""
        timestamp = time.time()
        status = self.evaluator.status
        if latency_ms is None:
            # No measurement: keep the old number but mark it unusable.
            await publish(self.latency, self.latency.value, timestamp,
                          (AlarmStatus.COMM, AlarmSeverity.INVALID_ALARM))
        else:
            await publish(self.latency, latency_ms, timestamp, STATE_ALARMS[status])
        await publish(self.failures, self.evaluator.failures, timestamp)
        await publish(self.message_pv, encode_text(self.message), timestamp)
        await publish(self.state, status.name, timestamp, STATE_ALARMS[status])

    async def _publish_incident(self, kind: str, message: str) -> None:
        now = time.time()
        await publish(self.incident_id,
                      self.db.open_incident_id(self.target.id), now)
        await publish(self.incident, self.db.incident_state(self.target.id), now)
        self.on_incident({"kind": kind, "targetId": self.target.id,
                          "targetName": self.target.name, "message": message,
                          "at": now})

    async def _close_incident(self, reason: str, message: str) -> None:
        if self.db.close_incident(self.target.id, reason, time.time(), message):
            await self._publish_incident(reason, message)

    # check results

    async def record(self, result: CheckResult, generation: int) -> None:
        async with self.lock:
            if generation != self.generation:
                return  # paused or reconfigured while the check was running
            status = self.evaluator.apply(result)
            self.message = result.message
            if status is Status.DOWN and self.db.open_incident(
                    self.target.id, self.target.name, result.message, time.time()):
                await self._publish_incident("opened", result.message)
            elif result.ok:  # only a successful check counts as recovery
                await self._close_incident("recovered", result.message)
            await self._publish_sample(result.latency_ms)

    # commands from Channel Access clients

    async def _on_enabled_put(self, value: str) -> None:
        enable = value == "Enabled"
        async with self.lock:
            paused = self.evaluator.status is Status.PAUSED
            if enable != paused:
                return  # already in the requested mode
            self.generation += 1
            self.db.set_enabled(self.target.id, enable)
            if enable:
                self.evaluator.resume()
                self.message = "resumed"
            else:
                self.evaluator.pause()
                self.message = "paused"
                # Not a recovery: nobody knows whether the service works again.
                await self._close_incident("paused", "monitoring paused")
            await self._publish_sample(None)
            self.changed.set()

    async def _on_check_put(self, value: int) -> None:
        if value:
            self.changed.set()  # skip the rest of the waiting interval

    async def _on_ack_put(self, value: int) -> None:
        if not value:
            return
        async with self.lock:
            # Acknowledging changes neither the service state nor the incident end.
            if self.db.acknowledge(self.target.id, time.time(), value):
                await self._publish_incident("acknowledged", "acknowledged")

    # configuration

    async def reconfigure(self, target: Target) -> None:
        async with self.lock:
            moved = target.endpoint() != self.target.endpoint()
            self.target = target
            self.evaluator.degraded_ms = target.degraded_ms
            self.evaluator.failure_threshold = target.failure_threshold
            now = time.time()
            await publish(self.name, encode_text(target.name), now)
            await publish(self.max_failures, target.failure_threshold, now)
            if moved:
                # Results and incidents of the old address say nothing about the new.
                self.generation += 1
                paused = self.evaluator.status is Status.PAUSED
                self.evaluator.reset(paused)
                self.message = "paused" if paused else "reconfigured"
                await self._close_incident("reconfigured", "target address changed")
                await self._publish_sample(None)
            self.changed.set()

    async def retire(self) -> None:
        """The target is being deleted."""
        async with self.lock:
            self.generation += 1
            await self._close_incident("deleted", "target deleted")

    # loop

    async def run(self) -> None:
        loop = asyncio.get_running_loop()
        async with self.lock:
            # Gives every sample PV a common timestamp before the first check.
            await self._publish_sample(None)
        while True:
            self.changed.clear()
            started = loop.time()
            if self.evaluator.status is not Status.PAUSED:
                generation = self.generation
                try:
                    result = await loop.run_in_executor(
                        self.executor, run_check, self.target)
                except Exception as error:  # a bug must not kill this loop silently
                    result = CheckResult(False, None, f"probe error: {error!r}")
                await self.record(result, generation)
            if self.evaluator.status is Status.PAUSED:
                delay = None  # sleep until resumed
            else:
                delay = max(0.0, self.target.interval_s - (loop.time() - started))
            try:
                await asyncio.wait_for(self.changed.wait(), delay)
            except TimeoutError:
                pass
