"""CLI entry: run the orchestrator-workers MAS under TokenOps.

    python -m testbench.orchestrator_workers.run
    python -m testbench.orchestrator_workers.run --task "your question"
"""

from __future__ import annotations

import argparse
import os
import sys

from tokenops import ControlPlaneClient, tokenops_run
from tokenops.control.core import Halt

from ..core import PrintSink, RunConfig, make_client
from .graph import build_graph, initial_state

DEFAULT_TASK = "What is token governance and why does it matter for agents?"


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description="Orchestrator-Workers MAS + TokenOps")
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
            service="orchestrator_workers",
            intent="orchestrator_workers",
            provider="openai",
            model=cfg.model_supervisor,
        ) as bound:
            final = build_graph(client, sink, cfg).invoke(initial_state(args.task))
    except Halt as halt:
        print(f"\n--- HALTED by TokenOps ---\nreason: {halt.action.reason}")
        print(f"action: {halt.action.kind.value} run_id={halt.action.run_id}")
        raise SystemExit(2) from halt
    print(f"\nrun_id: {bound.registration.run_id}")
    print("\n--- brief ---")
    print(final["brief"])


if __name__ == "__main__":
    main()
