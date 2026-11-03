"""Layered (LQN-style) mean-value solution of the call graph, used as a comparison baseline.

Each vertex is a task with m threads. As in the open-arrival layered solution of the Method of Layers
(Rolia and Sevcik, 1995) and LQNS (Franks et al., 2009), a task's service time is its own work plus the
time its thread is blocked on synchronous calls to lower tasks, and each task is solved as a
multiserver queue with that holding time. Here the queue is M/M/m with the exact Erlang-C waiting
time, and a parallel fan-out blocks for the slowest child, approximated by the largest child mean.
The solution gives mean response times only.
Authors: Devarsh Patel and Ranjithkumar S (SCOPE, VIT Vellore).
"""

import math
from typing import Dict

import networkx as nx

from analytical_dag_model import ModelParams, visit_counts

MS_PER_S = 1000.0
MAX_UTILIZATION = 0.999


def erlang_c(servers: int, offered_erlangs: float) -> float:
    """Probability that an arrival waits in an M/M/m queue with the given offered load."""
    rho = min(offered_erlangs / servers, MAX_UTILIZATION)
    offered = rho * servers
    term = 1.0
    total = 1.0
    for k in range(1, servers):
        term *= offered / k
        total += term
    top = term * offered / servers / (1.0 - rho)
    return top / (total + top)


def lqn_mean_response_ms(graph: nx.DiGraph, root_rate_rps: float, params: ModelParams) -> Dict[int, float]:
    visits = visit_counts(graph)
    response: Dict[int, float] = {}
    for node in reversed(list(nx.topological_sort(graph))):
        children = list(graph.successors(node))
        blocked_ms = max((params.net_hop_ms + response[child] for child in children), default=0.0)
        hold_ms = params.service_mean_ms + blocked_ms
        offered = root_rate_rps * visits[node] * hold_ms / MS_PER_S
        rho = min(offered / params.pool_size, MAX_UTILIZATION)
        wait_ms = erlang_c(params.pool_size, offered) * hold_ms / (params.pool_size * (1.0 - rho))
        response[node] = hold_ms + wait_ms
    return response
