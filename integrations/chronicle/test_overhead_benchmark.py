"""The unbiased overhead benchmark runs, replays deterministically, and makes zero real
model calls. Timing itself is not asserted (it is machine-dependent); correctness is.

Run: python -m pytest integrations/chronicle/test_overhead_benchmark.py -q
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import benchmark


def test_benchmark_runs_deterministically_with_zero_model_calls():
    # Shrink the timing loops so the test is fast; correctness is independent of them.
    benchmark.REPS = 5
    benchmark.ROUNDS = 2
    benchmark.REPLAYS = 3

    results = benchmark.run_all()

    assert {r.mas for r in results} == set(benchmark.WORKLOADS)
    assert all(r.crossings > 0 for r in results)
    assert all(r.deterministic for r in results)
    assert all(r.replay_model_calls == 0 for r in results)
