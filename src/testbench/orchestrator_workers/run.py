"""CLI entry: run the orchestrator-workers MAS end-to-end.

    python -m testbench.orchestrator_workers.run
    python -m testbench.orchestrator_workers.run --live --task "your question"
"""

from __future__ import annotations

import argparse

from ..core import PrintSink, RunConfig, make_client
from .graph import build_graph, initial_state

DEFAULT_TASK = "What is token governance and why does it matter for agents?"


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description="Orchestrator-Workers MAS (LangGraph)")
    parser.add_argument("--live", action="store_true", help="use real providers (needs API keys)")
    parser.add_argument("--task", default=DEFAULT_TASK)
    args = parser.parse_args(argv)

    cfg = RunConfig()
    if args.live:
        cfg = cfg.for_live()
    client = make_client(cfg)
    sink = PrintSink()

    print(f"TASK: {args.task}\n--- trace ---")
    graph = build_graph(client, sink, cfg)
    final = graph.invoke(initial_state(args.task))

    print("\n--- brief ---")
    print(final["brief"])


if __name__ == "__main__":
    main()
