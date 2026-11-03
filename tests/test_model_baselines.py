"""Closed-form checks for M2, the LQN-style solution, and the discrete-event simulation."""

import math

import numpy as np
import pytest

from analysis_phase1 import MODEL_PARAMS
from dag_topology_builder import build_topology
from des_holding_model import HoldingSimulation, SimParams
from lqn_style_model import erlang_c, lqn_mean_response_ms
from moment_model import Moments, clark_max, propagate


def test_clark_max_of_two_standard_normals_is_exact():
    result = clark_max(Moments(0.0, 1.0), Moments(0.0, 1.0))
    assert result.mean == pytest.approx(1.0 / math.sqrt(math.pi), rel=1e-9)
    assert result.var == pytest.approx(1.0 - 1.0 / math.pi, rel=1e-9)


def test_clark_max_with_a_dominant_input_returns_it():
    result = clark_max(Moments(100.0, 1.0), Moments(0.0, 1.0))
    assert result.mean == pytest.approx(100.0)
    assert result.var == pytest.approx(1.0)


def test_erlang_c_single_server_equals_utilization():
    assert erlang_c(1, 0.6) == pytest.approx(0.6)


def test_m2_and_lqn_reduce_to_service_time_at_vanishing_load():
    graph = build_topology("chain", {"depth": 3})
    expected = 3 * MODEL_PARAMS.service_mean_ms + 2 * MODEL_PARAMS.net_hop_ms
    assert propagate(graph, 1e-6, MODEL_PARAMS)[0].mean == pytest.approx(expected, rel=1e-3)
    assert lqn_mean_response_ms(graph, 1e-6, MODEL_PARAMS)[0] == pytest.approx(expected, rel=1e-3)


def test_m2_mean_exceeds_max_of_means_under_fanout():
    graph = build_topology("scatter_gather", {"depth": 2, "fanout": 8})
    m2_mean = propagate(graph, 1e-6, MODEL_PARAMS)[0].mean
    assert m2_mean > 2 * MODEL_PARAMS.service_mean_ms + MODEL_PARAMS.net_hop_ms + 1.0


def test_simulation_light_load_matches_path_service_time():
    graph = build_topology("chain", {"depth": 2})
    params = SimParams(requests=4_000, warmup_requests=400, seed=7)
    latencies = HoldingSimulation(graph, 5.0, params).run()
    assert np.mean(latencies) == pytest.approx(20.5, rel=0.05)
