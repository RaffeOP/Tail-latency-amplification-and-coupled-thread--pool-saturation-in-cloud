#!/usr/bin/env python3
"""SLA compliance and late completion for the Phase 5 cells.

SLA compliance is goodput within the 250 ms SLA divided by the offered rate. Late completion is the
success fraction minus SLA compliance: requests that succeeded but finished after the SLA, so the
work was spent and the client was still failed. Input: results/metrics/phase5_summary.csv.
Output: results/metrics/phase5_sla_compliance.csv.
Authors: Devarsh Patel and Ranjithkumar S (SCOPE, VIT Vellore).
"""

import sys
from pathlib import Path

import pandas as pd

METRICS = Path(__file__).resolve().parent.parent / "results" / "metrics"


def main() -> int:
    frame = pd.read_csv(METRICS / "phase5_summary.csv")
    frame["sla_compliance"] = (frame.goodput_rps / frame.rate_rps).round(3)
    frame["late_completion"] = (frame.success_fraction - frame.sla_compliance).clip(lower=0).round(3)
    frame.to_csv(METRICS / "phase5_sla_compliance.csv", index=False)
    print(frame[frame.level >= 3][["fault", "controller", "level", "success_fraction", "sla_compliance", "late_completion"]].to_string(index=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
