"""M2: moment-propagating closed form for the coupled holding-time network.

M0 replaces the slowest child by the largest child mean and maps the root mean to a quantile with the
local service SCV. Both choices bias the result: the mean of a maximum exceeds the maximum of the means,
and the spread of a path is not the spread of one vertex. M2 carries the mean and the variance of every
vertex's response time through the graph:

  R_v = W_v + s_v + M_v,  with the three terms treated as independent,
  M_v = max over children u of (delta + R_u), each child approximated as normal and the maximum taken
        with Clark's (1961) exact first two moments of the maximum of two normals, applied pairwise,
  W_v from the same Sakasegawa-type mean as M0, but with the holding-time SCV of S_v = s_v + M_v rather
        than the local service SCV; the wait is an atom at zero plus an exponential tail whose mass is
        the M/M/m Erlang-C probability, which fixes its second moment.

The root quantile is the lognormal quantile matched to the propagated mean and variance. M2 has no
fitted parameter; every input is a configuration value of the testbed. It was frozen on 2026-11-02,
before any Phase 8 run was accepted, so Phase 8 is an out-of-sample test of it.
Authors: Devarsh Patel and Ranjithkumar S (SCOPE, VIT Vellore).
"""

import math
from dataclasses import dataclass
from typing import Dict, Tuple

import networkx as nx

from analytical_dag_model import PERCENTILE_Z, ModelParams, sakasegawa_wait_ms, service_scv, visit_counts
from lqn_style_model import erlang_c

MS_PER_S = 1000.0
MAX_UTILIZATION = 0.999
SQRT_TWO_PI = math.sqrt(2.0 * math.pi)


@dataclass(frozen=True)
class Moments:
    mean: float
    var: float


def _phi(x: float) -> float:
    return math.exp(-0.5 * x * x) / SQRT_TWO_PI


def _cdf(x: float) -> float:
    return 0.5 * (1.0 + math.erf(x / math.sqrt(2.0)))


def clark_max(a: Moments, b: Moments) -> Moments:
    """Mean and variance of max(X, Y) for independent normals X, Y (Clark, 1961)."""
    theta = math.sqrt(max(a.var + b.var, 1e-12))
    alpha = (a.mean - b.mean) / theta
    first = a.mean * _cdf(alpha) + b.mean * _cdf(-alpha) + theta * _phi(alpha)
    second = ((a.mean ** 2 + a.var) * _cdf(alpha) + (b.mean ** 2 + b.var) * _cdf(-alpha)
              + (a.mean + b.mean) * theta * _phi(alpha))
    return Moments(first, max(second - first * first, 0.0))


def waiting_moments(rate_rps: float, hold: Moments, servers: int, ca2: float) -> Moments:
    hold_scv = hold.var / (hold.mean ** 2)
    offered = rate_rps * hold.mean / MS_PER_S
    rho = min(offered / servers, MAX_UTILIZATION)
    mean = sakasegawa_wait_ms(rho, servers, ca2, hold_scv, hold.mean)
    wait_prob = max(erlang_c(servers, offered), 1e-9)
    tail_mean = mean / wait_prob
    return Moments(mean, 2.0 * wait_prob * tail_mean * tail_mean - mean * mean)


def propagate(graph: nx.DiGraph, root_rate_rps: float, params: ModelParams) -> Dict[int, Moments]:
    visits = visit_counts(graph)
    local = Moments(params.service_mean_ms, service_scv(params.service_sigma) * params.service_mean_ms ** 2)
    response: Dict[int, Moments] = {}
    for node in reversed(list(nx.topological_sort(graph))):
        children = sorted(graph.successors(node))
        downstream = Moments(0.0, 0.0)
        for index, child in enumerate(children):
            arrival = Moments(params.net_hop_ms + response[child].mean, response[child].var)
            downstream = arrival if index == 0 else clark_max(downstream, arrival)
        hold = Moments(local.mean + downstream.mean, local.var + downstream.var)
        wait = waiting_moments(root_rate_rps * visits[node], hold, params.pool_size, params.arrival_scv)
        response[node] = Moments(hold.mean + wait.mean, hold.var + wait.var)
    return response


def root_quantile_ms(graph: nx.DiGraph, root_rate_rps: float, params: ModelParams, prob: float) -> Tuple[float, Moments]:
    root = next(iter(nx.topological_sort(graph)))
    moments = propagate(graph, root_rate_rps, params)[root]
    sigma_sq = math.log(1.0 + moments.var / moments.mean ** 2)
    mu = math.log(moments.mean) - 0.5 * sigma_sq
    return math.exp(mu + math.sqrt(sigma_sq) * PERCENTILE_Z[prob]), moments
