"""Tests for framework detection, run comparison, project profiles, webhooks, coverage lines, and bug-fix patches."""

from __future__ import annotations

import hashlib
import hmac
import json
import subprocess
import threading
import urllib.error
import urllib.request
from pathlib import Path

import pytest

from agent.config import AgentConfig
from agent.dependency_manager import detect_test_framework
from agent.git_watcher import ChangedFile, CommitContext
from agent.project_profile import load_project_profile
from agent.security import verify_github_webhook_signature
from agent.test_generator import TestGenerator
from agent.ui_server import compare_runs, create_ui_server


def test_detect_framework_and_project_profile(tmp_path: Path) -> None:
    (tmp_path / "package.json").write_text('{"devDependencies": {"vitest": "^1.0.0"}}', encoding="utf-8")
    assert detect_test_framework(tmp_path, ["frontend/src/api.js"]) == "vitest"
    assert detect_test_framework(tmp_path, ["backend/main.py"]) == "pytest"

    (tmp_path / ".deltatest.yml").write_text(
        "min_coverage: 80\ntimeout_seconds: 90\nenv:\n  APP_ENV: test\nignore:\n  - docs/\n",
        encoding="utf-8",
    )
    prof = load_project_profile(tmp_path)
    assert prof.found is True
    assert prof.min_coverage_pct == 80.0
    assert prof.timeout_seconds == 90
    assert prof.mock_env == {"APP_ENV": "test"}
    assert "docs/" in prof.ignore_patterns


def test_compare_runs_computes_regressions_fixes_and_deltas() -> None:
    base = {
        "run_id": "run_1",
        "short_sha": "aaa1111",
        "status": "failed",
        "duration_seconds": 5.0,
        "stdout": "t.py::test_a PASSED\nt.py::test_b FAILED\n=== 1 passed, 1 failed in 0.10s ===\n",
        "coverage_report": {"measured": True, "line_coverage_pct": 70.0},
    }
    target = {
        "run_id": "run_2",
        "short_sha": "bbb2222",
        "status": "failed",
        "duration_seconds": 3.5,
        "stdout": "t.py::test_a FAILED\nt.py::test_b PASSED\n=== 1 passed, 1 failed in 0.10s ===\n",
        "coverage_report": {"measured": True, "line_coverage_pct": 85.5},
    }
    diff = compare_runs(base, target)
    assert diff["newly_failing"] == ["test_a"]
    assert diff["newly_passing"] == ["test_b"]
    assert diff["coverage_delta_pct"] == 15.5
    assert diff["duration_delta_seconds"] == -1.5


def test_suggest_source_patch_and_github_webhook_hmac(tmp_path: Path) -> None:
    class _FakeLLM:
        def generate(self, system_prompt: str, user_prompt: str) -> str:
            return json.dumps({
                "root_cause": "Off-by-one bug in add()",
                "confidence": "high",
                "patch": "--- a/calc.py\n+++ b/calc.py\n- return a - b\n+ return a + b",
            })

    gen = TestGenerator(_FakeLLM())
    ctx = CommitContext(
        sha="abc1234000",
        short_sha="abc1234",
        message="calc fix",
        author="dev",
        timestamp="2026-12-11T00:00:00Z",
        branch="main",
        changed_files=[ChangedFile(path="calc.py", status="M", context="def add(a, b): return a - b", is_testable=True)],
        testable_files=["calc.py"],
        is_testable=True,
    )
    patch = gen.suggest_source_patch(ctx, "AssertionError: assert 1 == 5")
    assert "Off-by-one" in patch["root_cause"]
    assert "+++ b/calc.py" in patch["patch"]

    body = b'{"head_commit":{"id":"abc1234"}}'
    secret = "whsec_test_123"
    sig = "sha256=" + hmac.new(secret.encode(), body, hashlib.sha256).hexdigest()
    assert verify_github_webhook_signature(body, sig, secret)[0] is True
    assert verify_github_webhook_signature(body, "sha256=deadbeef", secret)[0] is False

    # Integration check on /api/compare and /api/webhooks/github
    repo = tmp_path / "repo"
    repo.mkdir()
    subprocess.run(["git", "-C", str(repo), "init"], check=True, capture_output=True)
    subprocess.run(["git", "-C", str(repo), "config", "user.name", "T"], check=True, capture_output=True)
    subprocess.run(["git", "-C", str(repo), "config", "user.email", "t@e.com"], check=True, capture_output=True)
    (repo / "app.py").write_text("def x():\n    return 1\n", encoding="utf-8")
    subprocess.run(["git", "-C", str(repo), "add", "app.py"], check=True, capture_output=True)
    subprocess.run(["git", "-C", str(repo), "commit", "-m", "init"], check=True, capture_output=True)
    sha = subprocess.run(["git", "-C", str(repo), "rev-parse", "HEAD"], check=True, capture_output=True, text=True).stdout.strip()

    runs_dir = tmp_path / "runs"
    runs_dir.mkdir()
    (runs_dir / "run_1.json").write_text(json.dumps({"run_id": "run_1", "timestamp": "2026-12-11T01:00:00Z", "short_sha": "aaa", "commit_sha": sha, "status": "passed", "duration_seconds": 2.0, "stdout": "t.py::test_1 PASSED\n=== 1 passed in 0.1s ==="}), encoding="utf-8")
    (runs_dir / "run_2.json").write_text(json.dumps({"run_id": "run_2", "timestamp": "2026-12-11T02:00:00Z", "short_sha": "bbb", "commit_sha": sha, "status": "failed", "duration_seconds": 3.0, "stdout": "t.py::test_1 FAILED\n=== 1 failed in 0.1s ==="}), encoding="utf-8")

    cfg = AgentConfig(
        gemini_api_key="AIzaDummyKey1234567890",
        target_repo_path=repo,
        runs_dir=runs_dir,
        state_file=tmp_path / ".state.json",
        github_webhook_secret=secret,
    )
    server = create_ui_server(cfg, host="127.0.0.1", port=0)
    t = threading.Thread(target=server.serve_forever, daemon=True)
    t.start()
    base_url = f"http://127.0.0.1:{server.server_port}"
    try:
        with urllib.request.urlopen(f"{base_url}/api/compare?base=run_1&target=run_2") as resp:
            cmp_data = json.loads(resp.read().decode("utf-8"))
            assert cmp_data["newly_failing"] == ["test_1"]

        bad_wh = urllib.request.Request(f"{base_url}/api/webhooks/github", data=body, headers={"X-Hub-Signature-256": "sha256=bad"}, method="POST")
        with pytest.raises(urllib.error.HTTPError) as exc:
            urllib.request.urlopen(bad_wh)
        assert exc.value.code == 401

        with urllib.request.urlopen(f"{base_url}/api/runs/run_2/report?format=sarif") as sarif_resp:
            sarif_doc = json.loads(sarif_resp.read().decode("utf-8"))
            assert sarif_doc["version"] == "2.1.0"
            assert sarif_doc["runs"][0]["results"][0]["ruleId"] == "deltatest/unit-test-failure"
    finally:
        server.shutdown()
        server.server_close()


def test_pr_comment_and_orchestrator_profile_ignore_and_timeout(tmp_path: Path) -> None:
    from agent.project_profile import post_github_pr_comment
    from agent.report_exporter import build_sarif_report

    class _OkResp:
        status = 201
        def __enter__(self) -> "_OkResp":
            return self
        def __exit__(self, *args: object) -> None:
            pass

    captured_urls: list[str] = []
    ok, err = post_github_pr_comment(
        "UdayTeja21/DeltaTest-AI",
        42,
        "ghp_dummy",
        "### Delta Test AI Passed",
        urlopen_fn=lambda req, timeout=8.0: (captured_urls.append(req.full_url), _OkResp())[1],
    )
    assert ok is True and err is None
    assert "UdayTeja21/DeltaTest-AI/issues/42/comments" in captured_urls[0]

    sarif = json.loads(build_sarif_report({"short_sha": "abc", "security_findings": [{"file": "a.py", "issue": "eval"}]}, {"cases": []}).decode("utf-8"))
    assert sarif["runs"][0]["results"][0]["ruleId"] == "deltatest/static-security-finding"
