"""Run MAS-2 against a local control plane (Chronicle + TokenOps over HTTP).

Starts ``control-plane serve``, points both sidecars at it, uses the stub LLM
(no API key). Verifies traces and run records landed on the plane.

    PYTHONPATH=src python scripts/run_with_control_plane.py
"""

from __future__ import annotations

import os
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def _wait_health(url: str, timeout: float = 20.0) -> None:
    deadline = time.time() + timeout
    while time.time() < deadline:
        try:
            with urllib.request.urlopen(url + "/health", timeout=1) as resp:
                if resp.status == 200:
                    return
        except (urllib.error.URLError, TimeoutError, OSError):
            time.sleep(0.2)
    raise SystemExit(f"control plane did not become ready at {url}")


def main() -> None:
    url = os.environ.get("CONTROL_PLANE_URL", "http://127.0.0.1:8810")
    tmp = tempfile.mkdtemp(prefix="cp-")
    db = str(Path(tmp) / "control_plane.db")
    proc = subprocess.Popen(
        [
            sys.executable,
            "-m",
            "control_plane.cli",
            "serve",
            "--host",
            "127.0.0.1",
            "--port",
            "8810",
            "--db",
            db,
        ],
        cwd=str(Path.home() / "Desktop" / "control-plane"),
        env={**os.environ, "CONTROL_PLANE_DB": db},
    )
    try:
        _wait_health(url)
        os.environ["CONTROL_PLANE_URL"] = url
        os.environ["TOKENOPS_URL"] = url
        os.environ.pop("TOKENOPS_EMBEDDED", None)

        sys.path.insert(0, str(ROOT / "src"))
        import chronicle
        from chronicle import wrap_llm
        from chronicle.envelope.backends import RemoteStore
        from tokenops import ControlPlaneClient, tokenops_run
        from tokenops.control.core import Halt

        from testbench.core import PrintSink, RunConfig
        from testbench.core.stub import StubClient
        from testbench.evaluator_optimizer.loop import refine

        cfg = RunConfig(
            model_supervisor="gpt-4o-mini",
            model_worker="gpt-4o-mini",
            model_generator="gpt-4o-mini",
            model_evaluator="gpt-4o-mini",
        )
        raw = StubClient()
        wrapped = wrap_llm("stub.chat", raw.complete)

        class _Client:
            def complete(self, *args, **kwargs):
                return wrapped(*args, **kwargs)

        client = _Client()
        sink = PrintSink()
        store = RemoteStore(url, batch_size=1)
        plane = ControlPlaneClient.from_env()
        task = "Explain token governance to a new engineer in two sentences."
        print(f"TASK: {task}\n--- running against control plane ---")
        run_id = None
        halted = None
        try:
            with chronicle.record("tb-eval-opt", store=store, dims={"session_id": "testbench"}):
                with tokenops_run(
                    client=plane,
                    service="evaluator_optimizer",
                    intent="evaluator_optimizer",
                    provider="openai",
                    model="gpt-4o-mini",
                ) as bound:
                    run_id = bound.registration.run_id
                    result = refine(task, client, sink, cfg)
            print(f"\nrun_id: {run_id}")
            print(f"score={result.score:.2f} iterations={result.iterations}")
        except Halt as halt:
            halted = halt
            print(f"\nTokenOps HALT (expected under seeded progress_guard): {halt}")
        store.flush()

        traces = urllib.request.urlopen(url + "/v1/traces/tb-eval-opt/envelopes").read()
        runs = urllib.request.urlopen(url + "/v1/run-records").read()
        print("\n--- plane: chronicle envelopes ---")
        print(traces[:800].decode())
        print("\n--- plane: tokenops runs ---")
        print(runs[:800].decode())
        if b"tb-eval-opt" not in traces and b"envelope_id" not in traces:
            raise SystemExit("no chronicle envelopes on the plane")
        if b"evaluator_optimizer" not in runs:
            raise SystemExit("no tokenops run records on the plane")
        print(f"\nUI: {url}/  (leave the server running to inspect tabs)")
        if halted:
            print("Breach run should appear under TokenOps → Breaches.")
    finally:
        proc.terminate()
        try:
            proc.wait(timeout=5)
        except subprocess.TimeoutExpired:
            proc.kill()


if __name__ == "__main__":
    main()
