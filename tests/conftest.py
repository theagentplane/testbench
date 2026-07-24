from __future__ import annotations

import pytest

from testbench.core import CollectingSink, RunConfig
from testbench.core.stub import StubClient


@pytest.fixture
def client() -> StubClient:
    return StubClient()


@pytest.fixture
def sink() -> CollectingSink:
    return CollectingSink()


@pytest.fixture
def cfg() -> RunConfig:
    return RunConfig()
