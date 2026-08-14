"""Unbiased recording-overhead and determinism measurement for Chronicle, run on the
neutral testbench MAS (which imports nothing from Chronicle).

Because the workload does not know Chronicle exists (a CI test enforces that), the
overhead measured here cannot be tuned to flatter the tool. This is the number to cite
for recording overhead on a realistic multi-agent system, alongside the fault-detection
numbers from Chronicle's own incident benchmark.

    python integrations/chronicle/benchmark.py
    python integrations/chronicle/benchmark.py --json out.json --tex table.tex

Reports, for each MAS:
- recording overhead (in-memory) in microseconds per crossing and as a fraction of a
  typical model call,
- deterministic replay (N replays reproduce the run) with zero real model calls.
"""

from __future__ import annotations

import argparse
import json
import statistics
import sys
import tempfile
from dataclasses import asdict, dataclass
from pathlib import Path
from time import perf_counter

sys.path.insert(0, str(Path(__file__).resolve().parent))

import chronicle
from chronicle import ReplayPlan
from chronicle_client import ChronicleClient

from testbench.core import LLMClient, ModelResponse, RunConfig, make_client
from testbench.evaluator_optimizer.loop import refine
from testbench.orchestrator_workers.graph import build_graph, initial_state

MODEL_LATENCY_MS = 300.0
REPS = 150
ROUNDS = 7
REPLAYS = 20

ORCH_TASK = "What is token governance and why does it matter for agents?"
LOOP_TASK = "Explain token governance to a new engineer in two sentences."


class _Spy:
    """Counts how many calls actually reach the real client."""

    def __init__(self, inner: LLMClient) -> None:
        self.inner = inner
        self.calls = 0

    def complete(self, model, messages, *, max_output_tokens=None) -> ModelResponse:
        self.calls += 1
        return self.inner.complete(model, messages, max_output_tokens=max_output_tokens)


def _prep_orch(client: LLMClient):
    # Compile the LangGraph once, so timing measures the run, not graph construction.
    graph = build_graph(client, sink=None, cfg=RunConfig())
    return lambda: graph.invoke(initial_state(ORCH_TASK))["brief"]


def _prep_loop(client: LLMClient):
    return lambda: (
        lambda r: f"{r.answer}|{r.score}|{r.iterations}"
    )(refine(LOOP_TASK, client, sink=None, cfg=RunConfig()))


# name -> (prepare(client) -> zero-arg runnable returning a stable outcome, crossings)
WORKLOADS = {
    "Orchestrator": (_prep_orch, 4),
    "Loop": (_prep_loop, 6),
}


def _best_time(fn, reps: int = REPS, rounds: int = ROUNDS) -> float:
    for _ in range(min(reps, 30)):
        fn()
    best = float("inf")
    for _ in range(rounds):
        start = perf_counter()
        for _ in range(reps):
            fn()
        best = min(best, (perf_counter() - start) / reps)
    return best


@dataclass
class Result:
    mas: str
    crossings: int
    t_base_us: float
    t_rec_us: float
    overhead_us_per_crossing: float
    overhead_pct_at_model: float
    deterministic: bool
    replay_model_calls: int


def measure(name: str, prepare, crossings: int) -> Result:
    # Baseline: the plain client, no Chronicle in the path. Graph built once.
    base_run = prepare(make_client(RunConfig()))
    t_base = _best_time(base_run)

    # Recording: ChronicleClient, in-memory (store=None) to isolate compute from disk.
    rec_run = prepare(ChronicleClient(make_client(RunConfig())))

    def rec() -> None:
        with chronicle.record(name, store=None):
            rec_run()

    t_rec = _best_time(rec)

    # Determinism + zero model calls: record once, replay REPLAYS times.
    with tempfile.TemporaryDirectory() as tmp:
        fixture = str(Path(tmp) / name)
        spy = _Spy(make_client(RunConfig()))
        run = prepare(ChronicleClient(spy))
        with chronicle.record(name, export=fixture):
            first = run()
        outcomes, replay_calls = [], 0
        for i in range(REPLAYS):
            spy.calls = 0
            with chronicle.replay_trace(fixture, ReplayPlan()):
                outcomes.append(run())
            if i == 0:
                replay_calls = spy.calls
        deterministic = all(o == first for o in outcomes)

    per_crossing_us = (t_rec - t_base) * 1e6 / crossings if crossings else 0.0
    return Result(
        mas=name,
        crossings=crossings,
        t_base_us=t_base * 1e6,
        t_rec_us=t_rec * 1e6,
        overhead_us_per_crossing=per_crossing_us,
        overhead_pct_at_model=per_crossing_us / (MODEL_LATENCY_MS * 1000.0) * 100.0,
        deterministic=deterministic,
        replay_model_calls=replay_calls,
    )


def run_all() -> list[Result]:
    return [measure(name, prep, crossings) for name, (prep, crossings) in WORKLOADS.items()]


def print_table(results: list[Result]) -> None:
    print()
    print(f"  {'MAS':<13} {'cross':>5} {'t_base':>9} {'t_rec':>9} {'rec/cross':>10} "
          f"{'%@model':>8} {'determ':>7} {'replay calls':>13}")
    print("  " + "-" * 82)
    for r in results:
        print(f"  {r.mas:<13} {r.crossings:>5} {r.t_base_us:>8.1f}u {r.t_rec_us:>8.1f}u "
              f"{r.overhead_us_per_crossing:>9.1f}u {r.overhead_pct_at_model:>7.3f}% "
              f"{'yes' if r.deterministic else 'NO':>7} {r.replay_model_calls:>13}")
    print("  " + "-" * 82)
    med = statistics.median(r.overhead_us_per_crossing for r in results)
    med_pct = statistics.median(r.overhead_pct_at_model for r in results)
    calls = sum(r.replay_model_calls for r in results)
    print(f"\n  unbiased recording overhead : {med:.1f} us/crossing "
          f"(= {med_pct:.3f}% of a {MODEL_LATENCY_MS:.0f} ms model call)")
    print(f"  replay model calls          : {calls}  (across all workloads)")
    print(
        "  deterministic replay        : "
        f"{'yes' if all(r.deterministic for r in results) else 'NO'}"
        f"  ({REPLAYS} replays each)\n"
    )


def to_latex(results: list[Result]) -> str:
    med = statistics.median(r.overhead_us_per_crossing for r in results)
    med_pct = statistics.median(r.overhead_pct_at_model for r in results)
    lines = [
        "% Auto-generated by integrations/chronicle/benchmark.py (neutral testbench)",
        f"\\newcommand{{\\unbiasedoverheadus}}{{{med:.1f}}}",
        f"\\newcommand{{\\unbiasedoverheadpct}}{{{med_pct:.3f}}}",
        "",
        "\\begin{tabular}{lrrr}",
        "\\toprule",
        "MAS & Crossings & Rec./cross. (\\textmu s) & Overhead \\\\",
        "\\midrule",
    ]
    for r in results:
        lines.append(
            f"{r.mas} & {r.crossings} & {r.overhead_us_per_crossing:.1f} & "
            f"{r.overhead_pct_at_model:.3f}\\% \\\\"
        )
    lines += ["\\bottomrule", "\\end{tabular}"]
    return "\n".join(lines)


def main() -> None:
    parser = argparse.ArgumentParser(description="Unbiased Chronicle overhead on the testbench")
    parser.add_argument("--json", type=Path)
    parser.add_argument("--tex", type=Path)
    args = parser.parse_args()

    results = run_all()
    print_table(results)
    if args.json:
        args.json.write_text(json.dumps([asdict(r) for r in results], indent=2), encoding="utf-8")
        print(f"  wrote {args.json}")
    if args.tex:
        args.tex.write_text(to_latex(results), encoding="utf-8")
        print(f"  wrote {args.tex}")


if __name__ == "__main__":
    main()
