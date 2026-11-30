"""Soft IOC: runs the checks and publishes the results as PVs.

    python -m pulseops.ioc --config targets.example.json

One asyncio event loop hosts the CA server and one task per target.
"""

import argparse
import asyncio
import json
import time
from pathlib import Path

from caproto import AlarmSeverity, AlarmStatus, ChannelAlarm, ChannelData
from caproto.asyncio.server import Context

from .ca_env import apply_local_defaults
from .config import Target, load_targets
from .probes import CheckResult, run_check
from .pvs import (
    DEFAULT_PREFIX,
    ENABLED_STRINGS,
    STATE_STRINGS,
    TARGETS_MAX_BYTES,
    CommandEnum,
    ReadOnlyDouble,
    ReadOnlyEnum,
    ReadOnlyInteger,
    encode_text,
    system_pv,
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


async def publish(channel, value, timestamp: float, alarm=None) -> None:
    """Write a PV value; every subscriber receives a monitor event."""
    metadata = {"timestamp": timestamp}
    if alarm is not None:
        metadata["status"], metadata["severity"] = alarm
    # verify_value is the check for *client* input. Skipping it for IOC writes is
    # required: on numeric channels it resets the alarm to NO_ALARM.
    await channel.write(value, verify_value=False, **metadata)


class TargetMonitor:
    """Owns the PVs, state and check loop of one target."""

    def __init__(self, target: Target, prefix: str) -> None:
        self.target = target
        self.evaluator = StatusEvaluator(target.degraded_ms, target.failure_threshold)
        # Serializes multi-PV updates so a pause cannot land in the middle.
        self.lock = asyncio.Lock()
        # Set by pause/resume: wakes the loop and invalidates in-flight checks.
        self.changed = asyncio.Event()
        self.generation = 0

        udf_status, udf_severity = STATE_ALARMS[Status.UNKNOWN]
        self.state = ReadOnlyEnum(
            value="UNKNOWN", enum_strings=STATE_STRINGS,
            alarm=ChannelAlarm(status=udf_status, severity=udf_severity))
        self.latency = ReadOnlyDouble(
            value=0.0, units="ms", precision=1,
            alarm=ChannelAlarm(status=udf_status, severity=udf_severity))
        self.failures = ReadOnlyInteger(value=0)
        self.message = text_channel("not checked yet")
        self.name = text_channel(target.name)
        self.enabled = CommandEnum(value="Enabled", enum_strings=ENABLED_STRINGS,
                                   on_put=self._on_enabled_put)
        fields = {"STATE": self.state, "LATENCY": self.latency, "FAILS": self.failures,
                  "MESSAGE": self.message, "NAME": self.name, "ENABLED": self.enabled}
        self.pvdb = {target_pv(prefix, target.id, k): v for k, v in fields.items()}

    async def _publish_state(self, message: str, timestamp: float,
                             latency_ms: float | None) -> None:
        status = self.evaluator.status
        if latency_ms is None:
            # No measurement: keep the old number but mark it unusable.
            await publish(self.latency, self.latency.value, timestamp,
                          (AlarmStatus.COMM, AlarmSeverity.INVALID_ALARM))
        else:
            await publish(self.latency, latency_ms, timestamp, STATE_ALARMS[status])
        await publish(self.failures, self.evaluator.failures, timestamp)
        await publish(self.message, encode_text(message), timestamp)
        # STATE goes last: when it arrives, the other fields are already updated.
        await publish(self.state, status.name, timestamp, STATE_ALARMS[status])

    async def record(self, result: CheckResult, generation: int) -> None:
        async with self.lock:
            if generation != self.generation:
                return  # paused or resumed while the check was running
            self.evaluator.apply(result)
            await self._publish_state(result.message, time.time(), result.latency_ms)

    async def _on_enabled_put(self, value: str) -> None:
        enable = value == "Enabled"
        async with self.lock:
            paused = self.evaluator.status is Status.PAUSED
            if enable != paused:
                return  # already in the requested mode
            self.generation += 1
            if enable:
                self.evaluator.resume()
                await self._publish_state("resumed", time.time(), None)
            else:
                self.evaluator.pause()
                await self._publish_state("paused", time.time(), None)
            self.changed.set()

    async def run(self) -> None:
        loop = asyncio.get_running_loop()
        while True:
            self.changed.clear()
            started = loop.time()
            if self.evaluator.status is not Status.PAUSED:
                generation = self.generation
                try:
                    result = await asyncio.to_thread(run_check, self.target)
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


async def heartbeat(channel, period_s: float = 1.0) -> None:
    """Lets clients detect an IOC that is connected but no longer working."""
    count = 0
    while True:
        count = (count + 1) % 1_000_000
        await publish(channel, count, time.time())
        await asyncio.sleep(period_s)


async def serve(targets: list[Target], prefix: str) -> None:
    monitors = [TargetMonitor(target, prefix) for target in targets]
    beat = ReadOnlyInteger(value=0)
    ids = json.dumps([target.id for target in targets])
    if len(ids.encode()) > TARGETS_MAX_BYTES:
        raise ValueError("too many targets for the SYS:TARGETS PV")

    pvdb: dict[str, ChannelData] = {
        system_pv(prefix, "HEARTBEAT"): beat,
        system_pv(prefix, "TARGETS"): text_channel(ids, TARGETS_MAX_BYTES),
    }
    for monitor in monitors:
        pvdb.update(monitor.pvdb)

    async def start_tasks(_async_lib) -> None:
        async with asyncio.TaskGroup() as group:
            group.create_task(heartbeat(beat))
            for monitor in monitors:
                group.create_task(monitor.run())

    context = Context(pvdb)
    await context.run(log_pv_names=True, startup_hook=start_tasks)


def main() -> None:
    parser = argparse.ArgumentParser(description="PulseOps soft IOC")
    parser.add_argument("--config", type=Path, required=True, help="targets JSON file")
    parser.add_argument("--prefix", default=DEFAULT_PREFIX)
    args = parser.parse_args()

    apply_local_defaults()
    import logging
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(name)s %(message)s")
    try:
        asyncio.run(serve(load_targets(args.config), args.prefix))
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
