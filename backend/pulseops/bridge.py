"""Channel Access client process used by the Electron app.

    python -m pulseops.bridge

CA monitors in, JSON lines on stdout out; commands on stdin become CA puts.
It judges the communication state but never the service state.
"""

import argparse
import logging
import os
import sys
import threading
from concurrent.futures import ThreadPoolExecutor

from caproto import CaprotoTimeoutError

from .ca_env import apply_local_defaults
from .comm import CommState
from .pvs import DEFAULT_PREFIX
from .samples import SAMPLE_FIELDS, SampleAssembler
from .stdio import Emit, claim_stdout, read_requests
from .subscriber import Subscriber

# command -> (PV field, value written; "ack" writes the open incident's id)
COMMANDS = {"pause": ("ENABLED", 0), "resume": ("ENABLED", 1),
            "check": ("CHECK", 1), "ack": ("ACK", 1)}
WRITE_TIMEOUT_S = 3.0


class Bridge:
    def __init__(self, prefix: str, emit: Emit) -> None:
        self.emit = emit
        self._assembler = SampleAssembler()
        self._lock = threading.Lock()  # CA callbacks run on several threads
        self._comm = CommState.DISCONNECTED
        self._incident_ids: dict[str, int] = {}
        self.subscriber = Subscriber(prefix, self._on_message,
                                     on_removed=self._on_removed)

    def start(self) -> None:
        self.subscriber.start()

    def close(self) -> None:
        self.subscriber.close()

    def _on_removed(self, target_id: str) -> None:
        with self._lock:
            self._assembler.forget(target_id)

    def _on_message(self, message: dict) -> None:
        if message["type"] == "comm":
            self._comm = message["state"]
            self.emit(message)
        elif message["type"] == "value" and message.get("targetId"):
            target_id, field = message["targetId"], message["field"]
            if field == "INCIDENTID":
                self._incident_ids[target_id] = message["value"]
            elif field == "INCIDENT":
                self.emit({"type": "incidentState", "targetId": target_id,
                           "incident": message["value"]})
            elif field in SAMPLE_FIELDS:
                with self._lock:  # also keeps samples in order on stdout
                    sample = self._assembler.add(
                        target_id, field, message["value"], message["severity"],
                        message["timestamp"])
                    if sample is not None:
                        self.emit({"type": "sample", "sample": sample})

    def command(self, request: dict) -> None:
        response: dict = {"type": "response", "id": request.get("id"), "ok": True}
        try:
            self._write(request.get("targetId"), request.get("command"))
        except Exception as error:  # every request gets an answer
            response = {**response, "ok": False, "error": str(error)}
        self.emit(response)

    def _write(self, target_id: object, command: object) -> None:
        if not isinstance(command, str) or command not in COMMANDS:
            raise ValueError("unknown command")
        # A put to a frozen IOC would be applied much later, unexpectedly.
        if self._comm != CommState.CONNECTED:
            raise ValueError("not connected to the IOC")
        field, value = COMMANDS[command]
        if not isinstance(target_id, str):
            raise ValueError("unknown target")
        if command == "ack":
            value = self._incident_ids.get(target_id, 0)
            if not value:
                raise ValueError("no open incident")
        try:
            self.subscriber.write(target_id, field, value, WRITE_TIMEOUT_S)
        except CaprotoTimeoutError:
            # The put may still be applied once the IOC works again.
            raise ValueError(
                "IOC did not answer: it is unknown whether the command applied"
            ) from None


def main() -> None:
    parser = argparse.ArgumentParser(description="PulseOps CA bridge")
    parser.add_argument("--prefix", default=DEFAULT_PREFIX)
    args = parser.parse_args()

    emit = claim_stdout()
    apply_local_defaults()
    logging.basicConfig(level=logging.WARNING)
    bridge = Bridge(args.prefix, emit)
    stopped = threading.Event()
    workers = ThreadPoolExecutor(max_workers=4)  # a slow put must not block others
    bridge.start()

    def accept(request: dict) -> None:
        workers.submit(bridge.command, request)

    read_requests(accept, stopped.set)
    try:
        while not stopped.wait(1):
            pass
    except KeyboardInterrupt:
        pass
    sys.stderr.flush()
    # The CA client threads need no orderly shutdown once the app is gone.
    os._exit(0)


if __name__ == "__main__":
    main()
