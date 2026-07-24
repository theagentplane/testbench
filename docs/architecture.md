# Architecture

Two multi-agent systems, one shared neutral core. The core is the *only* thing an external
tool touches — the MAS never import a provider or a governance tool.

```
                    ┌────────────── core (vendor-neutral) ──────────────┐
                    │  LLMClient (Protocol)      EventSink (Protocol)    │
                    │   ├─ StubClient (offline, deterministic)           │
                    │   └─ OpenAI/Anthropic (live, [live] extra)         │
                    └───────────────▲───────────────▲────────────────────┘
                                    │ inject         │ inject
        ┌───────────────────────────┴────┐   ┌───────┴─────────────────────────┐
        │ MAS-1 orchestrator_workers      │   │ MAS-2 evaluator_optimizer       │
        │ (LangGraph)                     │   │ (native)                        │
        │                                 │   │                                 │
        │   supervisor ──route──▶ worker  │   │   generator ──draft──▶ evaluator│
        │        ▲                 │       │   │       ▲                  │      │
        │        └──── return ─────┘       │   │       └──── feedback ─────┘      │
        │  researcher · analyst · writer  │   │   loop until score≥0.8 / 3 iters│
        └─────────────────────────────────┘   └─────────────────────────────────┘
```

## MAS-1 — Orchestrator-Workers (LangGraph)
A `StateGraph` supervisor decomposes one question, then routes via **conditional edges** to
three fixed workers (`researcher` → `analyst` → `writer`); each worker returns to the
supervisor, which finishes once all results exist. Output: a short structured brief.

## MAS-2 — Evaluator-Optimizer (native)
A `Generator` drafts an answer; an `Evaluator` scores it 0–1 against a fixed rubric and
returns one line of feedback. The loop regenerates with that feedback until `score ≥ 0.8`
or `max_iters = 3`. Output: the best draft.

## Determinism
`StubClient` makes every response and token count a pure function of the input. Runs are
reproducible, offline, and free — which is what makes release-to-release comparisons fair.
See [attaching-external-tools.md](attaching-external-tools.md) for how tokenops/chronicle
attach without coupling.
