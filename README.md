# testbench

**Neutral multi-agent workloads for testing [agentplane](https://github.com/theagentplane)
releases without bias.**

[tokenops](https://github.com/theagentplane/tokenops) (cost governance) and
[chronicle](https://github.com/theagentplane/chronicle) (record/replay) both observe agent
systems *from the outside*. To trust each new release you need realistic multi-agent load to
run it against — load that **doesn't know it's being tested**. If a workload imported its own
tooling it could be tuned (even unconsciously) to look good, biasing the check. So everything
here is tool-agnostic: the MAS depend only on two vendor-neutral seams that any external tool
wraps from outside (a `test_agnostic.py` CI guard enforces the no-import rule).

## Two MAS (Anthropic "Building Effective Agents" patterns)

| | Pattern | Framework | Does |
|---|---|---|---|
| **MAS-1** `orchestrator_workers` | Orchestrator-Workers | LangGraph | supervisor routes one question to `researcher → analyst → writer`, returns a brief |
| **MAS-2** `evaluator_optimizer` | Evaluator-Optimizer | native | generator drafts, evaluator scores; loop until `score ≥ 0.8` or 3 iters |

See [docs/architecture.md](docs/architecture.md).

## Quickstart

```bash
pip install -e ".[dev]"          # offline deps only — no API keys needed

make run-mas1                    # LangGraph supervisor demo (deterministic)
make run-mas2                    # evaluator-optimizer loop demo (deterministic)
make test                        # pytest — offline, reproducible
make lint                        # ruff + mypy
```

Runs are **deterministic and offline** by default via a `StubClient`. Add real providers with
the `[live]` extra and `--live`:

```bash
pip install -e ".[dev,live]"
OPENAI_API_KEY=... make run-mas1-live
```

## How tools attach
An external tool injects its own `LLMClient` wrapper and/or `EventSink` — nothing in this repo
changes. See [docs/attaching-external-tools.md](docs/attaching-external-tools.md).

## Layout

```
src/testbench/
  core/                  LLMClient + EventSink seams, StubClient, live providers, config
  orchestrator_workers/  MAS-1 (LangGraph)
  evaluator_optimizer/   MAS-2 (native)
tests/                   including test_agnostic.py (the no-coupling guard)
```

MIT licensed.
