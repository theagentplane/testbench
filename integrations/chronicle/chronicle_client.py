"""A chronicle recorder that plugs into the testbench's LLMClient seam.

The testbench imports nothing from chronicle (a CI test enforces that). Instead,
chronicle attaches from the *outside* by wrapping the one dependency every agent has:
the ``LLMClient``. Each ``complete(...)`` call becomes a chronicle Envelope on the way
out (record), and on replay the recorded Envelope is handed straight back without ever
calling the real client.

Why wrap the client and not the event sink? Because replay has to *substitute the return
value* of a model call, and the client's ``complete`` is the only seam that returns a
value the agent then uses. The event sink is fire-and-forget, good for observing but not
for feeding a recorded answer back in.

This file lives outside ``src/testbench`` on purpose, so it can import chronicle without
breaking the agnostic rule.
"""

from __future__ import annotations

from chronicle import get_session
from chronicle.envelope.schema import ActionResult, InputState
from chronicle.session import SessionMode

from testbench.core import LLMClient, Message, ModelResponse, Usage


def _boundary_id(messages: list[Message]) -> str:
    """Use the agent's role as the boundary name (supervisor, researcher, ...).

    Every testbench agent puts a leading ``ROLE: <name>`` system message on its call,
    so we can name each boundary without the MAS telling us who is calling.
    """
    for m in messages:
        if m.role == "system" and m.content.startswith("ROLE:"):
            return m.content.split("\n", 1)[0][len("ROLE:") :].strip()
    return "model"


class ChronicleClient:
    """Wraps any ``LLMClient`` and records/replays every ``complete`` call.

    - Outside a chronicle ``record`` / ``replay_trace`` block it is transparent: it just
      calls the inner client (nothing is recorded).
    - Inside ``record(...)``: it calls the inner client and writes one Envelope per call.
    - Inside ``replay_trace(...)``: a *stubbed* boundary returns the recorded response and
      never touches the inner client; a *live* boundary (a cut-point) runs the inner client
      and its result is captured for asserts.
    """

    def __init__(self, inner: LLMClient) -> None:
        self.inner = inner

    def complete(
        self,
        model: str,
        messages: list[Message],
        *,
        max_output_tokens: int | None = None,
    ) -> ModelResponse:
        session = get_session()
        boundary_id = _boundary_id(messages)
        input_state = InputState(
            messages=[{"role": m.role, "content": m.content} for m in messages],
        )

        # REPLAY + this boundary is stubbed: hand back the recorded answer, no model call.
        if session.mode is SessionMode.REPLAY and _should_stub(session, boundary_id):
            envelope = session._fixture_for(boundary_id)
            return _response_from_envelope(envelope, model)

        # Transparent when chronicle is not active (no trace begun in LIVE mode).
        if session.mode is SessionMode.LIVE and not getattr(session, "trace_id", None):
            return self.inner.complete(model, messages, max_output_tokens=max_output_tokens)

        # Run the real client (recording live, or running a live cut-point on replay).
        resp = self.inner.complete(model, messages, max_output_tokens=max_output_tokens)

        if session.mode is SessionMode.REPLAY:
            # Cut-point: this boundary ran live. Capture its real output so a test can
            # assert on it, and advance the per-boundary cursor like chronicle does.
            idx = session._replay_cursor.get(boundary_id, 0) + 1
            session.capture_live_input(boundary_id, idx, input_state)
            session.capture_live_result(boundary_id, idx, resp)
            session.next_invocation(boundary_id)
            session._replay_cursor[boundary_id] = idx
        else:
            # Recording: one Envelope for this crossing (input + output + usage + model).
            session.record_envelope(
                boundary_id,
                "llm",
                input_state,
                ActionResult(
                    completion=resp.text,
                    token_usage={
                        "input_tokens": resp.usage.input_tokens,
                        "output_tokens": resp.usage.output_tokens,
                    },
                ),
                model_version=resp.model,
            )
        return resp


def _should_stub(session, boundary_id: str) -> bool:
    invocation_index = session._replay_cursor.get(boundary_id, 0) + 1
    return session.replay_plan.should_stub(boundary_id, invocation_index)


def _response_from_envelope(envelope, model: str) -> ModelResponse:
    """Rebuild the testbench's ModelResponse from a recorded Envelope."""
    action = envelope.action_result
    usage = action.token_usage or {}
    return ModelResponse(
        text=action.completion or "",
        usage=Usage(
            input_tokens=int(usage.get("input_tokens", 0)),
            output_tokens=int(usage.get("output_tokens", 0)),
        ),
        model=envelope.metadata.model_version or model,
    )
