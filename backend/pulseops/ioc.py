"""Soft IOC process: runs the checks, publishes PVs and owns the database.

    python -m pulseops.ioc --config targets.example.json     (in-memory database)
    python -m pulseops.ioc --stdio --db pulseops.sqlite3     (used by the app)

One asyncio event loop hosts the CA server, one task per target and, with
``--stdio``, the requests from the Electron main process.
"""

import argparse
import asyncio
import json
import logging
import os
import socket
import sys
import time
import uuid
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from caproto import ChannelData, get_environment_variables, get_server_address_list
from caproto.asyncio.server import Context

from .ca_env import apply_local_defaults
from .config import MAX_TARGETS, Target, load_targets, target_from_params
from .db import Database
from .monitor import TargetMonitor, publish
from .pvs import (
    DEFAULT_PREFIX,
    TARGETS_MAX_BYTES,
    ReadOnlyInteger,
    encode_text,
    system_pv,
    text_channel,
)
from .stdio import Emit, claim_stdout, read_requests


class Ioc:
    """The set of monitors and the PV database the CA server reads from."""

    def __init__(self, db: Database, prefix: str, emit: Emit) -> None:
        self.db = db
        self.prefix = prefix
        self.emit = emit
        # One thread per target, so slow targets cannot delay each other.
        self.executor = ThreadPoolExecutor(max_workers=MAX_TARGETS)
        self.monitors: dict[str, TargetMonitor] = {}
        self.tasks: dict[str, asyncio.Task] = {}
        self.heartbeat = ReadOnlyInteger(value=0)
        self.targets = text_channel("[]", TARGETS_MAX_BYTES)
        self.pvdb: dict[str, ChannelData] = {
            system_pv(prefix, "HEARTBEAT"): self.heartbeat,
            system_pv(prefix, "TARGETS"): self.targets,
        }
        self._failed: asyncio.Future | None = None
        for target, enabled in db.list_targets():
            self._create(target, enabled)

    def _create(self, target: Target, enabled: bool) -> None:
        monitor = TargetMonitor(
            target, enabled, self.prefix, self.db,
            lambda event: self.emit({"type": "incident", **event}), self.executor)
        self.monitors[target.id] = monitor
        # caproto looks names up in this dict for every search, so PVs added
        # while the server runs are found (tests/test_dynamic_pv.py).
        self.pvdb.update(monitor.pvdb)

    def _start(self, name: str, coroutine) -> None:
        task = asyncio.create_task(coroutine)
        task.add_done_callback(self._on_task_done)
        self.tasks[name] = task

    def _on_task_done(self, task: asyncio.Task) -> None:
        # A crashed loop must not leave an IOC that looks healthy.
        error = None if task.cancelled() else task.exception()
        if error is None:
            return
        if self._failed is not None and not self._failed.done():
            self._failed.set_exception(error)

    async def _publish_target_list(self) -> None:
        ids = json.dumps(list(self.monitors))
        await publish(self.targets, encode_text(ids, TARGETS_MAX_BYTES), time.time())
        self.emit({"type": "targets", "targets": self.describe()})

    def describe(self) -> list[dict]:
        enabled = {target.id: on for target, on in self.db.list_targets()}
        return [{**monitor.target.to_params(), "enabled": enabled[target_id]}
                for target_id, monitor in self.monitors.items()]

    # requests

    async def add(self, params: object) -> str:
        if len(self.monitors) >= MAX_TARGETS:
            raise ValueError(f"at most {MAX_TARGETS} targets")
        # Never reused: a CA client may still know the PVs of a deleted target.
        target = target_from_params(uuid.uuid4().hex[:8], params)
        self.db.add_target(target)
        self._create(target, True)
        self._start(target.id, self.monitors[target.id].run())
        await self._publish_target_list()
        return target.id

    def _monitor(self, target_id: object) -> TargetMonitor:
        if not isinstance(target_id, str) or target_id not in self.monitors:
            raise ValueError("unknown target")
        return self.monitors[target_id]

    async def update(self, target_id: object, params: object) -> None:
        monitor = self._monitor(target_id)
        target = target_from_params(monitor.target.id, params)
        # Incident first: if the process dies in between, the old address stays.
        await monitor.reconfigure(target)
        self.db.update_target(target)
        await self._publish_target_list()

    async def remove(self, target_id: object) -> None:
        monitor = self._monitor(target_id)
        key = monitor.target.id
        await monitor.retire()
        task = self.tasks.pop(key)
        task.cancel()
        await asyncio.gather(task, return_exceptions=True)
        self.db.remove_target(key)
        del self.monitors[key]
        for name in monitor.pvdb:
            self.pvdb.pop(name, None)
        await self._publish_target_list()

    async def handle(self, request: dict) -> None:
        response: dict = {"type": "response", "id": request.get("id"), "ok": True}
        params = request.get("params")
        params = params if isinstance(params, dict) else {}
        try:
            match request.get("method"):
                case "targets.list":
                    response["result"] = self.describe()
                case "targets.add":
                    response["result"] = await self.add(params.get("target"))
                case "targets.update":
                    await self.update(params.get("id"), params.get("target"))
                case "targets.remove":
                    await self.remove(params.get("id"))
                case "incidents.list":
                    response["result"] = self.db.list_incidents()
                case method:
                    raise ValueError(f"unknown method: {method!r}")
        except ValueError as error:
            response = {**response, "ok": False, "error": str(error)}
        self.emit(response)

    async def serve_requests(self, queue: "asyncio.Queue[dict]") -> None:
        while True:  # one at a time: add and remove cannot interleave
            await self.handle(await queue.get())

    # server

    async def _heartbeat(self, period_s: float = 1.0) -> None:
        """Lets clients detect an IOC that is connected but no longer working."""
        count = 0
        while True:
            count = (count + 1) % 1_000_000
            await publish(self.heartbeat, count, time.time())
            await asyncio.sleep(period_s)

    async def serve(self, stop: asyncio.Event,
                    requests: "asyncio.Queue[dict] | None" = None) -> None:
        """Run until ``stop`` is set; raise if a background task fails."""
        loop = asyncio.get_running_loop()
        self._failed = loop.create_future()

        async def started(_async_lib) -> None:
            self._start("__heartbeat__", self._heartbeat())
            for target_id, monitor in self.monitors.items():
                self._start(target_id, monitor.run())
            await self._publish_target_list()
            if requests is not None:
                self._start("__requests__", self.serve_requests(requests))
            self.emit({"type": "ready"})

        server = asyncio.create_task(Context(self.pvdb).run(startup_hook=started))
        stopping = asyncio.create_task(stop.wait())
        try:
            done, _ = await asyncio.wait(
                {server, stopping, self._failed}, return_when=asyncio.FIRST_COMPLETED)
            for finished in done:
                finished.result()  # re-raises a failure
        finally:
            pending = [server, stopping, *self.tasks.values()]
            for task in pending:
                task.cancel()
            await asyncio.gather(*pending, return_exceptions=True)
            self.executor.shutdown(wait=False, cancel_futures=True)


def check_port_free() -> None:
    """A second IOC on the same port would answer the same PV names."""
    port = get_environment_variables()["EPICS_CA_SERVER_PORT"]
    for interface in get_server_address_list():
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as probe:
            try:
                probe.bind((interface, port))
            except OSError:
                raise RuntimeError(
                    f"UDP {interface}:{port} is in use: is another IOC running?"
                ) from None


def open_database(config: Path | None, path: str | None,
                  seed: Path | None) -> Database:
    if config is not None:
        db = Database(":memory:")
        seed = config
    else:
        assert path is not None
        Path(path).parent.mkdir(parents=True, exist_ok=True)
        db = Database(path)
    if seed is not None and not db.list_targets():
        for target in load_targets(seed):
            db.add_target(target)
    return db


async def run(args: argparse.Namespace, emit: Emit) -> None:
    check_port_free()
    db = open_database(args.config, args.db, args.seed)
    try:
        stop = asyncio.Event()
        requests: asyncio.Queue[dict] | None = None
        if args.stdio:
            loop = asyncio.get_running_loop()
            queue: asyncio.Queue[dict] = asyncio.Queue()
            requests = queue
            # The reader is a thread; hand everything over to the event loop.
            def accept(request: dict) -> None:
                loop.call_soon_threadsafe(queue.put_nowait, request)

            def finish() -> None:
                loop.call_soon_threadsafe(stop.set)

            read_requests(accept, finish)
        await Ioc(db, args.prefix, emit).serve(stop, requests)
    finally:
        db.close()


def main() -> None:
    parser = argparse.ArgumentParser(description="PulseOps soft IOC")
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument("--config", type=Path, help="targets JSON file, not saved")
    source.add_argument("--db", help="SQLite file with targets and incidents")
    parser.add_argument("--seed", type=Path, help="targets JSON for an empty --db")
    parser.add_argument("--prefix", default=DEFAULT_PREFIX)
    parser.add_argument("--stdio", action="store_true", help="JSON requests on stdin")
    args = parser.parse_args()

    emit: Emit = claim_stdout() if args.stdio else lambda _message: None
    apply_local_defaults()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(name)s %(message)s")
    code = 0
    try:
        asyncio.run(run(args, emit))
    except KeyboardInterrupt:
        pass
    except Exception as error:
        logging.exception("IOC stopped")
        emit({"type": "fatal", "error": str(error)})
        code = 1
    sys.stderr.flush()
    # Do not wait for checks still blocked in worker threads.
    os._exit(code)


if __name__ == "__main__":
    main()
