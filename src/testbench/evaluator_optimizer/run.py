"""CLI entry: run the evaluator-optimizer MAS end-to-end.

    python -m testbench.evaluator_optimizer.run
    python -m testbench.evaluator_optimizer.run --live --task "your prompt"
"""

from __future__ import annotations

import argparse

from ..core import PrintSink, RunConfig, make_client
from .loop import refine

DEFAULT_TASK = "Explain token governance to a new engineer in two sentences."


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description="Evaluator-Optimizer MAS (native)")
    parser.add_argument("--live", action="store_true", help="use real providers (needs API keys)")
    parser.add_argument("--task", default=DEFAULT_TASK)
    args = parser.parse_args(argv)

    cfg = RunConfig()
    if args.live:
        cfg = cfg.for_live()
    client = make_client(cfg)
    sink = PrintSink()

    print(f"TASK: {args.task}\n--- trace ---")
    result = refine(args.task, client, sink, cfg)

    print(f"\n--- result (score={result.score:.2f}, iterations={result.iterations}) ---")
    print(result.answer)


if __name__ == "__main__":
    main()
