# Attaching external tools (tokenops, chronicle) — without coupling

The testbench exposes two seams and imports nothing from either product. A tool attaches by
**wrapping** those seams from the outside. The MAS code path is unchanged; the snippets below
live in the *tool's* repo, not here.

## Seam 1 — wrap the model call (`LLMClient`)

```python
# in tokenops (illustrative): meter every call, enforce a budget
from testbench.core import LLMClient, Message, ModelResponse

class MeteredClient:                     # satisfies LLMClient structurally
    def __init__(self, inner: LLMClient, ledger): ...
    def complete(self, model, messages, *, max_output_tokens=None) -> ModelResponse:
        resp = self.inner.complete(model, messages, max_output_tokens=max_output_tokens)
        self.ledger.record(model, resp.usage)   # attribute + cap spend
        return resp

graph = build_graph(MeteredClient(StubClient(), ledger), sink, cfg)
```

## Seam 2 — observe each step (`EventSink`)

```python
# in chronicle (illustrative): record the decision graph for replay
from testbench.core import Event

class RecordingSink:                     # satisfies EventSink structurally
    def emit(self, event: Event) -> None:
        self.tape.append((event.agent, event.kind, event.signature, event.usage))
```

## Why this keeps checks unbiased
The workloads can't be tuned to flatter a particular tool because they don't know which tool
(if any) is watching. Swap the wrapper, keep the MAS fixed, and you compare **releases** on
identical, deterministic load. `tests/test_agnostic.py` enforces the no-import rule in CI.
