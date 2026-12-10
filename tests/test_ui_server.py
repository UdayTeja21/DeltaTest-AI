"""Unit tests for the local Delta Test AI web dashboard server."""

from __future__ import annotations

import base64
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
from agent.repo_sources import RepoSource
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

        # 4b. Formatted unit test report downloads (.docx and .pdf)
        with urllib.request.urlopen(
            f"{base_url}/api/runs/run_20261209T180000Z_seed123/report?format=docx"
        ) as resp:
            docx_bytes = resp.read()
            assert resp.status == 200
            assert "wordprocessingml" in resp.headers.get("Content-Type", "")
            assert ".docx" in resp.headers.get("Content-Disposition", "")
            assert docx_bytes[:2] == b"PK"

        with urllib.request.urlopen(
            f"{base_url}/api/runs/run_20261209T180000Z_seed123/report?format=pdf"
        ) as resp:
            pdf_bytes = resp.read()
            assert resp.status == 200
            assert resp.headers.get("Content-Type") == "application/pdf"
            assert ".pdf" in resp.headers.get("Content-Disposition", "")
            assert pdf_bytes.startswith(b"%PDF-1.4")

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


def test_ui_server_github_scan_upload_and_batch_commit_selection(tmp_path: Path) -> None:
    local_repo = tmp_path / "local_repo"
    local_repo.mkdir()
    _git(local_repo, "init")
    _git(local_repo, "config", "user.name", "Test")
    _git(local_repo, "config", "user.email", "test@example.com")
    (local_repo / "local_mod.py").write_text("def x():\n    return 1\n", encoding="utf-8")
    _git(local_repo, "add", "local_mod.py")
    _git(local_repo, "commit", "-m", "local init")

    gh_repo = tmp_path / "gh_repo"
    gh_repo.mkdir()
    _git(gh_repo, "init")
    _git(gh_repo, "config", "user.name", "Octo")
    _git(gh_repo, "config", "user.email", "octo@example.com")
    (gh_repo / "math_ops.py").write_text("def mul(a, b):\n    return a * b\n", encoding="utf-8")
    _git(gh_repo, "add", "math_ops.py")
    _git(gh_repo, "commit", "-m", "feat: add mul")
    sha1 = _git(gh_repo, "rev-parse", "HEAD")

    (gh_repo / "str_ops.py").write_text("def upper(s):\n    return s.upper()\n", encoding="utf-8")
    _git(gh_repo, "add", "str_ops.py")
    _git(gh_repo, "commit", "-m", "feat: add upper")
    sha2 = _git(gh_repo, "rev-parse", "HEAD")

    cfg = AgentConfig(
        gemini_api_key="test-key",
        target_repo_path=local_repo,
        runs_dir=tmp_path / "runs",
        state_file=tmp_path / ".agent_state.json",
    )

    def orch_factory(c: AgentConfig) -> Orchestrator:
        return Orchestrator(
            c,
            test_generator=TestGenerator(_StubProvider()),
            sandbox_runner=_StubSandbox(),  # type: ignore[arg-type]
            output_fn=lambda _: None,
        )

    seen_github_calls: list[tuple[str, str | None, str | None]] = []

    def fake_github_sync(url: str, workspaces_dir: Path, *, branch=None, token=None) -> RepoSource:
        seen_github_calls.append((url, branch, token))
        return RepoSource(
            source_id="github_octo__demo",
            source_type="github",
            label="github.com/octo/demo",
            repo_path=gh_repo,
            repo_url="https://github.com/octo/demo",
            branch=branch or "master",
            has_git_history=True,
        )

    server = create_ui_server(
        cfg,
        host="127.0.0.1",
        port=0,
        orchestrator_factory=orch_factory,
        github_sync_fn=fake_github_sync,
    )
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    base_url = f"http://127.0.0.1:{server.server_port}"

    try:
        # 1. Connect GitHub URL and scan commits (including explicit JSON null for branch/token)
        gh_req = urllib.request.Request(
            f"{base_url}/api/sources/github",
            data=json.dumps({"url": "https://github.com/octo/demo", "branch": None, "token": None}).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urllib.request.urlopen(gh_req) as resp:
            gh_payload = json.loads(resp.read().decode("utf-8"))
            assert gh_payload["source"]["source_type"] == "github"
            assert gh_payload["scan"]["total_commits"] == 2
            assert len(gh_payload["scan"]["commits"]) == 2
            assert seen_github_calls[-1] == ("https://github.com/octo/demo", None, None)

        # 2. Run multiple selected commits via POST /api/jobs
        batch_req = urllib.request.Request(
            f"{base_url}/api/jobs",
            data=json.dumps({"shas": [sha2, sha1]}).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urllib.request.urlopen(batch_req) as resp:
            assert resp.status == 202
            job = json.loads(resp.read().decode("utf-8"))

        final_job = job
        for _ in range(50):
            with urllib.request.urlopen(f"{base_url}/api/jobs/{job['job_id']}") as resp:
                final_job = json.loads(resp.read().decode("utf-8"))
                if final_job["status"] in {"completed", "error"}:
                    break
            time.sleep(0.05)

        assert final_job["status"] == "completed"
        assert final_job["completed_count"] == 2
        assert final_job["source_label"] == "github.com/octo/demo"
        assert len(final_job["reports"]) == 2
        assert final_job["reports"][0]["source_label"] == "github.com/octo/demo"

        # 3. Upload a plain folder without .git
        upload_req = urllib.request.Request(
            f"{base_url}/api/sources/upload",
            data=json.dumps(
                {
                    "folder_name": "uploaded_pkg",
                    "files": [
                        {
                            "path": "uploaded_pkg/helper.py",
                            "content_b64": base64.b64encode(b"def ok():\n    return True\n").decode("ascii"),
                        }
                    ],
                }
            ).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urllib.request.urlopen(upload_req) as resp:
            up_payload = json.loads(resp.read().decode("utf-8"))
            assert up_payload["source"]["source_type"] == "upload"
            assert up_payload["source"]["has_git_history"] is False
            assert up_payload["scan"]["total_commits"] == 1
            assert up_payload["scan"]["commits"][0]["testable_files"] == ["helper.py"]

        # 4. Switch back to local repo
        local_req = urllib.request.Request(
            f"{base_url}/api/sources/local",
            data=b"{}",
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urllib.request.urlopen(local_req) as resp:
            loc_payload = json.loads(resp.read().decode("utf-8"))
            assert loc_payload["source"]["source_type"] == "local"
            assert loc_payload["scan"]["total_commits"] == 1
    finally:
        server.shutdown()
        server.server_close()

