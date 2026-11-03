"""Behavior of the Phase 10 baselines and the DAC-Shed ablations."""

import time

import mesh_service_pb2 as pb
from baseline_controllers import (
    DAGOR_PRIORITY_LEVELS,
    BreakwaterStyleController,
    DagorStyleController,
    RetryBudgetGate,
    request_priority,
)
from node_common import STATUS_FAILED, STATUS_OK
from node_wire import CallResult
from overload_controller import DacShedController, DacTuning

FAR_DEADLINE_NS = 0


def result(status):
    return CallResult(pb.HopResponse(status_code=status), -1, -1, -1)


def test_retry_budget_blocks_after_sustained_failures():
    gate = RetryBudgetGate(max_tokens=10, token_ratio=0.1)
    assert gate.allows_retry(0, result(STATUS_FAILED), FAR_DEADLINE_NS, 0.0)
    for _ in range(5):
        gate.observe(result(STATUS_FAILED))
    assert not gate.allows_retry(0, result(STATUS_FAILED), FAR_DEADLINE_NS, 0.0)


def test_retry_budget_refills_on_success():
    gate = RetryBudgetGate(max_tokens=10, token_ratio=0.1)
    for _ in range(5):
        gate.observe(result(STATUS_FAILED))
    for _ in range(20):
        gate.observe(result(STATUS_OK))
    assert gate.allows_retry(0, result(STATUS_FAILED), FAR_DEADLINE_NS, 0.0)


def test_request_priority_is_stable_and_in_range():
    assert request_priority("req-17") == request_priority("req-17")
    assert all(0 <= request_priority(f"r{i}") < DAGOR_PRIORITY_LEVELS for i in range(500))


def test_dagor_sheds_when_queueing_exceeds_threshold(monkeypatch):
    controller = DagorStyleController(threshold_ms=20.0)
    clock = [0.0]
    monkeypatch.setattr(time, "monotonic", lambda: clock[0])
    controller._window_started = 0.0
    for window in range(40):
        clock[0] = window * 1.01 + 1.0
        controller.admit_request("x", 100.0)
    admitted = sum(controller.admit_request(f"r{i}", 0.0).admitted for i in range(1000))
    assert admitted < 400


def test_dagor_admits_everything_when_queues_are_short():
    controller = DagorStyleController(threshold_ms=20.0)
    assert all(controller.admit_request(f"r{i}", 1.0).admitted for i in range(500))


def test_breakwater_cuts_credits_on_delay_overshoot(monkeypatch):
    controller = BreakwaterStyleController(target_ms=10.0)
    clock = [0.0]
    monkeypatch.setattr(time, "monotonic", lambda: clock[0])
    controller._window_started = 0.0
    before = controller.credits
    for window in range(1, 6):
        clock[0] = window * 0.06
        decision = controller.admit_request("x", 40.0)
        if decision.admitted:
            controller.complete(1.0, False)
    assert controller.credits < before


def test_deadline_only_has_no_concurrency_limit():
    controller = DacShedController(tuning=DacTuning(use_limit=False))
    assert all(controller.admit(FAR_DEADLINE_NS, 0.0).admitted for _ in range(1000))


def test_default_tuning_keeps_campaign_limit():
    controller = DacShedController()
    decisions = [controller.admit(FAR_DEADLINE_NS, 0.0).admitted for _ in range(20)]
    assert sum(decisions) == 16
