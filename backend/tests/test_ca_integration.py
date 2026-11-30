"""End to end over real Channel Access.

A separate IOC process monitors local servers; this process subscribes with the
same Subscriber class the application uses.
"""

import json
import os
import time

import pytest
from caproto import AccessRights, CaprotoTimeoutError, ChannelType

from pulseops.pvs import system_pv, target_pv
from pulseops.subscriber import Subscriber
from support import ca_harness
from support.suspend import set_suspended
from support.target_server import TcpTarget

PREFIX = f"TEST{os.getpid()}:"
TIMEOUT = 20


def value_of(target_id, field, expected=None):
    return ca_harness.value_of(PREFIX, target_id, field, expected)


def connection_of(target_id, field, state):
    return ca_harness.connection_of(PREFIX, target_id, field, state)


@pytest.fixture(scope="module")
def tcp_target():
    """A TCP server the test can shut down and bring back on the same port."""
    server = TcpTarget()
    server.start()
    yield server
    server.stop()


@pytest.fixture(scope="module")
def system(ca_environment, tcp_target, http_url, tmp_path_factory):
    directory = tmp_path_factory.mktemp("ioc")
    config = directory / "targets.json"
    common = {"interval_s": 0.3, "timeout_s": 5, "failure_threshold": 2}
    config.write_text(json.dumps([
        {"id": "tcp", "name": "TCP 대상", "kind": "tcp", "host": "127.0.0.1",
         "port": tcp_target.port, "degraded_ms": 1000, **common},
        {"id": "slow", "name": "slow http", "kind": "http",
         "url": http_url + "/slow", "degraded_ms": 500, **common},
    ], ensure_ascii=False), encoding="utf-8")

    ioc = ca_harness.IocProcess(config, directory / "ioc.log", PREFIX)
    ioc.start()
    recorder = ca_harness.Recorder()
    subscriber = Subscriber(PREFIX, recorder)
    try:
        subscriber.start()
        try:
            recorder.wait_for(value_of("tcp", "STATE", "UP"))
        except AssertionError:
            print(ioc.log.read_text(encoding="utf-8", errors="replace"))
            raise
        yield ioc, subscriber, recorder
    finally:
        subscriber.close()
        ioc.stop()


def get_pv(subscriber, name):
    pv, = subscriber.context.get_pvs(name)
    pv.wait_for_connection(timeout=TIMEOUT)
    return pv


# The tests below share one IOC and run in file order; each leaves it healthy.

def test_discovers_targets_and_receives_utf8_text(system):
    _, _, recorder = system
    targets = recorder.wait_for(
        lambda m: m.get("pv") == system_pv(PREFIX, "TARGETS") and m["type"] == "value")
    assert json.loads(targets["value"]) == ["tcp", "slow"]
    assert recorder.wait_for(value_of("tcp", "NAME"))["value"] == "TCP 대상"


def test_monitor_pushes_every_sample_even_if_unchanged(system):
    _, _, recorder = system
    start = recorder.mark()
    stamps = set()

    def three_samples(message):
        if value_of("tcp", "STATE", "UP")(message):
            stamps.add(message["timestamp"])
        return len(stamps) >= 3

    recorder.wait_for(three_samples, since=start)


def test_fields_of_one_sample_share_a_timestamp(system):
    _, _, recorder = system
    state = recorder.wait_for(value_of("tcp", "STATE", "UP"), since=recorder.mark())
    latency = recorder.wait_for(
        lambda m: value_of("tcp", "LATENCY")(m)
        and m["timestamp"] == state["timestamp"])
    assert latency["value"] >= 0
    assert latency["severity"] == "NO_ALARM"


def test_slow_target_is_degraded_with_minor_alarm(system):
    _, _, recorder = system
    state = recorder.wait_for(value_of("slow", "STATE", "DEGRADED"))
    assert state["severity"] == "MINOR"


def test_heartbeat_increases(system):
    _, _, recorder = system
    name = system_pv(PREFIX, "HEARTBEAT")
    first = recorder.wait_for(
        lambda m: m.get("pv") == name and m["type"] == "value", since=recorder.mark())
    recorder.wait_for(
        lambda m: m.get("pv") == name and m["type"] == "value"
        and m["value"] > first["value"], since=recorder.mark())


def test_outage_and_recovery(system, tcp_target):
    _, _, recorder = system
    start = recorder.mark()
    tcp_target.stop()
    try:
        recorder.wait_for(value_of("tcp", "STATE", "DEGRADED"), since=start)
        down = recorder.wait_for(value_of("tcp", "STATE", "DOWN"), since=start)
        assert down["severity"] == "MAJOR"
        latency = recorder.wait_for(
            lambda m: value_of("tcp", "LATENCY")(m)
            and m["timestamp"] == down["timestamp"], since=start)
        assert latency["severity"] == "INVALID"
    finally:
        tcp_target.start()
    recorder.wait_for(value_of("tcp", "STATE", "UP"), since=recorder.mark())


def test_pause_and_resume_by_writing_a_pv(system):
    _, subscriber, recorder = system
    enabled = get_pv(subscriber, target_pv(PREFIX, "tcp", "ENABLED"))

    start = recorder.mark()
    enabled.write([0], wait=True, timeout=TIMEOUT)
    recorder.wait_for(value_of("tcp", "STATE", "PAUSED"), since=start)
    paused_at = recorder.mark()
    time.sleep(1.0)  # more than three check intervals
    assert not [m for m in recorder.messages[paused_at:]
                if value_of("tcp", "STATE")(m) and m["value"] != "PAUSED"]

    start = recorder.mark()
    enabled.write(["Enabled"], data_type=ChannelType.STRING, wait=True,
                  timeout=TIMEOUT)
    recorder.wait_for(value_of("tcp", "STATE", "UNKNOWN"), since=start)
    recorder.wait_for(value_of("tcp", "STATE", "UP"), since=start)


def test_state_pv_is_read_only_for_clients(system):
    _, subscriber, _ = system
    state = get_pv(subscriber, target_pv(PREFIX, "tcp", "STATE"))
    assert state.access_rights == AccessRights.READ
    # caproto sends no usable reply to a forbidden write, so the client times out.
    with pytest.raises(CaprotoTimeoutError):
        state.write(["DOWN"], data_type=ChannelType.STRING, wait=True, timeout=3)
    assert state.read(data_type=ChannelType.STRING).data[0] != b"DOWN"


def test_dropping_a_target_removes_its_subscriptions(system):
    _, subscriber, _ = system
    baseline = (len(subscriber._callbacks), len(subscriber._subscriptions))
    # The same call the TARGETS monitor makes; the real IOC list is unchanged.
    subscriber._follow_targets(["tcp", "slow", "extra"])
    assert len(subscriber._subscriptions) > baseline[1]
    # Command PVs are not monitored but are cached after the first write.
    extra = target_pv(PREFIX, "extra", "CHECK")
    subscriber._pvs[extra], = subscriber.context.get_pvs(extra)
    subscriber._follow_targets(["tcp", "slow"])
    assert (len(subscriber._callbacks), len(subscriber._subscriptions)) == baseline
    assert not [name for name in subscriber._pvs if ":extra:" in name]


def comm(state):
    return lambda m: m["type"] == "comm" and m["state"] == state


def test_frozen_ioc_is_stale_while_still_connected(system):
    ioc, _, recorder = system
    recorder.wait_for(comm("CONNECTED"))
    start = recorder.mark()
    frozen_at = time.monotonic()
    set_suspended(ioc.process.pid, True)
    try:
        recorder.wait_for(comm("STALE"), since=start, timeout=10)
        assert time.monotonic() - frozen_at <= 5
        during = recorder.messages[start:]
        # Still connected, and the service state was neither changed nor cleared.
        assert not [m for m in during if m.get("state") == "disconnected"]
        assert not [m for m in during if value_of("tcp", "STATE")(m)]
    finally:
        set_suspended(ioc.process.pid, False)
    recorder.wait_for(comm("CONNECTED"), since=start)


def test_ioc_crash_is_detected_and_subscriptions_recover(system):
    ioc, _, recorder = system
    start = recorder.mark()
    ioc.stop()
    recorder.wait_for(connection_of("tcp", "STATE", "disconnected"), since=start)
    recorder.wait_for(comm("DISCONNECTED"), since=start)

    start = recorder.mark()
    ioc.start()
    recorder.wait_for(connection_of("tcp", "STATE", "connected"),
                      since=start, timeout=40)
    recorder.wait_for(comm("CONNECTED"), since=start, timeout=40)
    after = recorder.messages[start:]
    beats = [i for i, m in enumerate(after)
             if m.get("pv") == system_pv(PREFIX, "HEARTBEAT") and m["type"] == "value"]
    confirmed = next(i for i, m in enumerate(after) if comm("CONNECTED")(m))
    # Not before the restarted IOC proved it is alive with a changing heartbeat.
    assert len([i for i in beats if i < confirmed]) >= 2
    # No re-subscribe in our code: caproto restores the monitors itself.
    recorder.wait_for(value_of("tcp", "STATE", "UP"), since=start, timeout=40)
