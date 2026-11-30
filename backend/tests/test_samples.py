from pulseops.samples import SampleAssembler


def feed(assembler, timestamp, state="UP", severity="NO_ALARM",
         order=("LATENCY", "FAILS", "MESSAGE", "STATE")):
    values = {"LATENCY": 12.5, "FAILS": 0, "MESSAGE": "HTTP 200", "STATE": state}
    return [assembler.add("a", field, values[field],
                          severity if field == "LATENCY" else "NO_ALARM", timestamp)
            for field in order]


def test_sample_is_emitted_once_all_fields_arrived():
    results = feed(SampleAssembler(), 1.0)
    assert results[:3] == [None, None, None]
    assert results[3] == {"targetId": "a", "state": "UP", "latencyMs": 12.5,
                          "fails": 0, "message": "HTTP 200", "timestamp": 1.0}


def test_order_does_not_matter():
    results = feed(SampleAssembler(), 1.0,
                   order=("STATE", "MESSAGE", "LATENCY", "FAILS"))
    assert results[-1]["state"] == "UP"


def test_invalid_latency_is_no_measurement():
    results = feed(SampleAssembler(), 1.0, state="DOWN", severity="INVALID")
    assert results[-1]["latencyMs"] is None


def test_fields_of_different_checks_are_never_mixed():
    assembler = SampleAssembler()
    assert assembler.add("a", "STATE", "UP", "NO_ALARM", 2.0) is None
    # Leftovers of an older check arrive late and must not complete the newer one.
    for field in ("LATENCY", "FAILS", "MESSAGE"):
        assert assembler.add("a", field, 1, "NO_ALARM", 1.0) is None
    results = feed(assembler, 2.0, order=("LATENCY", "FAILS", "MESSAGE"))
    assert results[-1]["timestamp"] == 2.0


def test_targets_are_independent():
    assembler = SampleAssembler()
    assembler.add("a", "STATE", "UP", "NO_ALARM", 1.0)
    for field in ("LATENCY", "FAILS", "MESSAGE"):
        assert assembler.add("b", field, 1, "NO_ALARM", 1.0) is None
