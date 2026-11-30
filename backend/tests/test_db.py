import pytest

from pulseops.config import Target, target_from_params
from pulseops.db import Database

TARGET = Target(id="a1", name="API", kind="http", url="http://127.0.0.1:1/ok")


def test_targets_persist_across_reopen(tmp_path):
    path = str(tmp_path / "pulseops.sqlite3")
    first = Database(path)
    first.add_target(TARGET)
    first.set_enabled("a1", False)
    first.close()

    second = Database(path)
    assert second.list_targets() == [(TARGET, False)]
    second.update_target(Target(id="a1", name="새 이름", kind="tcp",
                                host="127.0.0.1", port=80))
    [(updated, enabled)] = second.list_targets()
    assert (updated.name, updated.kind, updated.url, enabled) == (
        "새 이름", "tcp", "", False)
    second.remove_target("a1")
    assert second.list_targets() == []


def test_only_one_open_incident_per_target():
    db = Database(":memory:")
    assert db.open_incident("a1", "API", "timeout", 10.0) is True
    assert db.open_incident("a1", "API", "timeout", 11.0) is False
    assert db.incident_state("a1") == "OPEN"
    assert len(db.list_incidents()) == 1


def test_acknowledgement_names_the_incident_it_saw():
    db = Database(":memory:")
    db.open_incident("a1", "API", "timeout", 10.0)
    first = db.open_incident_id("a1")
    db.close_incident("a1", "recovered", 11.0, "")
    db.open_incident("a1", "API", "timeout", 12.0)
    # A late acknowledgement of the old incident must not touch the new one.
    assert db.acknowledge("a1", 13.0, first) is False
    assert db.acknowledge("a1", 13.0, db.open_incident_id("a1")) is True
    assert db.open_incident_id("zz") == 0


def test_acknowledge_does_not_close_and_close_keeps_acknowledgement():
    db = Database(":memory:")
    db.open_incident("a1", "API", "HTTP 500", 10.0)
    assert db.acknowledge("a1", 12.0, db.open_incident_id("a1")) is True
    # The first acknowledgement is kept.
    assert db.acknowledge("a1", 13.0, db.open_incident_id("a1")) is False
    assert db.incident_state("a1") == "ACKED"
    [open_one] = db.list_incidents()
    assert (open_one["ackedAt"], open_one["closedAt"]) == (12.0, None)

    assert db.close_incident("a1", "recovered", 20.0, "HTTP 200") is True
    [closed] = db.list_incidents()
    assert closed["ackedAt"] == 12.0
    assert closed["closedAt"] == 20.0
    assert closed["closeReason"] == "recovered"
    assert db.incident_state("a1") == "NONE"


def test_recovery_without_acknowledgement_stays_unacknowledged():
    db = Database(":memory:")
    db.open_incident("a1", "API", "timeout", 10.0)
    db.close_incident("a1", "paused", 11.0, "paused")
    [incident] = db.list_incidents()
    assert incident["ackedAt"] is None
    assert incident["closeReason"] == "paused"
    assert db.acknowledge("a1", 12.0, 1) is False
    assert db.close_incident("a1", "recovered", 13.0, "") is False


def test_open_incident_survives_restart(tmp_path):
    path = str(tmp_path / "pulseops.sqlite3")
    first = Database(path)
    first.open_incident("a1", "API", "timeout", 10.0)
    first.close()
    assert Database(path).incident_state("a1") == "OPEN"


def test_unknown_close_reason_is_rejected():
    db = Database(":memory:")
    db.open_incident("a1", "API", "timeout", 10.0)
    with pytest.raises(ValueError):
        db.close_incident("a1", "whatever", 11.0, "")


PARAMS = {"name": "API", "kind": "http", "url": "https://example.com/health",
          "intervalS": 5, "timeoutS": 3, "degradedMs": 500, "failureThreshold": 3}


def test_params_become_a_target():
    target = target_from_params("a1", PARAMS)
    assert target.url == "https://example.com/health"
    assert target.failure_threshold == 3


@pytest.mark.parametrize("change", [
    {"name": "   "},
    {"name": "x" * 61},
    {"name": 5},
    {"kind": "ping"},
    {"url": "ftp://example.com"},
    {"url": "http://"},
    {"url": "http://user:secret@example.com/"},
    {"intervalS": 0},
    {"intervalS": "5"},
    {"timeoutS": 600},
    {"degradedMs": -1},
    {"failureThreshold": 1.5},
    {"failureThreshold": True},
    {"kind": "tcp", "host": "", "port": 80},
    {"kind": "tcp", "host": "127.0.0.1", "port": 70000},
    {"unexpected": 1},
])
def test_invalid_params_are_rejected(change):
    with pytest.raises(ValueError):
        target_from_params("a1", {**PARAMS, **change})
