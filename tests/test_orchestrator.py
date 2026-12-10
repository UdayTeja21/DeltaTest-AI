"""End-to-end unit tests for Orchestrator, bounded self-correction, reports, and CLI."""

from __future__ import annotations

import json
import subprocess
from pathlib import Path

from agent.cli import main as cli_main
from agent.config import AgentConfig
from agent.orchestrator import Orchestrator
from agent.sandbox_runner import SandboxResult
from agent.test_generator import LLMProvider, TestGenerator


def _git(repo: Path, *args: str) -> str:
    proc = subprocess.run(
        ["git", "-C", str(repo), *args],
        capture_output=True,
        text=True,
        check=True,
    )
    return proc.stdout.strip()


def _create_repo_with_python_commit(tmp_path: Path) -> tuple[Path, str]:
    repo = tmp_path / "target_repo"
    repo.mkdir()
    _git(repo, "init")
    _git(repo, "config", "user.name", "Test")
    _git(repo, "config", "user.email", "test@example.com")
    (repo / "math_ops.py").write_text(
        "def multiply(a: int, b: int) -> int:\n    return a * b\n",
        encoding="utf-8",
    )
    _git(repo, "add", "math_ops.py")
    _git(repo, "commit", "-m", "feat: add multiply")
    sha = _git(repo, "rev-parse", "HEAD")
    return repo, sha


class _StubProvider:
    def __init__(self, responses: list[str]) -> None:
        self._responses = list(responses)
        self.calls = 0

    def generate(self, system_prompt: str, user_prompt: str) -> str:
        idx = min(self.calls, len(self._responses) - 1)
        self.calls += 1
        return self._responses[idx]


class _StubSandbox:
    def __init__(self, results: list[SandboxResult]) -> None:
        self._results = list(results)
        self.calls = 0

    def run_tests(self, repo_path: Path, commit_sha: str, generated: object) -> SandboxResult:
        idx = min(self.calls, len(self._results) - 1)
        self.calls += 1
        return self._results[idx]


def _make_config(tmp_path: Path, repo: Path) -> AgentConfig:
    return AgentConfig(
        gemini_api_key="test-key",
        target_repo_path=repo,
        runs_dir=tmp_path / "runs",
        state_file=tmp_path / ".agent_state.json",
        max_repair_attempts=1,
    )


def test_orchestrator_bounded_repair_succeeds_on_second_attempt(tmp_path: Path) -> None:
    repo, sha = _create_repo_with_python_commit(tmp_path)
    cfg = _make_config(tmp_path, repo)

    initial_resp = json.dumps(
        {
            "target_files": ["math_ops.py"],
            "rationale": "Initial test",
            "test_code": "from math_ops import multiply\n\ndef test_mul():\n    assert multiply(2, 3) == 99\n",
        }
    )
    repaired_resp = json.dumps(
        {
            "target_files": ["math_ops.py"],
            "rationale": "Repaired assertion",
            "test_code": "from math_ops import multiply\n\ndef test_mul():\n    assert multiply(2, 3) == 6\n",
        }
    )
    provider: LLMProvider = _StubProvider([initial_resp, repaired_resp])
    sandbox = _StubSandbox(
        [
            SandboxResult(passed=False, exit_code=1, stdout="AssertionError", stderr="", duration_seconds=0.5),
            SandboxResult(passed=True, exit_code=0, stdout="1 passed", stderr="", duration_seconds=0.4),
        ]
    )

    logs: list[str] = []
    orch = Orchestrator(
        cfg,
        test_generator=TestGenerator(provider),
        sandbox_runner=sandbox,  # type: ignore[arg-type]
        output_fn=logs.append,
    )
    report = orch.process_commit(sha)

    assert report.status == "passed"
    assert report.attempts == 2
    assert report.repair_attempted is True
    assert report.report_path is not None and Path(report.report_path).exists()
    assert report.generated_test_path is not None and Path(report.generated_test_path).exists()

    saved_json = json.loads(Path(report.report_path).read_text(encoding="utf-8"))
    assert saved_json["status"] == "passed"
    assert saved_json["commit_sha"] == sha
    assert any("[DIFF]" in line for line in logs)
    assert any("[GEN]" in line for line in logs)
    assert any("[SANDBOX]" in line for line in logs)
    assert any("[RESULT]" in line for line in logs)


def test_orchestrator_never_exceeds_one_repair_attempt(tmp_path: Path) -> None:
    repo, sha = _create_repo_with_python_commit(tmp_path)
    cfg = _make_config(tmp_path, repo)

    resp = json.dumps(
        {
            "target_files": ["math_ops.py"],
            "rationale": "Still failing",
            "test_code": "def test_fail():\n    assert False\n",
        }
    )
    provider = _StubProvider([resp, resp, resp])
    sandbox = _StubSandbox(
        [
            SandboxResult(passed=False, exit_code=1, stdout="fail 1", stderr="", duration_seconds=0.2),
            SandboxResult(passed=False, exit_code=1, stdout="fail 2", stderr="", duration_seconds=0.2),
        ]
    )

    orch = Orchestrator(
        cfg,
        test_generator=TestGenerator(provider),
        sandbox_runner=sandbox,  # type: ignore[arg-type]
        output_fn=lambda _: None,
    )
    report = orch.process_commit(sha)

    assert report.status == "failed"
    assert report.attempts == 2
    assert report.repair_attempted is True
    assert provider.calls == 2
    assert sandbox.calls == 2


def test_cli_run_commit_skips_non_code_commit_with_zero_exit(
    tmp_path: Path, monkeypatch: object
) -> None:
    repo = tmp_path / "docs_repo"
    repo.mkdir()
    _git(repo, "init")
    _git(repo, "config", "user.name", "Test")
    _git(repo, "config", "user.email", "test@example.com")
    (repo / "NOTES.md").write_text("# Notes\n", encoding="utf-8")
    _git(repo, "add", "NOTES.md")
    _git(repo, "commit", "-m", "docs: notes")

    env_file = tmp_path / ".env"
    env_file.write_text(
        "\n".join(
            [
                "GEMINI_API_KEY=dummy-key",
                f"TARGET_REPO_PATH={repo}",
                f"RUNS_DIR={tmp_path / 'runs'}",
                f"STATE_FILE={tmp_path / '.agent_state.json'}",
            ]
        ),
        encoding="utf-8",
    )

    exit_code = cli_main(["--env-file", str(env_file), "run-commit", "HEAD"])
    assert exit_code == 0
    reports = list((tmp_path / "runs").glob("run_*.json"))
    assert len(reports) == 1
    data = json.loads(reports[0].read_text(encoding="utf-8"))
    assert data["status"] == "skipped"


def test_orchestrator_watch_initializes_and_detects_new_commit(tmp_path: Path) -> None:
    repo, sha1 = _create_repo_with_python_commit(tmp_path)
    cfg = _make_config(tmp_path, repo)

    resp = json.dumps(
        {
            "target_files": ["math_ops.py"],
            "rationale": "Test subtract",
            "test_code": "def test_sub():\n    assert 5 - 2 == 3\n",
        }
    )
    provider = _StubProvider([resp])
    sandbox = _StubSandbox(
        [SandboxResult(passed=True, exit_code=0, stdout="1 passed", stderr="", duration_seconds=0.1)]
    )
    orch = Orchestrator(
        cfg,
        test_generator=TestGenerator(provider),
        sandbox_runner=sandbox,  # type: ignore[arg-type]
        output_fn=lambda _: None,
        sleep_fn=lambda _: None,
    )

    # First watch --once initializes state at sha1 without running
    orch.watch(include_head=False, once=True)
    state = json.loads(cfg.state_file.read_text(encoding="utf-8"))
    assert state["last_processed_sha"] == sha1
    assert provider.calls == 0

    # Add a new commit and poll once -> should process sha2
    (repo / "math_ops.py").write_text(
        "def subtract(a: int, b: int) -> int:\n    return a - b\n",
        encoding="utf-8",
    )
    _git(repo, "add", "math_ops.py")
    _git(repo, "commit", "-m", "feat: add subtract")
    sha2 = _git(repo, "rev-parse", "HEAD")

    orch.watch(once=True)
    state_after = json.loads(cfg.state_file.read_text(encoding="utf-8"))
    assert state_after["last_processed_sha"] == sha2
    assert provider.calls == 1
    assert sandbox.calls == 1


def test_orchestrator_repairs_initial_syntax_error(tmp_path: Path) -> None:
    repo, sha = _create_repo_with_python_commit(tmp_path)
    cfg = _make_config(tmp_path, repo)

    broken_resp = json.dumps(
        {
            "target_files": ["math_ops.py"],
            "rationale": "Broken syntax",
            "test_code": "def test_bad(:\n    assert True\n",
        }
    )
    fixed_resp = json.dumps(
        {
            "target_files": ["math_ops.py"],
            "rationale": "Repaired syntax",
            "test_code": "def test_good():\n    assert True\n",
        }
    )
    provider = _StubProvider([broken_resp, fixed_resp])
    sandbox = _StubSandbox(
        [SandboxResult(passed=True, exit_code=0, stdout="1 passed", stderr="", duration_seconds=0.3)]
    )

    orch = Orchestrator(
        cfg,
        test_generator=TestGenerator(provider),
        sandbox_runner=sandbox,  # type: ignore[arg-type]
        output_fn=lambda _: None,
    )
    report = orch.process_commit(sha)

    assert report.status == "passed"
    assert report.repair_attempted is True
    assert report.attempts == 1
    assert provider.calls == 2
    assert sandbox.calls == 1

