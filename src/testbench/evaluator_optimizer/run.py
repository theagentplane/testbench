"""CLI entry: run the evaluator-optimizer MAS under TokenOps.

    python -m testbench.evaluator_optimizer.run
    python -m testbench.evaluator_optimizer.run --task "your prompt"
"""

from __future__ import annotations

import argparse
import os
import sys

from tokenops import ControlPlaneClient, tokenops_run
from tokenops.control.core import Halt

from ..core import PrintSink, RunConfig, make_client
from .loop import refine

DEFAULT_TASK = "Explain token governance to a new engineer in two sentences."


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description="Evaluator-Optimizer MAS + TokenOps")
    parser.add_argument("--task", default=DEFAULT_TASK)
    args = parser.parse_args(argv)

    if not os.environ.get("OPENAI_API_KEY"):
        print(
            "OPENAI_API_KEY is required for live TokenOps runs. "
            "Export it in your shell (it is not loaded from testbench .env).",
            file=sys.stderr,
        )
        raise SystemExit(1)

    cfg = RunConfig().for_live()
    client = make_client(cfg)
    sink = PrintSink()

    print(f"TASK: {args.task}\n--- trace ---")
    plane = ControlPlaneClient.from_env()
    try:
        with tokenops_run(
            client=plane,
            service="evaluator_optimizer",
            intent="evaluator_optimizer",
            provider="openai",
            model=cfg.model_generator,
        ) as bound:
            result = refine(args.task, client, sink, cfg)
    except Halt as halt:
        print(f"\n--- HALTED by TokenOps ---\nreason: {halt.action.reason}")
        print(f"action: {halt.action.kind.value} run_id={halt.action.run_id}")
        raise SystemExit(2) from halt
    print(f"\nrun_id: {bound.registration.run_id}")
    print(f"\n--- result (score={result.score:.2f}, iterations={result.iterations}) ---")
    print(result.answer)


if __name__ == "__main__":
    main()
