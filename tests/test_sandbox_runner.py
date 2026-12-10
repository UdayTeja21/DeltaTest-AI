"""Unit tests for Docker sandbox command construction, isolation flags, and timeouts."""

from __future__ import annotations

import subprocess
from pathlib import Path

from agent.config import AgentConfig
from agent.sandbox_runner import SandboxRunner
from agent.test_generator import GeneratedTests


def _make_config(tmp_path: Path) -> AgentConfig:
    return AgentConfig(
        gemini_api_key="test-key",
        target_repo_path=tmp_path,
        sandbox_image="delta-test-sandbox:latest",
        sandbox_timeout_seconds=15,
        sandbox_memory="256m",
        sandbox_cpus="0.5",
        runs_dir=tmp_path / "runs",
        state_file=tmp_path / ".agent_state.json",
    )


def _sample_generated() -> GeneratedTests:
    return GeneratedTests(
        test_code="def test_pass():\n    assert 1 + 1 == 2\n",
        target_files=["app.py"],
        rationale="Basic check",
        test_filename="test_delta_abc1234.py",
    )


def test_sandbox_runner_uses_network_none_and_resource_limits(tmp_path: Path) -> None:
    recorded_cmds: list[list[str]] = []

    def fake_run(cmd: list[str], *, timeout: float | None = None) -> subprocess.CompletedProcess[str]:
        recorded_cmds.append(cmd)
        if cmd[:3] == ["docker", "create", "--network"]:
            return subprocess.CompletedProcess(cmd, 0, stdout="container-123\n", stderr="")
        if cmd[:2] == ["docker", "start"]:
            return subprocess.CompletedProcess(cmd, 0, stdout="1 passed in 0.05s\n", stderr="")
        return subprocess.CompletedProcess(cmd, 0, stdout="", stderr="")

    def fake_export(repo: Path, sha: str, dest: Path) -> None:
        (dest / "app.py").write_text("x = 1\n", encoding="utf-8")

    runner = SandboxRunner(_make_config(tmp_path), run_fn=fake_run, export_fn=fake_export)
    result = runner.run_tests(tmp_path, "abc1234", _sample_generated())

    assert result.passed is True
    assert result.exit_code == 0
    assert "1 passed" in result.stdout

    create_cmd = next(c for c in recorded_cmds if c[:2] == ["docker", "create"])
    assert "--network" in create_cmd and create_cmd[create_cmd.index("--network") + 1] == "none"
    assert "--memory" in create_cmd and create_cmd[create_cmd.index("--memory") + 1] == "256m"
    assert "--cpus" in create_cmd and create_cmd[create_cmd.index("--cpus") + 1] == "0.5"
    assert any(c[:3] == ["docker", "rm", "-f"] for c in recorded_cmds)


def test_sandbox_runner_kills_container_on_timeout(tmp_path: Path) -> None:
    recorded_cmds: list[list[str]] = []

    def fake_run(cmd: list[str], *, timeout: float | None = None) -> subprocess.CompletedProcess[str]:
        recorded_cmds.append(cmd)
        if cmd[:2] == ["docker", "create"]:
            return subprocess.CompletedProcess(cmd, 0, stdout="container-timeout\n", stderr="")
        if cmd[:2] == ["docker", "start"]:
            raise subprocess.TimeoutExpired(cmd=cmd, timeout=15, output="partial", stderr="")
        return subprocess.CompletedProcess(cmd, 0, stdout="", stderr="")

    runner = SandboxRunner(
        _make_config(tmp_path),
        run_fn=fake_run,
        export_fn=lambda repo, sha, dest: None,
    )
    result = runner.run_tests(tmp_path, "abc1234", _sample_generated())

    assert result.passed is False
    assert result.timed_out is True
    assert result.exit_code == 124
    assert any(c == ["docker", "kill", "container-timeout"] for c in recorded_cmds)
    assert any(c == ["docker", "rm", "-f", "container-timeout"] for c in recorded_cmds)


def test_sandbox_runner_build_image_with_requirements(tmp_path: Path) -> None:
    dockerfile = tmp_path / "Dockerfile.sandbox"
    dockerfile.write_text("FROM python:3.12-slim\nUSER sandbox\n", encoding="utf-8")
    req_file = tmp_path / "requirements.txt"
    req_file.write_text("fastapi==0.115.0\n", encoding="utf-8")

    built_dockerfiles: list[str] = []

    def fake_run(cmd: list[str], *, timeout: float | None = None) -> subprocess.CompletedProcess[str]:
        if cmd[:2] == ["docker", "build"]:
            df_path = Path(cmd[cmd.index("-f") + 1])
            built_dockerfiles.append(df_path.read_text(encoding="utf-8"))
        return subprocess.CompletedProcess(cmd, 0, stdout="", stderr="")

    runner = SandboxRunner(_make_config(tmp_path), dockerfile_path=dockerfile, run_fn=fake_run)
    runner.build_image(requirements_file=req_file)

    assert len(built_dockerfiles) == 1
    assert "requirements.target.txt" in built_dockerfiles[0]
    assert built_dockerfiles[0].index("pip install") < built_dockerfiles[0].index("USER sandbox")

