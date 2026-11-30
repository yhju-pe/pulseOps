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

TARGET_FIELDS = ("NAME", "STATE", "LATENCY", "FAILS", "MESSAGE", "ENABLED")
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
    def __init__(self, prefix: str, emit) -> None:
        self.prefix = prefix
        self.emit = emit
        self.context = Context()
        # caproto keeps only weak references to callbacks; hold them here.
        self._callbacks: list[Callable[..., None]] = []
        self._subscribed: set[str] = set()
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
            is_enum = pv.name.endswith((":STATE", ":ENABLED"))
            data_type = ChannelType.TIME_STRING if is_enum else "time"
            subscription = pv.subscribe(data_type=data_type)
            callback = self._make_callback(pv.name)
            self._callbacks.append(callback)
            subscription.add_callback(callback)

    def _on_connection(self, pv, state: str) -> None:
        self.emit({"type": "connection", "pv": pv.name, "state": state})
        if pv.name == self._heartbeat:
            self._update_comm(lambda comm: comm.connection(state == "connected"))

    def _make_callback(self, name: str):
        def on_update(_subscription, response) -> None:
            value = decode_value(name, response)
            self.emit({
                "type": "value",
                "pv": name,
                "value": value,
                "severity": SEVERITIES[response.metadata.severity],
                "timestamp": response.metadata.timestamp,
            })
            if name == self._heartbeat:
                self._update_comm(lambda comm: comm.heartbeat(value))
            if name == system_pv(self.prefix, "TARGETS"):
                # Discover target PVs from the list the IOC publishes.
                self.watch([target_pv(self.prefix, target_id, field)
                            for target_id in json.loads(value)
                            for field in TARGET_FIELDS])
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
