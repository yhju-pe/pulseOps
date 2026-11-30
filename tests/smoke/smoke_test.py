"""End-to-end smoke test over real processes and real Channel Access.

Check ids are defined in docs/TEST-PLAN.md. A feature that does not exist yet is
listed in NOT_IMPLEMENTED; replace the entry with a real check when it is built.

Exit code: 0 all PASS, 1 any FAIL, 2 no FAIL but BLOCKED or NOT_IMPLEMENTED.
"""

import io
import json
import logging
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "backend"), str(ROOT / "tests")]

from caproto import ChannelType  # noqa: E402

from pulseops.ca_env import apply_local_defaults  # noqa: E402
from pulseops.pvs import system_pv, target_pv  # noqa: E402
from pulseops.subscriber import TARGET_FIELDS, Subscriber  # noqa: E402
from support.ca_harness import (  # noqa: E402
    IocProcess,
    Recorder,
    StdioProcess,
    connection_of,
    isolated_ca_environment,
    value_of,
)
from support.suspend import set_suspended  # noqa: E402
from support.target_server import HttpTarget, TcpTarget, free_port  # noqa: E402

PREFIX = f"SMOKE{os.getpid()}:"

# id: (title, sprint task that implements it)
NOT_IMPLEMENTED: dict[str, tuple[str, str]] = {}


# Checks that need the real application: Playwright tests whose title has the id.
APP_CHECKS = {
    "ELEC-01": "main, preload and renderer are separated",
    "ELEC-02": "contextIsolation on, nodeIntegration off",
    "ELEC-03": "only allowed IPC functions are exposed",
    "ELEC-04": "IPC input is validated",
    "ELEC-05": "Python processes start and exit with the app",
    "ELEC-06": "no duplicate subscriptions or listener leaks",
    "STATE-09": "screen output, alarm and buttons follow the state",
}


class Report:
    def __init__(self) -> None:
        self.reported: set[str] = set()
        self.counts = {"PASS": 0, "FAIL": 0, "BLOCKED": 0, "NOT_IMPLEMENTED": 0}

    def add(self, status: str, check_id: str, text: str) -> None:
        self.counts[status] += 1
        self.reported.add(check_id)
        print(f"[{status}] {check_id}  {text}", flush=True)

    def run(self, check_id: str, title: str, check) -> bool:
        try:
            check()
        except Exception as error:
            self.add("FAIL", check_id, f"{title}: {type(error).__name__}: {error}")
            return False
        self.add("PASS", check_id, title)
        return True

    def exit_code(self) -> int:
        if self.counts["FAIL"]:
            return 1
        return 2 if self.counts["BLOCKED"] or self.counts["NOT_IMPLEMENTED"] else 0


def run_checks(report: Report, directory: Path) -> None:
    web, flaky, tcp = HttpTarget(), HttpTarget(), TcpTarget()
    for server in (web, flaky, tcp):
        server.start()

    common = {"interval_s": 0.4, "timeout_s": 5, "failure_threshold": 2,
              "degraded_ms": 500}
    targets = [
        {"id": "ok", "kind": "http", "url": web.url + "/ok", **common},
        {"id": "slow", "kind": "http", "url": web.url + "/slow", **common},
        {"id": "error", "kind": "http", "url": web.url + "/error", **common},
        {"id": "hang", "kind": "http", "url": web.url + "/hang", **common,
         "timeout_s": 1},
        {"id": "closed", "kind": "tcp", "host": "127.0.0.1", "port": free_port(),
         **common},
        {"id": "flaky", "kind": "http", "url": flaky.url + "/ok", **common},
        {"id": "tcp", "kind": "tcp", "host": "127.0.0.1", "port": tcp.port, **common},
    ]
    config = directory / "targets.json"
    config.write_text(json.dumps([{"name": f"[TEST] {t['id']}", **t} for t in targets]),
                      encoding="utf-8")

    ioc = IocProcess(config, directory / "ioc.log", PREFIX)
    recorder = Recorder()
    subscriber = None

    def state(target_id, expected, since=0, severity=None, message=None):
        found = recorder.wait_for(
            value_of(PREFIX, target_id, "STATE", expected), since=since, timeout=30)
        if severity is not None:
            assert found["severity"] == severity, found
        if message is not None:
            recorder.wait_for(
                lambda m: value_of(PREFIX, target_id, "MESSAGE", message)(m)
                and m["timestamp"] == found["timestamp"], since=since)
        return found

    def connects() -> None:
        recorder.wait_for(connection_of(PREFIX, "ok", "STATE", "connected"))
        assert ioc.is_running(), "IOC process exited"

    def publishes() -> None:
        found = recorder.wait_for(
            lambda m: m["type"] == "value"
            and m["pv"] == system_pv(PREFIX, "TARGETS"))
        assert json.loads(found["value"]) == [t["id"] for t in targets]
        for target in targets:
            for field in TARGET_FIELDS:
                recorder.wait_for(value_of(PREFIX, str(target["id"]), field))
        first = state("ok", "UP", since=recorder.mark())
        recorder.wait_for(
            lambda m: value_of(PREFIX, "ok", "STATE")(m)
            and m["timestamp"] > first["timestamp"], since=recorder.mark())

    def pushes_events() -> None:
        name = system_pv(PREFIX, "HEARTBEAT")
        seen: set[int] = set()

        def three_beats(message) -> bool:
            if message["type"] == "value" and message["pv"] == name:
                seen.add(message["value"])
            return len(seen) >= 3

        recorder.wait_for(three_beats, since=recorder.mark())

    def stop_and_restart_server() -> None:
        state("flaky", "UP")
        since = recorder.mark()
        flaky.stop()
        state("flaky", "DOWN", since, "MAJOR")
        since = recorder.mark()
        flaky.start()
        state("flaky", "UP", since, "NO_ALARM")
        since = recorder.mark()
        tcp.stop()
        state("tcp", "DOWN", since, "MAJOR")
        since = recorder.mark()
        tcp.start()
        state("tcp", "UP", since, "NO_ALARM")

    def pause_and_resume() -> None:
        assert subscriber is not None
        pv, = subscriber.context.get_pvs(target_pv(PREFIX, "ok", "ENABLED"))
        pv.wait_for_connection(timeout=20)
        since = recorder.mark()
        pv.write([0], wait=True, timeout=20)
        state("ok", "PAUSED", since)
        since = recorder.mark()
        pv.write(["Enabled"], data_type=ChannelType.STRING, wait=True, timeout=20)
        state("ok", "UP", since)

    def comm(expected, since=0, timeout=30):
        return recorder.wait_for(
            lambda m: m["type"] == "comm" and m["state"] == expected,
            since=since, timeout=timeout)

    def stale_when_frozen() -> None:
        assert ioc.process is not None
        comm("CONNECTED")
        since, frozen_at = recorder.mark(), time.monotonic()
        set_suspended(ioc.process.pid, True)
        try:
            comm("STALE", since, timeout=10)
            assert time.monotonic() - frozen_at <= 5, "STALE took more than 5 s"
            assert not any(m.get("state") == "disconnected"
                           for m in recorder.messages[since:])
        finally:
            set_suspended(ioc.process.pid, False)
        comm("CONNECTED", since)

    def communication_loss_keeps_service_state() -> None:
        last = [m for m in recorder.messages
                if value_of(PREFIX, "ok", "STATE")(m)][-1]
        since = recorder.mark()
        ioc.stop()
        comm("DISCONNECTED", since)
        # The subscriber reports the loss separately and invents no service value.
        assert last["value"] == "UP"
        assert not any(value_of(PREFIX, "ok", "STATE")(m)
                       for m in recorder.messages[since:])
        ioc.start()
        comm("CONNECTED", since, timeout=40)

    def detects_disconnect() -> None:
        since = recorder.mark()
        ioc.stop()
        recorder.wait_for(connection_of(PREFIX, "ok", "STATE", "disconnected"),
                          since=since)

    def recovers() -> None:
        since, restarted = recorder.mark(), time.time()
        ioc.start()
        recorder.wait_for(connection_of(PREFIX, "ok", "STATE", "connected"),
                          since=since, timeout=40)
        recorder.wait_for(
            lambda m: value_of(PREFIX, "ok", "STATE", "UP")(m)
            and m["timestamp"] >= restarted, since=since, timeout=40)

    try:
        ioc.start()
        subscriber = Subscriber(PREFIX, recorder)
        subscriber.start()
        if not report.run("EPICS-01", "soft IOC starts and PVs connect", connects):
            for check_id in ("EPICS-02", "EPICS-03", "EPICS-04", "EPICS-05",
                             "EPICS-06", "STATE-08",
                             *(f"STATE-0{n}" for n in range(1, 8))):
                report.add("BLOCKED", check_id, "IOC is not reachable (see EPICS-01)")
            print((directory / "ioc.log").read_text("utf-8", "replace")[-3000:])
            return
        report.run("EPICS-02", "PVs exist and values keep updating", publishes)
        report.run("EPICS-03", "monitor pushes change events over CA", pushes_events)
        report.run("STATE-01", "UP for a normal response",
                   lambda: state("ok", "UP", severity="NO_ALARM", message="HTTP 200"))
        report.run("STATE-02", "DEGRADED for a slow response",
                   lambda: state("slow", "DEGRADED", severity="MINOR"))
        report.run("STATE-03", "DOWN for HTTP 500",
                   lambda: state("error", "DOWN", severity="MAJOR", message="HTTP 500"))
        report.run("STATE-04", "DOWN for a refused TCP connection",
                   lambda: state("closed", "DOWN", severity="MAJOR",
                                 message="connection refused"))
        report.run("STATE-05", "DOWN for a timeout",
                   lambda: state("hang", "DOWN", severity="MAJOR", message="timeout"))
        report.run("STATE-06", "server stop gives DOWN, restart gives UP",
                   stop_and_restart_server)
        report.run("STATE-07", "pause and resume through a PV write", pause_and_resume)
        report.run("EPICS-06", "a frozen IOC is reported STALE within 5 s",
                   stale_when_frozen)
        report.run("STATE-08", "communication loss is separate from service state",
                   communication_loss_keeps_service_state)
        report.run("EPICS-04", "IOC stop is detected as disconnect", detects_disconnect)
        report.run("EPICS-05", "IOC restart reconnects with new data", recovers)
    finally:
        # Processes and servers first: a failing CA disconnect must not leak them.
        ioc.stop()
        for server in (web, flaky, tcp):
            server.stop()
        if subscriber is not None:
            subscriber.close()


def persistence(directory: Path) -> None:
    """Targets, the paused setting and incidents survive an IOC restart."""
    database = str(directory / "persist.sqlite3")
    closed = free_port()

    def start() -> StdioProcess:
        ioc = StdioProcess("pulseops.ioc", PREFIX, directory / "persist.log",
                           "--stdio", "--db", database)
        ioc.wait("ready")
        return ioc

    ioc = start()
    try:
        added = ioc.send(method="targets.add", params={"target": {
            "name": "[TEST] persist", "kind": "tcp", "host": "127.0.0.1",
            "port": closed, "intervalS": 0.3, "timeoutS": 5, "degradedMs": 500,
            "failureThreshold": 1}})
        assert added["ok"], added
        ioc.wait("incident", kind="opened")
        before = ioc.send(method="targets.list")["result"]
        history = ioc.send(method="incidents.list")["result"]
        assert ioc.close() == 0
        ioc = start()
        assert ioc.send(method="targets.list")["result"] == before
        after = ioc.send(method="incidents.list")["result"]
        assert [(i["id"], i["openedAt"]) for i in after] == [
            (i["id"], i["openedAt"]) for i in history]
    finally:
        ioc.close()


def run_app_checks(report: Report) -> None:
    """Build the app, run the Playwright tests of APP_CHECKS and map the results."""
    npm = shutil.which("npm")
    node = shutil.which("node")
    if npm is None or node is None or not (ROOT / "node_modules").is_dir():
        for check_id in APP_CHECKS:
            report.add("BLOCKED", check_id, "node_modules missing (npm run bootstrap)")
        return
    build = subprocess.run([npm, "run", "build"], cwd=ROOT, capture_output=True,
                           encoding="utf-8", errors="replace")
    if build.returncode != 0:
        print((build.stdout + build.stderr)[-2000:])
        for check_id in APP_CHECKS:
            report.add("FAIL", check_id, "npm run build failed")
        return
    result_file = ROOT / ".logs" / "smoke-playwright.json"
    result_file.unlink(missing_ok=True)
    # Whole files, not --grep: tests in a file build on each other (serial).
    specs = [spec.relative_to(ROOT).as_posix()
             for spec in sorted((ROOT / "tests" / "e2e").glob("*.spec.ts"))
             if any(i in spec.read_text(encoding="utf-8") for i in APP_CHECKS)]
    subprocess.run(
        [node, str(ROOT / "node_modules/@playwright/test/cli.js"), "test", *specs,
         "--reporter=json"],
        cwd=ROOT, capture_output=True,
        env={**os.environ, "PLAYWRIGHT_JSON_OUTPUT_NAME": str(result_file)})
    outcomes: dict[str, list[bool]] = {check_id: [] for check_id in APP_CHECKS}

    def walk(suite: dict) -> None:
        for spec in suite.get("specs", []):
            for check_id in APP_CHECKS:
                if check_id in spec["title"]:
                    outcomes[check_id].append(spec["ok"] and any(
                        r["status"] == "passed"
                        for t in spec["tests"] for r in t["results"]))
        for child in suite.get("suites", []):
            walk(child)

    if result_file.exists():
        for suite in json.loads(result_file.read_text(encoding="utf-8"))["suites"]:
            walk(suite)
    for check_id, title in APP_CHECKS.items():
        results = outcomes[check_id]
        if results and all(results):
            report.add("PASS", check_id, f"{title} ({len(results)} app tests)")
        else:
            report.add("FAIL", check_id,
                       f"{title}: {results.count(False)} failed of {len(results)} "
                       "app tests (npm run test:e2e)")


def redirect_caproto_log(path: Path) -> None:
    """Killing the IOC makes the CA client log long tracebacks for events that
    were still in flight. Keep them in a file so the check results stay readable."""
    path.parent.mkdir(exist_ok=True)
    logger = logging.getLogger("caproto")
    logger.handlers = [logging.FileHandler(path, mode="w", encoding="utf-8")]
    logger.propagate = False


def main() -> int:
    if isinstance(sys.stdout, io.TextIOWrapper):
        sys.stdout.reconfigure(encoding="utf-8")
    original = os.environ.copy()
    os.environ.update(isolated_ca_environment())
    apply_local_defaults()
    library_log = ROOT / ".logs" / "smoke-caproto.log"
    redirect_caproto_log(library_log)
    report = Report()
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as directory:
        run_checks(report, Path(directory))
        report.run("DATA-01", "targets and incident history persist in SQLite",
                   lambda: persistence(Path(directory)))
    # The app picks its own CA settings; do not hand it the private smoke ports.
    os.environ.clear()
    os.environ.update(original)
    run_app_checks(report)
    for check_id, (title, task) in NOT_IMPLEMENTED.items():
        report.add("NOT_IMPLEMENTED", check_id, f"{title} (task {task})")
    # Every id in the test plan must have produced a result.
    plan = (ROOT / "docs" / "TEST-PLAN.md").read_text(encoding="utf-8")
    planned = set(re.findall(r"\b(?:EPICS|STATE|ELEC|DATA)-\d{2}\b", plan))
    for check_id in sorted(planned - report.reported):
        report.add("FAIL", check_id, "listed in TEST-PLAN.md but never reported")
    print(f"caproto client log: {library_log.relative_to(ROOT)}")
    print("smoke: " + ", ".join(f"{k}={v}" for k, v in report.counts.items()))
    return report.exit_code()


if __name__ == "__main__":
    sys.exit(main())
