"""Unit tests for the local Delta Test AI web dashboard server."""

from __future__ import annotations

import json
import subprocess
import threading
import time
import urllib.error
import urllib.request
from pathlib import Path

import pytest

from agent.config import AgentConfig
from agent.orchestrator import Orchestrator
from agent.sandbox_runner import SandboxResult
from agent.test_generator import TestGenerator
from agent.ui_server import create_ui_server, parse_pytest_results


def _git(repo: Path, *args: str) -> str:
    proc = subprocess.run(
        ["git", "-C", str(repo), *args],
        capture_output=True,
        text=True,
        check=True,
    )
    return proc.stdout.strip()


class _StubProvider:
    def generate(self, system_prompt: str, user_prompt: str) -> str:
        return json.dumps(
            {
                "target_files": ["mod.py"],
                "rationale": "UI triggered test",
                "test_code": "def test_ui_ok():\n    assert True\n",
            }
        )


class _StubSandbox:
    def run_tests(self, repo_path: Path, commit_sha: str, generated: object) -> SandboxResult:
        return SandboxResult(
            passed=True,
            exit_code=0,
            stdout="1 passed in 0.05s",
            stderr="",
            duration_seconds=0.1,
        )


def test_ui_server_endpoints_and_run_commit_trigger(tmp_path: Path) -> None:
    repo = tmp_path / "repo"
    repo.mkdir()
    _git(repo, "init")
    _git(repo, "config", "user.name", "Test")
    _git(repo, "config", "user.email", "test@example.com")
    (repo / "mod.py").write_text("def greet() -> str:\n    return 'hi'\n", encoding="utf-8")
    _git(repo, "add", "mod.py")
    _git(repo, "commit", "-m", "feat: add greet")
    sha = _git(repo, "rev-parse", "HEAD")

    runs_dir = tmp_path / "runs"
    gen_dir = runs_dir / "generated_tests"
    gen_dir.mkdir(parents=True)
    test_file = gen_dir / "test_delta_seed123.py"
    test_file.write_text("def test_seed():\n    assert True\n", encoding="utf-8")

    (runs_dir / "run_20261209T180000Z_seed123.json").write_text(
        json.dumps(
            {
                "run_id": "run_20261209T180000Z_seed123",
                "timestamp": "2026-12-09T18:00:00+00:00",
                "commit_sha": "seed1234567890",
                "short_sha": "seed123",
                "commit_message": "seed commit",
                "status": "passed",
                "duration_seconds": 2.5,
                "target_files": ["mod.py"],
                "rationale": "Seed rationale",
                "generated_test_path": str(test_file),
                "attempts": 2,
                "repair_attempted": True,
                "sandbox_exit_code": 0,
                "stdout": "_delta_tests/test_delta_seed123.py::test_seed PASSED [100%]\n=== 1 passed in 0.05s ===",
                "stderr": "",
            }
        ),
        encoding="utf-8",
    )

    cfg = AgentConfig(
        gemini_api_key="test-key",
        target_repo_path=repo,
        runs_dir=runs_dir,
        state_file=tmp_path / ".agent_state.json",
    )

    def orch_factory(c: AgentConfig) -> Orchestrator:
        return Orchestrator(
            c,
            test_generator=TestGenerator(_StubProvider()),
            sandbox_runner=_StubSandbox(),  # type: ignore[arg-type]
            output_fn=lambda _: None,
        )

    server = create_ui_server(cfg, host="127.0.0.1", port=0, orchestrator_factory=orch_factory)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    base_url = f"http://127.0.0.1:{server.server_port}"

    try:
        # 1. HTML dashboard root
        with urllib.request.urlopen(f"{base_url}/") as resp:
            html = resp.read().decode("utf-8")
            assert resp.status == 200
            assert "Delta Test AI" in html

        # 2. Health endpoint
        with urllib.request.urlopen(f"{base_url}/api/health") as resp:
            health = json.loads(resp.read().decode("utf-8"))
            assert health["status"] == "ok"
            assert health["repo"] == str(repo)

        # 3. Runs list & summary KPIs
        with urllib.request.urlopen(f"{base_url}/api/runs") as resp:
            runs_payload = json.loads(resp.read().decode("utf-8"))
            assert runs_payload["summary"]["total"] == 1
            assert runs_payload["summary"]["passed"] == 1
            assert runs_payload["summary"]["repaired_passed"] == 1

        # 4. Run detail including generated_test_code and parsed_tests
        with urllib.request.urlopen(f"{base_url}/api/runs/run_20261209T180000Z_seed123") as resp:
            detail = json.loads(resp.read().decode("utf-8"))
            assert "def test_seed():" in detail["generated_test_code"]
            assert detail["parsed_tests"]["counts"]["passed"] == 1

        # 5. Missing run returns 404
        with pytest.raises(urllib.error.HTTPError) as exc_info:
            urllib.request.urlopen(f"{base_url}/api/runs/does_not_exist")
        assert exc_info.value.code == 404

        # 6. Recent commits and commit diff detail
        with urllib.request.urlopen(f"{base_url}/api/commits") as resp:
            commits_payload = json.loads(resp.read().decode("utf-8"))
            assert len(commits_payload["commits"]) == 1
            assert commits_payload["commits"][0]["sha"] == sha

        with urllib.request.urlopen(f"{base_url}/api/commits/{sha}") as resp:
            diff_payload = json.loads(resp.read().decode("utf-8"))
            assert diff_payload["is_testable"] is True
            assert "def greet" in diff_payload["unified_diff"]

        # 7. Trigger run-commit via POST (sync)
        req = urllib.request.Request(
            f"{base_url}/api/run-commit",
            data=json.dumps({"sha": "HEAD"}).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urllib.request.urlopen(req) as resp:
            triggered = json.loads(resp.read().decode("utf-8"))
            assert triggered["report"]["status"] == "passed"
            assert triggered["report"]["commit_sha"] == sha

        # 8. Trigger async job via POST /api/jobs and poll /api/jobs/<id>
        job_req = urllib.request.Request(
            f"{base_url}/api/jobs",
            data=json.dumps({"sha": "HEAD"}).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urllib.request.urlopen(job_req) as resp:
            assert resp.status == 202
            job = json.loads(resp.read().decode("utf-8"))

        final_job = job
        for _ in range(40):
            with urllib.request.urlopen(f"{base_url}/api/jobs/{job['job_id']}") as resp:
                final_job = json.loads(resp.read().decode("utf-8"))
                if final_job["status"] in {"completed", "error"}:
                    break
            time.sleep(0.05)

        assert final_job["status"] == "completed"
        assert final_job["stage"] == "done"
        assert final_job["report"]["status"] == "passed"
        assert len(final_job["logs"]) >= 3
    finally:
        server.shutdown()
        server.server_close()


def test_parse_pytest_results_extracts_cases_failures_and_warnings() -> None:
    sample_stdout = """============================= test session starts ==============================
collecting ... collected 2 items

_delta_tests/test_delta_abc.py::test_alpha PASSED                        [ 50%]
_delta_tests/test_delta_abc.py::test_beta FAILED                         [100%]

=================================== FAILURES ===================================
__________________________________ test_beta ___________________________________
E   AssertionError: assert 1 == 2
=============================== warnings summary ===============================
some deprecation warning
=================== 1 failed, 1 passed, 1 warning in 0.42s ===================
"""
    parsed = parse_pytest_results(sample_stdout)
    assert parsed["total"] == 2
    assert parsed["counts"]["passed"] == 1
    assert parsed["counts"]["failed"] == 1
    assert parsed["pass_rate"] == 50.0
    assert parsed["warnings_count"] == 1
    assert parsed["pytest_duration"] == "0.42s"
    assert [c["name"] for c in parsed["cases"]] == ["test_alpha", "test_beta"]
    assert "AssertionError" in parsed["failures_block"]
    assert "deprecation warning" in parsed["warnings_block"]

