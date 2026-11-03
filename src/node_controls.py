"""Server-side overload controls for the Phase 5 and Phase 10 runs, applied as gRPC interceptors.

The DAC-Shed variant with a client-side retry gate shares one controller instance between its
interceptor and the gate, so the gate reads the same latency gradient the controller computes.
Phase 10 adds a token-bucket retry budget, DAGOR-style and Breakwater-style admission, and two
DAC-Shed ablations: deadline budget only (no concurrency limit) and gradient limit only (no budget).
"""

from typing import Dict, List, Optional, Tuple

from baseline_controllers import BreakwaterStyleController, DagorStyleController, RetryBudgetGate
from dac_shed_interceptor import OverloadInterceptor
from mesh_config import (
    CONTROLLER_BREAKWATER,
    CONTROLLER_DACSHED,
    CONTROLLER_DACSHED_RETRY,
    CONTROLLER_DAGOR,
    CONTROLLER_DEADLINE_ONLY,
    CONTROLLER_GRADIENT_ONLY,
    CONTROLLER_RETRY_BUDGET,
    CONTROLLER_STATIC_CB,
)
from node_retry import RetryGate
from overload_controller import DacShedController, DacTuning, EnvoyStyleCircuitBreaker

NO_BUDGET_MS = 0.0


def dac_tuning(params: Dict[str, float], use_limit: bool = True) -> DacTuning:
    defaults = DacTuning()
    min_limit = params.get("dac_min_limit")
    return DacTuning(
        beta=float(params.get("dac_beta", defaults.beta)),
        theta_high=float(params.get("dac_theta_high", defaults.theta_high)),
        min_limit=int(min_limit) if min_limit is not None else None,
        use_limit=use_limit,
    )


def build_overload(controller: str, min_remaining_ms: float,
                   params: Optional[Dict[str, float]] = None) -> Tuple[List[OverloadInterceptor], Optional[object]]:
    params = params or {}
    if controller == CONTROLLER_STATIC_CB:
        return [OverloadInterceptor(EnvoyStyleCircuitBreaker(), 0.0)], None
    if controller in (CONTROLLER_DACSHED, CONTROLLER_DACSHED_RETRY):
        dacshed = DacShedController(tuning=dac_tuning(params))
        interceptors = [OverloadInterceptor(dacshed, min_remaining_ms)]
        if controller == CONTROLLER_DACSHED_RETRY:
            return interceptors, RetryGate(lambda: dacshed.gradient)
        return interceptors, None
    if controller == CONTROLLER_DEADLINE_ONLY:
        return [OverloadInterceptor(DacShedController(tuning=dac_tuning(params, use_limit=False)), min_remaining_ms)], None
    if controller == CONTROLLER_GRADIENT_ONLY:
        return [OverloadInterceptor(DacShedController(tuning=dac_tuning(params)), NO_BUDGET_MS)], None
    if controller == CONTROLLER_DAGOR:
        return [OverloadInterceptor(DagorStyleController(), 0.0)], None
    if controller == CONTROLLER_BREAKWATER:
        return [OverloadInterceptor(BreakwaterStyleController(), 0.0)], None
    if controller == CONTROLLER_RETRY_BUDGET:
        return [], RetryBudgetGate()
    return [], None
