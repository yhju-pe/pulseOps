from pulseops.probes import CheckResult
from pulseops.status import Status, StatusEvaluator

FAST = CheckResult(True, 10.0, "ok")
SLOW = CheckResult(True, 900.0, "ok")
FAIL = CheckResult(False, None, "timeout")


def make() -> StatusEvaluator:
    return StatusEvaluator(degraded_ms=500, failure_threshold=3)


def test_starts_unknown():
    assert make().status is Status.UNKNOWN


def test_latency_threshold_separates_up_and_degraded():
    evaluator = make()
    assert evaluator.apply(FAST) is Status.UP
    assert evaluator.apply(SLOW) is Status.DEGRADED
    assert evaluator.apply(CheckResult(True, 500.0, "ok")) is Status.UP


def test_down_only_after_consecutive_failures():
    evaluator = make()
    assert evaluator.apply(FAIL) is Status.DEGRADED
    assert evaluator.apply(FAIL) is Status.DEGRADED
    assert evaluator.apply(FAIL) is Status.DOWN
    assert evaluator.apply(FAIL) is Status.DOWN


def test_success_resets_failure_count():
    evaluator = make()
    evaluator.apply(FAIL)
    evaluator.apply(FAIL)
    evaluator.apply(FAST)
    assert evaluator.failures == 0
    assert evaluator.apply(FAIL) is Status.DEGRADED


def test_one_success_recovers_from_down():
    evaluator = make()
    for _ in range(3):
        evaluator.apply(FAIL)
    assert evaluator.apply(FAST) is Status.UP


def test_pause_ignores_results_and_resume_returns_to_unknown():
    evaluator = make()
    evaluator.apply(FAIL)
    evaluator.pause()
    assert evaluator.apply(FAST) is Status.PAUSED
    evaluator.resume()
    assert evaluator.status is Status.UNKNOWN
    assert evaluator.failures == 0


def test_resume_does_nothing_when_not_paused():
    evaluator = make()
    evaluator.apply(FAST)
    evaluator.resume()
    assert evaluator.status is Status.UP


def test_down_stays_down_until_a_success_even_if_the_threshold_is_raised():
    evaluator = make()
    for _ in range(3):
        evaluator.apply(FAIL)
    evaluator.failure_threshold = 10
    assert evaluator.apply(FAIL) is Status.DOWN
    assert evaluator.apply(FAST) is Status.UP
    assert evaluator.apply(FAIL) is Status.DEGRADED


def test_restored_outage_is_down_on_the_first_failure():
    evaluator = make()
    evaluator.restore_outage()
    assert evaluator.status is Status.UNKNOWN
    assert evaluator.failures == 3
    evaluator.failure_threshold = 10
    assert evaluator.apply(FAIL) is Status.DOWN


def test_pause_forgets_an_outage():
    evaluator = make()
    evaluator.restore_outage()
    evaluator.pause()
    evaluator.resume()
    assert evaluator.apply(FAIL) is Status.DEGRADED
