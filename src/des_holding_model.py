"""Discrete-event simulation of the coupled holding-time network under the model's own assumptions.

Each vertex has m FIFO worker slots. A call takes a slot, runs its lognormal local work, then calls
all children in parallel (each call adds the hop cost delta on the request path) and keeps the slot
until the slowest child returns. Root arrivals are Poisson. Nothing else is modeled: no CPU
contention, no interpreter lock, no RPC framing cost. The simulation therefore isolates what the
closed-form recursion approximates (the waiting-time formula, the max of means, the arrival process
at shared vertices) from what the testbed adds beyond the model's assumptions.
Authors: Devarsh Patel and Ranjithkumar S (SCOPE, VIT Vellore).
"""

import heapq
import math
from collections import deque
from dataclasses import dataclass
from typing import Callable, Dict, List

import networkx as nx
import numpy as np

MS_PER_S = 1000.0


@dataclass(frozen=True)
class SimParams:
    pool_size: int = 8
    service_mean_ms: float = 10.0
    service_sigma: float = 0.5
    net_hop_ms: float = 0.5
    requests: int = 60_000
    warmup_requests: int = 6_000
    seed: int = 20261102


class _Vertex:
    __slots__ = ("free", "queue", "children")

    def __init__(self, servers: int, children: List[int]):
        self.free = servers
        self.queue: deque = deque()
        self.children = children


class HoldingSimulation:
    def __init__(self, graph: nx.DiGraph, rate_rps: float, params: SimParams):
        self._params = params
        self._rate_per_ms = rate_rps / MS_PER_S
        self._rng = np.random.default_rng(params.seed)
        self._mu = math.log(params.service_mean_ms) - 0.5 * params.service_sigma ** 2
        self._vertices = {v: _Vertex(params.pool_size, sorted(graph.successors(v))) for v in graph.nodes()}
        self._root = next(iter(nx.topological_sort(graph)))
        self._events: list = []
        self._sequence = 0
        self._service_buffer = np.empty(0)
        self._service_index = 0

    def _service_ms(self) -> float:
        if self._service_index >= self._service_buffer.size:
            self._service_buffer = self._rng.lognormal(self._mu, self._params.service_sigma, 65_536)
            self._service_index = 0
        value = self._service_buffer[self._service_index]
        self._service_index += 1
        return float(value)

    def _schedule(self, time_ms: float, action: Callable[[float], None]) -> None:
        self._sequence += 1
        heapq.heappush(self._events, (time_ms, self._sequence, action))

    def _arrive(self, vertex: int, now: float, done: Callable[[float], None]) -> None:
        node = self._vertices[vertex]
        if node.free > 0:
            node.free -= 1
            self._start(vertex, now, done)
        else:
            node.queue.append(done)

    def _start(self, vertex: int, now: float, done: Callable[[float], None]) -> None:
        self._schedule(now + self._service_ms(), lambda t: self._after_work(vertex, t, done))

    def _after_work(self, vertex: int, now: float, done: Callable[[float], None]) -> None:
        children = self._vertices[vertex].children
        if not children:
            self._finish(vertex, now, done)
            return
        pending = [len(children)]

        def child_done(t: float) -> None:
            pending[0] -= 1
            if pending[0] == 0:
                self._finish(vertex, t, done)

        hop = self._params.net_hop_ms
        for child in children:
            self._schedule(now + hop, lambda t, c=child: self._arrive(c, t, child_done))

    def _finish(self, vertex: int, now: float, done: Callable[[float], None]) -> None:
        node = self._vertices[vertex]
        if node.queue:
            self._start(vertex, now, node.queue.popleft())
        else:
            node.free += 1
        done(now)

    def run(self) -> np.ndarray:
        """Returns the end-to-end latencies (ms) of the measured root requests."""
        params = self._params
        gaps = self._rng.exponential(1.0 / self._rate_per_ms, params.requests)
        arrivals = np.cumsum(gaps)
        latencies = np.full(params.requests, np.nan)
        for index, arrival in enumerate(arrivals):
            def record(t: float, i=index, a=arrival) -> None:
                latencies[i] = t - a
            self._schedule(float(arrival), lambda t, r=record: self._arrive(self._root, t, r))
        while self._events:
            time_ms, _, action = heapq.heappop(self._events)
            action(time_ms)
        return latencies[params.warmup_requests:]


def simulate_quantiles(graph: nx.DiGraph, rate_rps: float, params: SimParams,
                       probs=(0.5, 0.99, 0.999)) -> Dict[float, float]:
    latencies = HoldingSimulation(graph, rate_rps, params).run()
    return {prob: float(np.quantile(latencies, prob)) for prob in probs}
