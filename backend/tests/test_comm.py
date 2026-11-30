from pulseops.comm import CommMonitor, CommState


class Clock:
    def __init__(self):
        self.now = 100.0

    def __call__(self):
        return self.now


def make():
    clock = Clock()
    return CommMonitor(stale_after_s=3.0, clock=clock), clock


def connected_and_confirmed():
    monitor, clock = make()
    monitor.connection(True)
    monitor.heartbeat(7)
    clock.now += 1
    monitor.heartbeat(8)
    return monitor, clock


def test_starts_disconnected():
    monitor, _ = make()
    assert monitor.evaluate() is CommState.DISCONNECTED


def test_first_value_after_connect_is_not_proof_of_life():
    # A frozen IOC still answers a new subscription with its old value.
    monitor, _ = make()
    monitor.connection(True)
    monitor.heartbeat(7)
    assert monitor.evaluate() is CommState.DISCONNECTED


def test_changing_heartbeat_confirms_connection():
    monitor, _ = connected_and_confirmed()
    assert monitor.evaluate() is CommState.CONNECTED


def test_stopped_heartbeat_becomes_stale_after_threshold():
    monitor, clock = connected_and_confirmed()
    clock.now += 2.9
    assert monitor.evaluate() is CommState.CONNECTED
    clock.now += 0.2
    assert monitor.evaluate() is CommState.STALE


def test_repeated_value_does_not_refresh():
    monitor, clock = connected_and_confirmed()
    clock.now += 4
    monitor.heartbeat(8)
    assert monitor.evaluate() is CommState.STALE


def test_heartbeat_resuming_recovers():
    monitor, clock = connected_and_confirmed()
    clock.now += 10
    monitor.heartbeat(9)
    assert monitor.evaluate() is CommState.CONNECTED


def test_connected_but_never_changing_is_stale():
    monitor, clock = make()
    monitor.connection(True)
    monitor.heartbeat(7)
    clock.now += 3.1
    assert monitor.evaluate() is CommState.STALE


def test_disconnect_wins_and_needs_new_proof_after_reconnect():
    monitor, _ = connected_and_confirmed()
    monitor.connection(False)
    assert monitor.evaluate() is CommState.DISCONNECTED
    monitor.connection(True)
    monitor.heartbeat(100)
    assert monitor.evaluate() is CommState.DISCONNECTED
    monitor.heartbeat(101)
    assert monitor.evaluate() is CommState.CONNECTED
