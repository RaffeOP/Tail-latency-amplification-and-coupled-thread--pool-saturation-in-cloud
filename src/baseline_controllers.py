"""Revision baselines for Phase 10: retry budget, DAGOR-style and Breakwater-style admission.

RetryBudgetGate follows gRPC retry throttling (gRFC A6): a token bucket of max_tokens that loses one
token per failed attempt and gains token_ratio per success; a retry is allowed only while the bucket
holds more than half of max_tokens.

DagorStyleController follows DAGOR's overload detection and admission (Zhou et al., SoCC 2018) without
business priorities: each request's user priority is a hash of its request id, so the same request has
the same priority at every hop. A window of WINDOW_S seconds or WINDOW_REQUESTS requests ends early;
if its mean queueing time exceeds the threshold the admission level falls by ALPHA of the admitted
share, otherwise it rises by BETA. The collaborative upstream check of DAGOR is not implemented.

BreakwaterStyleController is the server half of Breakwater (Cho et al., OSDI 2020): a credit pool
that grows additively while the measured queueing delay is below its target and shrinks
multiplicatively in proportion to the overshoot. Clients do not hold credits here, so a request that
finds no credit is rejected at the server, which corresponds to Breakwater's drop path.
Authors: Devarsh Patel and Ranjithkumar S (SCOPE, VIT Vellore).
"""

import hashlib
import threading
import time

from node_common import STATUS_OK
from node_wire import CallResult
from overload_controller import ADMITTED, Admission, OverloadController

NS_PER_MS = 1_000_000

RETRY_MAX_TOKENS = 10.0
RETRY_TOKEN_RATIO = 0.1

DAGOR_PRIORITY_LEVELS = 128
DAGOR_QUEUE_THRESHOLD_MS = 20.0
DAGOR_WINDOW_S = 1.0
DAGOR_WINDOW_REQUESTS = 2000
DAGOR_ALPHA = 0.05
DAGOR_BETA = 0.01

BREAKWATER_TARGET_DELAY_MS = 10.0
BREAKWATER_INITIAL_CREDITS = 16.0
BREAKWATER_MIN_CREDITS = 1.0
BREAKWATER_MAX_CREDITS = 128.0
BREAKWATER_ADDITIVE = 1.0
BREAKWATER_BETA = 0.5
BREAKWATER_MAX_DECREASE = 0.5
BREAKWATER_WINDOW_S = 0.05


class RetryBudgetGate:
    """Token-bucket retry throttling; observe() is called after every attempt."""

    def __init__(self, max_tokens: float = RETRY_MAX_TOKENS, token_ratio: float = RETRY_TOKEN_RATIO):
        self._max_tokens = max_tokens
        self._token_ratio = token_ratio
        self._tokens = max_tokens
        self._lock = threading.Lock()

    def observe(self, result: CallResult) -> None:
        succeeded = result.response is not None and result.response.status_code == STATUS_OK
        with self._lock:
            if succeeded:
                self._tokens = min(self._max_tokens, self._tokens + self._token_ratio)
            else:
                self._tokens = max(0.0, self._tokens - 1.0)

    def allows_retry(self, attempt: int, result: CallResult, deadline_ns: int, child_floor_ms: float) -> bool:
        with self._lock:
            return self._tokens > self._max_tokens / 2.0


def request_priority(request_id: str) -> int:
    digest = hashlib.blake2s(request_id.encode(), digest_size=2).digest()
    return int.from_bytes(digest, "big") % DAGOR_PRIORITY_LEVELS


class DagorStyleController(OverloadController):
    def __init__(self, threshold_ms: float = DAGOR_QUEUE_THRESHOLD_MS):
        self._threshold_ms = threshold_ms
        self._lock = threading.Lock()
        self._admit_share = 1.0
        self._queue_sum_ms = 0.0
        self._queue_count = 0
        self._window_started = time.monotonic()

    @property
    def admission_level(self) -> int:
        return int(round(self._admit_share * DAGOR_PRIORITY_LEVELS))

    def admit_request(self, request_id: str, queueing_ms: float) -> Admission:
        with self._lock:
            self._queue_sum_ms += queueing_ms
            self._queue_count += 1
            self._maybe_adjust_locked()
            if request_priority(request_id) >= self.admission_level:
                return Admission(False, "DAGOR_ADMISSION_LEVEL")
            return ADMITTED

    def _maybe_adjust_locked(self) -> None:
        elapsed = time.monotonic() - self._window_started
        if elapsed < DAGOR_WINDOW_S and self._queue_count < DAGOR_WINDOW_REQUESTS:
            return
        mean_ms = self._queue_sum_ms / max(1, self._queue_count)
        if mean_ms > self._threshold_ms:
            self._admit_share = max(1.0 / DAGOR_PRIORITY_LEVELS, self._admit_share * (1.0 - DAGOR_ALPHA))
        else:
            self._admit_share = min(1.0, self._admit_share * (1.0 + DAGOR_BETA))
        self._queue_sum_ms = 0.0
        self._queue_count = 0
        self._window_started = time.monotonic()


class BreakwaterStyleController(OverloadController):
    def __init__(self, target_ms: float = BREAKWATER_TARGET_DELAY_MS):
        self._target_ms = target_ms
        self._lock = threading.Lock()
        self._credits = BREAKWATER_INITIAL_CREDITS
        self._in_flight = 0
        self._window_max_ms = 0.0
        self._window_started = time.monotonic()

    @property
    def credits(self) -> float:
        with self._lock:
            return self._credits

    def admit_request(self, request_id: str, queueing_ms: float) -> Admission:
        with self._lock:
            self._window_max_ms = max(self._window_max_ms, queueing_ms)
            self._maybe_adjust_locked()
            if self._in_flight >= int(self._credits):
                return Admission(False, "BREAKWATER_NO_CREDIT")
            self._in_flight += 1
            return ADMITTED

    def complete(self, latency_ms: float, failed: bool) -> None:
        with self._lock:
            self._in_flight = max(0, self._in_flight - 1)

    def _maybe_adjust_locked(self) -> None:
        if time.monotonic() - self._window_started < BREAKWATER_WINDOW_S:
            return
        delay = self._window_max_ms
        if delay <= self._target_ms:
            self._credits = min(BREAKWATER_MAX_CREDITS, self._credits + BREAKWATER_ADDITIVE)
        else:
            overshoot = (delay - self._target_ms) / self._target_ms
            factor = max(1.0 - BREAKWATER_MAX_DECREASE, 1.0 - BREAKWATER_BETA * overshoot)
            self._credits = max(BREAKWATER_MIN_CREDITS, self._credits * factor)
        self._window_max_ms = 0.0
        self._window_started = time.monotonic()
