"""The two processes the Electron app starts, driven over stdin/stdout.

Real IOC and bridge processes, real Channel Access, real SQLite file.
"""

import os

import pytest

from support import ca_harness

PREFIX = f"APP{os.getpid()}:"


@pytest.fixture
def start(ca_environment, tmp_path):
    started: list[ca_harness.StdioProcess] = []

    def factory(kind: str, db: str = "app.sqlite3") -> ca_harness.StdioProcess:
        if kind == "ioc":
            process = ca_harness.StdioProcess(
                "pulseops.ioc", PREFIX, tmp_path / "ioc.log", "--stdio",
                "--db", str(tmp_path / db))
        else:
            process = ca_harness.StdioProcess(
                "pulseops.bridge", PREFIX, tmp_path / "bridge.log")
        started.append(process)
        return process

    yield factory
    for process in started:
        if process.process.poll() is None:
            process.process.kill()
            process.process.wait(10)


def tcp_params(port: int, name: str = "대상") -> dict:
    return {"name": name, "kind": "tcp", "host": "127.0.0.1", "port": port,
            "intervalS": 0.3, "timeoutS": 5, "degradedMs": 1000,
            "failureThreshold": 2}


def test_add_monitor_command_and_remove(start, tcp_port):
    ioc = start("ioc")
    ioc.wait("ready")
    bridge = start("bridge")
    bridge.wait("comm", state="CONNECTED")

    rejected = ioc.send(method="targets.add",
                        params={"target": {**tcp_params(tcp_port), "port": 0}})
    assert not rejected["ok"] and "port" in rejected["error"]

    added = ioc.send(method="targets.add", params={"target": tcp_params(tcp_port)})
    target = added["result"]
    # A PV created while the server runs reaches the already running bridge.
    assert bridge.sample(target, "UP")["latencyMs"] >= 0

    since = bridge.messages.mark()
    assert bridge.send(targetId=target, command="pause")["ok"]
    bridge.sample(target, "PAUSED", since)
    since = bridge.messages.mark()
    assert bridge.send(targetId=target, command="resume")["ok"]
    bridge.sample(target, "UP", since)
    assert not bridge.send(targetId="nope", command="pause")["ok"]
    assert not bridge.send(targetId=target, command="explode")["ok"]

    since = bridge.messages.mark()
    changed = {**tcp_params(tcp_port, "새 이름"), "intervalS": 60}
    assert ioc.send(method="targets.update",
                    params={"id": target, "target": changed})["ok"]
    listed = ioc.send(method="targets.list")["result"]
    assert [(t["name"], t["enabled"]) for t in listed] == [("새 이름", True)]
    # With a 60 s interval a new sample can only come from the "check" command.
    bridge.sample(target, "UP", since)
    since = bridge.messages.mark()
    assert bridge.send(targetId=target, command="check")["ok"]
    bridge.sample(target, "UP", since)

    assert ioc.send(method="targets.remove", params={"id": target})["ok"]
    assert ioc.send(method="targets.list")["result"] == []
    assert not bridge.send(targetId=target, command="pause")["ok"]
    assert not [m for m in ioc.messages.messages + bridge.messages.messages
                if m["type"] == "garbage"]
    assert ioc.close() == 0
    assert bridge.close() == 0


def test_incident_acknowledge_recover_and_persist(start):
    from support.target_server import TcpTarget

    server = TcpTarget()
    ioc = start("ioc")
    ioc.wait("ready")
    bridge = start("bridge")
    bridge.wait("comm", state="CONNECTED")
    target = ioc.send(method="targets.add",
                      params={"target": tcp_params(server.port)})["result"]

    opened = ioc.wait("incident", kind="opened", targetId=target)
    assert opened["message"] == "connection refused"
    bridge.wait("incidentState", targetId=target, incident="OPEN")
    bridge.sample(target, "DOWN")

    since = bridge.messages.mark()
    assert bridge.send(targetId=target, command="ack")["ok"]
    bridge.wait("incidentState", since, targetId=target, incident="ACKED")
    [incident] = ioc.send(method="incidents.list")["result"]
    assert incident["ackedAt"] is not None and incident["closedAt"] is None
    bridge.sample(target, "DOWN", since)  # acknowledging is not recovery

    # Restart the IOC while the incident is open: it continues, no duplicate.
    assert ioc.close() == 0
    bridge.wait("comm", since, state="DISCONNECTED")
    since = bridge.messages.mark()
    ioc = start("ioc")
    ioc.wait("ready")
    bridge.wait("comm", since, state="CONNECTED")
    bridge.sample(target, "DOWN", since)
    assert len(ioc.send(method="incidents.list")["result"]) == 1

    server.start()
    try:
        ioc.wait("incident", kind="recovered", targetId=target)
        bridge.wait("incidentState", since, targetId=target, incident="NONE")
        bridge.sample(target, "UP", since)
    finally:
        server.stop()
    # Failing again opens a new incident; pausing ends it without "recovered".
    since = ioc.messages.mark()
    ioc.wait("incident", since, kind="opened", targetId=target)
    assert bridge.send(targetId=target, command="pause")["ok"]
    ioc.wait("incident", since, kind="paused", targetId=target)

    assert ioc.close() == 0
    ioc = start("ioc")
    ioc.wait("ready")
    history = ioc.send(method="incidents.list")["result"]
    assert [i["closeReason"] for i in history] == ["paused", "recovered"]
    assert history[1]["ackedAt"] is not None and history[0]["ackedAt"] is None
    # The paused setting survived the restart.
    assert ioc.send(method="targets.list")["result"][0]["enabled"] is False


def test_deleting_a_failing_target_closes_its_incident(start, closed_port):
    ioc = start("ioc")
    ioc.wait("ready")
    target = ioc.send(method="targets.add",
                      params={"target": tcp_params(closed_port)})["result"]
    ioc.wait("incident", kind="opened", targetId=target)
    assert ioc.send(method="targets.remove", params={"id": target})["ok"]
    [incident] = ioc.send(method="incidents.list")["result"]
    assert incident["closeReason"] == "deleted"
    assert incident["targetName"] == "대상"


def test_second_ioc_on_the_same_port_is_refused(start):
    first = start("ioc")
    first.wait("ready")
    second = start("ioc", db="second.sqlite3")
    fatal = second.wait("fatal")
    assert "in use" in fatal["error"]
    assert second.process.wait(10) == 1


def test_open_incident_continues_as_down_after_restart(start, closed_port):
    ioc = start("ioc")
    ioc.wait("ready")
    target = ioc.send(method="targets.add", params={"target": {
        **tcp_params(closed_port), "failureThreshold": 3}})["result"]
    ioc.wait("incident", kind="opened", targetId=target)
    assert ioc.close() == 0
    bridge = start("bridge")
    ioc = start("ioc")
    ioc.wait("ready")
    bridge.wait("comm", state="CONNECTED")
    bridge.sample(target, "DOWN")
    # Never reported as a retry while the incident is open.
    assert not [m for m in bridge.messages.messages
                if m["type"] == "sample" and m["sample"]["state"] == "DEGRADED"]

    # Raising the threshold during the outage does not downgrade the state.
    since = bridge.messages.mark()
    assert ioc.send(method="targets.update", params={"id": target, "target": {
        **tcp_params(closed_port), "failureThreshold": 20}})["ok"]
    assert bridge.send(targetId=target, command="check")["ok"]
    bridge.sample(target, "DOWN", since)
    assert not [m for m in bridge.messages.messages[since:]
                if m["type"] == "sample" and m["sample"]["state"] == "DEGRADED"]


def test_paused_target_has_no_open_incident_after_restart(start, tmp_path,
                                                          closed_port):
    from pulseops.config import target_from_params
    from pulseops.db import Database

    # The state a crash between "pause" and "close incident" would leave behind.
    db = Database(str(tmp_path / "app.sqlite3"))
    db.add_target(target_from_params("p1", tcp_params(closed_port)), enabled=False)
    db.open_incident("p1", "대상", "timeout", 10.0)
    db.close()
    ioc = start("ioc")
    ioc.wait("ready")
    [incident] = ioc.send(method="incidents.list")["result"]
    assert incident["closeReason"] == "paused"
