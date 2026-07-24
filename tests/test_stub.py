from __future__ import annotations

from testbench.core import Message


def test_role_routing(client):
    msgs = [Message("system", "ROLE: researcher"), Message("user", "token governance")]
    out = client.complete("stub", msgs)
    assert "Tokens are the unit" in out.text


def test_usage_is_populated(client):
    out = client.complete("stub", [Message("user", "hello world")])
    assert out.usage.input_tokens > 0
    assert out.usage.output_tokens > 0
    assert out.usage.total_tokens == out.usage.input_tokens + out.usage.output_tokens


def test_deterministic(client):
    msgs = [Message("system", "ROLE: writer"), Message("user", "abc\nANALYSIS:\n- one")]
    a = client.complete("stub", msgs)
    b = client.complete("stub", msgs)
    assert a.text == b.text


def test_max_output_tokens_caps(client):
    out = client.complete(
        "stub", [Message("user", "x" * 400)], max_output_tokens=2
    )
    assert len(out.text) <= 2 * 4
