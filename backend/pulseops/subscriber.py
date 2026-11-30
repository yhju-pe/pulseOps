"""Channel Access subscriber that prints one JSON object per line.

    python -m pulseops.subscriber

This is the seed of the bridge process that Electron will start: CA monitors in,
JSON lines on stdout out. It never polls; the IOC pushes every change.
"""

import argparse
import io
import json
import sys
import threading
import time
from collections.abc import Callable

from caproto import ChannelType
from caproto.threading.client import Context

from .ca_env import apply_local_defaults
from .comm import CommMonitor
from .pvs import DEFAULT_PREFIX, system_pv, target_pv

TARGET_FIELDS = ("NAME", "STATE", "LATENCY", "FAILS", "MESSAGE", "ENABLED",
                 "MAXFAILS", "INCIDENT", "INCIDENTID")
COMMAND_FIELDS = ("CHECK", "ACK")
ENUM_FIELDS = ("STATE", "ENABLED", "INCIDENT")
TEXT_FIELDS = ("NAME", "MESSAGE", "TARGETS")
SEVERITIES = ("NO_ALARM", "MINOR", "MAJOR", "INVALID")


def decode_value(pv_name: str, response):
    """Turn a CA response into a JSON-friendly Python value."""
    field = pv_name.rsplit(":", 1)[-1]
    if field in TEXT_FIELDS:
        return response.data.tobytes().rstrip(b"\x00").decode("utf-8", "replace")
    value = response.data[0]
    if isinstance(value, bytes):  # enum requested as string
        return value.decode()
    return float(value) if field == "LATENCY" else int(value)


class Subscriber:
    def __init__(self, prefix: str, emit,
                 on_removed: Callable[[str], None] | None = None) -> None:
        self.prefix = prefix
        self.emit = emit
        self.context = Context()
        # caproto keeps only weak references to callbacks; hold them here.
        self._callbacks: list[Callable[..., None]] = []
        self._on_removed = on_removed
        self._subscribed: set[str] = set()
        self._targets: set[str] = set()
        # PV name -> (target id, field) of every watched target PV
        self._owners: dict[str, tuple[str, str]] = {}
        self._pvs: dict = {}
        self._subscriptions: dict = {}
        self._lock = threading.Lock()
        self._heartbeat = system_pv(prefix, "HEARTBEAT")
        self._comm = CommMonitor()
        self._comm_lock = threading.Lock()
        self._comm_state = self._comm.evaluate()
        self._closed = threading.Event()

    def start(self) -> None:
        self.emit({"type": "comm", "state": self._comm_state})
        # Staleness is the absence of events, so it has to be checked on a timer.
        threading.Thread(target=self._tick, daemon=True).start()
        self.watch([system_pv(self.prefix, "HEARTBEAT"),
                    system_pv(self.prefix, "TARGETS")])

    def close(self) -> None:
        self._closed.set()
        self.context.disconnect()

    def _tick(self) -> None:
        while not self._closed.wait(0.25):
            self._update_comm()

    def _update_comm(self, apply: Callable[[CommMonitor], None] | None = None) -> None:
        with self._comm_lock:  # CA callbacks and the timer run on different threads
            if apply is not None:
                apply(self._comm)
            state = self._comm.evaluate()
            if state != self._comm_state:
                self._comm_state = state
                self.emit({"type": "comm", "state": state})

    def watch(self, names: list[str]) -> None:
        with self._lock:
            new = [name for name in names if name not in self._subscribed]
            self._subscribed.update(new)
        if not new:
            return
        for pv in self.context.get_pvs(
                *new, connection_state_callback=self._on_connection):
            # Enums are requested as strings ("UP"), everything else natively.
            # "time" variants carry the IOC timestamp and alarm severity.
            is_enum = pv.name.rsplit(":", 1)[-1] in ENUM_FIELDS
            data_type = ChannelType.TIME_STRING if is_enum else "time"
            subscription = pv.subscribe(data_type=data_type)
            callback = self._make_callback(pv.name)
            self._callbacks.append(callback)
            subscription.add_callback(callback)
            self._pvs[pv.name] = pv
            self._subscriptions[pv.name] = (subscription, callback)

    def _follow_targets(self, ids: list[str]) -> None:
        """Subscribe to new targets and drop deleted ones."""
        with self._lock:
            removed = self._targets - set(ids)
            self._targets = set(ids)
            names = []
            for target_id in ids:
                for field in TARGET_FIELDS:
                    name = target_pv(self.prefix, target_id, field)
                    self._owners[name] = (target_id, field)
                    names.append(name)
            gone = []
            for owner in removed:
                for field in (*TARGET_FIELDS, *COMMAND_FIELDS):
                    name = target_pv(self.prefix, owner, field)
                    entry = self._subscriptions.pop(name, None)
                    gone.append((name, entry))
                    self._owners.pop(name, None)
                    self._subscribed.discard(name)
                    self._pvs.pop(name, None)
                    if entry is not None:
                        self._callbacks.remove(entry[1])
        for _, entry in gone:
            if entry is not None:
                entry[0].clear()
        for target_id in removed:
            if self._on_removed is not None:
                self._on_removed(target_id)
        self.watch(names)

    def write(self, target_id: str, field: str, value: int, timeout: float) -> None:
        """CA put. Raises when the target is unknown or the IOC does not answer."""
        if target_id not in self._targets:
            raise ValueError("unknown target")
        name = target_pv(self.prefix, target_id, field)
        with self._lock:
            pv = self._pvs.get(name)
        if pv is None:  # command PVs are not monitored
            pv, = self.context.get_pvs(name)
            with self._lock:
                self._pvs[name] = pv
        pv.wait_for_connection(timeout=timeout)
        pv.write([value], wait=True, timeout=timeout)

    def _on_connection(self, pv, state: str) -> None:
        self.emit({"type": "connection", "pv": pv.name, "state": state})
        if pv.name == self._heartbeat:
            self._update_comm(lambda comm: comm.connection(state == "connected"))

    def _make_callback(self, name: str):
        def on_update(_subscription, response) -> None:
            value = decode_value(name, response)
            message = {
                "type": "value",
                "pv": name,
                "value": value,
                "severity": SEVERITIES[response.metadata.severity],
                "timestamp": response.metadata.timestamp,
            }
            owner = self._owners.get(name)
            if owner is not None:
                message["targetId"], message["field"] = owner
            self.emit(message)
            if name == self._heartbeat:
                self._update_comm(lambda comm: comm.heartbeat(value))
            if name == system_pv(self.prefix, "TARGETS"):
                # Discover target PVs from the list the IOC publishes.
                self._follow_targets(json.loads(value))
        return on_update


def main() -> None:
    parser = argparse.ArgumentParser(description="PulseOps CA subscriber")
    parser.add_argument("--prefix", default=DEFAULT_PREFIX)
    args = parser.parse_args()

    apply_local_defaults()
    if isinstance(sys.stdout, io.TextIOWrapper):
        sys.stdout.reconfigure(encoding="utf-8")
    output_lock = threading.Lock()  # callbacks run on several threads

    def emit(message: dict) -> None:
        with output_lock:
            print(json.dumps(message, ensure_ascii=False), flush=True)

    subscriber = Subscriber(args.prefix, emit)
    subscriber.start()
    try:
        while True:  # sleep() can be interrupted by Ctrl+C on Windows
            time.sleep(1)
    except KeyboardInterrupt:
        pass
    finally:
        subscriber.close()


if __name__ == "__main__":
    main()
