# Chronicle integration (record and replay a testbench MAS)

This folder attaches [chronicle](https://github.com/theagentplane/chronicle) to the
testbench **from the outside**. Nothing in `src/testbench` imports chronicle (a CI test
enforces that), so this code lives here under `integrations/` instead, where it is free
to import both.

## The one idea

Every testbench agent depends on a single model seam: `LLMClient.complete(model, messages)`.
Chronicle wraps that seam. On a live run it writes down each call; on replay it hands the
recorded answer straight back instead of calling the model.

```
agent -> ChronicleClient.complete(...) -> real client   (RECORD: also writes an Envelope)
agent -> ChronicleClient.complete(...) -> recorded answer (REPLAY: no real client call)
```

We wrap the client, not the event sink, because replay has to **return** a recorded value
into the agent. The event sink only observes; it cannot feed a value back.

## Terms (same as chronicle)

- **Boundary**: one model call. Here the boundary name is the agent role (`supervisor`,
  `researcher`, `analyst`, `writer`), read from the `ROLE:` system message.
- **Envelope**: the record of one boundary crossing: its input messages, its output text,
  token usage, and model. It records that I/O, not any side effects.
- **Fixture**: the committed folder of Envelopes for one run (`graph.json` + one JSON per
  boundary).
- **Stub / live**: on replay a *stubbed* boundary returns its recorded output without
  running; a *live* boundary runs the real client. A **cut-point** is the one boundary you
  set live to test a change while the rest stays stubbed.

## Run the demos

Both MAS use the *same* `ChronicleClient` with no changes.

```bash
python integrations/chronicle/demo.py        # orchestrator-workers (linear, 4 calls)
python integrations/chronicle/demo_loop.py   # evaluator-optimizer (loops, 6 calls)
```

Each prints three phases and how many times the real model client was actually called:

```
1) RECORD                real model calls: 4/6   (fixture written)
2) REPLAY (stub all)     real model calls: 0     (identical result)
3) CUT-POINT             real model calls: 1     (one boundary ran live)
```

The loop demo cut-points `generator@2` (the second draft only), which shows how chronicle
tells repeated calls apart by **invocation index**.

## Run the tests

```bash
python -m pytest integrations/chronicle/test_replay_regression.py -q
```

## Files

- `chronicle_client.py`       : the `ChronicleClient` adapter (wraps any `LLMClient`).
- `demo.py`                   : orchestrator-workers: record, replay, cut-point.
- `demo_loop.py`              : evaluator-optimizer: same, on a looping MAS.
- `test_replay_regression.py` : the phases above as assertions, for both MAS.
- `.fixtures/`                : demo output, gitignored (regenerated on each run).
