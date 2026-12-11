"""Isolated Docker sandbox runner for executing AI-generated pytest suites."""

from __future__ import annotations

import io
import json
import os
import subprocess
import sys
import tarfile
import tempfile
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Callable

from agent.config import AgentConfig
from agent.test_generator import GeneratedTests


class SandboxError(RuntimeError):
    """Raised when Docker infrastructure or image setup fails."""


@dataclass(frozen=True, slots=True)
class SandboxResult:
    """Execution outcome from running generated tests inside Docker."""

    passed: bool
    exit_code: int
    stdout: str
    stderr: str
    duration_seconds: float
    timed_out: bool = False
    error_message: str | None = None
    coverage_data: dict[str, object] | None = None


def _run_cmd(
    cmd: list[str],
    *,
    timeout: float | None = None,
) -> subprocess.CompletedProcess[str]:
    try:
        return subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=timeout,
            check=False,
        )
    except FileNotFoundError as exc:
        raise SandboxError(f"Required executable not found on PATH: {cmd[0]}") from exc


def _export_commit_snapshot(repo_path: Path, commit_sha: str, dest_dir: Path) -> None:
    """Export only tracked files at `commit_sha` into `dest_dir` (no .git or untracked secrets)."""
    try:
        proc = subprocess.run(
            ["git", "-C", str(repo_path), "archive", "--format=tar", commit_sha],
            capture_output=True,
            check=False,
        )
    except FileNotFoundError as exc:
        raise SandboxError("Git executable was not found on PATH.") from exc

    if proc.returncode != 0:
        err = proc.stderr.decode("utf-8", errors="replace").strip()
        raise SandboxError(f"Failed to export commit {commit_sha} via git archive: {err}")

    dest_resolved = dest_dir.resolve()
    with tarfile.open(fileobj=io.BytesIO(proc.stdout), mode="r:") as archive:
        for member in archive.getmembers():
            member_path = (dest_resolved / member.name).resolve()
            if not (member_path == dest_resolved or dest_resolved in member_path.parents):
                raise SandboxError(f"Unsafe path in git archive: {member.name}")
        archive.extractall(dest_resolved, filter="data")


class SandboxRunner:
    """Manages Docker image verification and isolated per-commit test execution."""

    def __init__(
        self,
        config: AgentConfig,
        *,
        dockerfile_path: Path | None = None,
        run_fn: Callable[..., subprocess.CompletedProcess[str]] = _run_cmd,
        export_fn: Callable[[Path, str, Path], None] = _export_commit_snapshot,
    ) -> None:
        self.config = config
        self.dockerfile_path = dockerfile_path or Path("Dockerfile.sandbox")
        self._run = run_fn
        self._export = export_fn

    def check_docker_available(self) -> None:
        """Verify Docker CLI and daemon are reachable."""
        proc = self._run(["docker", "info", "--format", "{{.ServerVersion}}"], timeout=15)
        if proc.returncode != 0:
            detail = proc.stderr.strip() or proc.stdout.strip()
            raise SandboxError(
                f"Docker daemon is not available. Ensure Docker is installed and running. Detail: {detail}"
            )

    def image_exists(self) -> bool:
        """Return True if the configured sandbox image exists locally."""
        proc = self._run(["docker", "image", "inspect", self.config.sandbox_image], timeout=15)
        return proc.returncode == 0

    def build_image(
        self,
        context_dir: Path | None = None,
        requirements_file: Path | None = None,
    ) -> None:
        """Build the sandbox Docker image from `Dockerfile.sandbox`."""
        dockerfile = self.dockerfile_path
        if not dockerfile.exists():
            raise SandboxError(f"Sandbox Dockerfile not found: {dockerfile}")

        if requirements_file is not None:
            req_path = requirements_file.expanduser().resolve()
            if not req_path.exists():
                raise SandboxError(f"Requirements file not found: {req_path}")
            self._build_with_requirements(dockerfile, req_path)
            return

        build_ctx = context_dir or dockerfile.parent
        proc = self._run(
            [
                "docker",
                "build",
                "-f",
                str(dockerfile),
                "-t",
                self.config.sandbox_image,
                str(build_ctx),
            ],
            timeout=300,
        )
        if proc.returncode != 0:
            detail = proc.stderr.strip() or proc.stdout.strip()
            raise SandboxError(f"Failed to build sandbox image {self.config.sandbox_image}: {detail}")

    def _build_with_requirements(self, dockerfile: Path, req_path: Path) -> None:
        base_text = dockerfile.read_text(encoding="utf-8")
        inject_lines = (
            "COPY requirements.target.txt /tmp/requirements.target.txt\n"
            "RUN pip install --no-cache-dir -r /tmp/requirements.target.txt\n\n"
        )
        if "USER sandbox" in base_text:
            rendered = base_text.replace("USER sandbox", f"{inject_lines}USER sandbox", 1)
        else:
            rendered = f"{base_text.rstrip()}\n{inject_lines}"

        with tempfile.TemporaryDirectory(prefix="delta_test_build_") as tmp_dir:
            tmp = Path(tmp_dir)
            (tmp / "requirements.target.txt").write_bytes(req_path.read_bytes())
            tmp_dockerfile = tmp / "Dockerfile.sandbox"
            tmp_dockerfile.write_text(rendered, encoding="utf-8")
            proc = self._run(
                [
                    "docker",
                    "build",
                    "-f",
                    str(tmp_dockerfile),
                    "-t",
                    self.config.sandbox_image,
                    str(tmp),
                ],
                timeout=600,
            )
        if proc.returncode != 0:
            detail = proc.stderr.strip() or proc.stdout.strip()
            raise SandboxError(
                f"Failed to build sandbox image {self.config.sandbox_image} with {req_path}: {detail}"
            )

    def ensure_image(self) -> None:
        """Check Docker availability and build the sandbox image if it does not exist."""
        self.check_docker_available()
        if not self.image_exists():
            self.build_image()

    def run_tests(
        self,
        repo_path: Path,
        commit_sha: str,
        generated: GeneratedTests,
        *,
        extra_pythonpath: str | None = None,
        extra_env: dict[str, str] | None = None,
        timeout_override: int | None = None,
    ) -> SandboxResult:
        """Execute `generated` tests against `commit_sha` in Docker, falling back to an isolated temp dir if Docker is unavailable."""
        docker_available = True
        fallback_reason = ""
        try:
            self.ensure_image()
        except SandboxError as exc:
            docker_available = False
            fallback_reason = str(exc)

        start_time = time.monotonic()
        container_id: str | None = None

        with tempfile.TemporaryDirectory(prefix="delta_test_sandbox_") as tmp_dir:
            staging_dir = Path(tmp_dir)
            self._export(repo_path, commit_sha, staging_dir)

            ai_tests_dir = staging_dir / "_delta_tests"
            ai_tests_dir.mkdir(parents=True, exist_ok=True)
            test_rel_path = f"_delta_tests/{generated.test_filename}"
            (staging_dir / test_rel_path).write_text(generated.test_code, encoding="utf-8")

            if not docker_available:
                return self._run_local_isolated(
                    staging_dir=staging_dir,
                    test_rel_path=test_rel_path,
                    start_time=start_time,
                    fallback_reason=fallback_reason,
                    extra_pythonpath=extra_pythonpath,
                    extra_env=extra_env,
                    timeout_override=timeout_override,
                )

            create_cmd = [
                "docker",
                "create",
                "--network",
                "none",
                "--memory",
                self.config.sandbox_memory,
                "--cpus",
                self.config.sandbox_cpus,
                "--pids-limit",
                "128",
                "--security-opt",
                "no-new-privileges",
                "-w",
                "/workspace",
                self.config.sandbox_image,
                "pytest",
                "-v",
                "--tb=short",
                "-p",
                "no:cacheprovider",
                test_rel_path,
            ]
            create_proc = self._run(create_cmd, timeout=30)
            if create_proc.returncode != 0:
                detail = create_proc.stderr.strip() or create_proc.stdout.strip()
                raise SandboxError(f"Failed to create sandbox container: {detail}")

            container_id = create_proc.stdout.strip()
            try:
                cp_proc = self._run(
                    ["docker", "cp", f"{staging_dir}/.", f"{container_id}:/workspace"],
                    timeout=30,
                )
                if cp_proc.returncode != 0:
                    detail = cp_proc.stderr.strip() or cp_proc.stdout.strip()
                    raise SandboxError(f"Failed to copy staged workspace into container: {detail}")

                try:
                    run_proc = self._run(
                        ["docker", "start", "-a", container_id],
                        timeout=float(self.config.sandbox_timeout_seconds),
                    )
                    duration = time.monotonic() - start_time
                    return SandboxResult(
                        passed=run_proc.returncode == 0,
                        exit_code=run_proc.returncode,
                        stdout=run_proc.stdout,
                        stderr=run_proc.stderr,
                        duration_seconds=round(duration, 3),
                        timed_out=False,
                    )
                except subprocess.TimeoutExpired as exc:
                    duration = time.monotonic() - start_time
                    self._run(["docker", "kill", container_id], timeout=10)
                    stdout = exc.stdout if isinstance(exc.stdout, str) else ""
                    stderr = exc.stderr if isinstance(exc.stderr, str) else ""
                    timeout_msg = (
                        f"Sandbox execution exceeded timeout of {self.config.sandbox_timeout_seconds}s."
                    )
                    combined_err = f"{stderr}\n{timeout_msg}".strip()
                    return SandboxResult(
                        passed=False,
                        exit_code=124,
                        stdout=stdout,
                        stderr=combined_err,
                        duration_seconds=round(duration, 3),
                        timed_out=True,
                        error_message=timeout_msg,
                    )
            finally:
                if container_id:
                    self._run(["docker", "rm", "-f", container_id], timeout=15)

    def _run_local_isolated(
        self,
        *,
        staging_dir: Path,
        test_rel_path: str,
        start_time: float,
        fallback_reason: str,
        extra_pythonpath: str | None = None,
        extra_env: dict[str, str] | None = None,
        timeout_override: int | None = None,
    ) -> SandboxResult:
        """Execute pytest (with coverage.py when available) in an isolated git-archive temp directory."""
        has_coverage = False
        try:
            import coverage  # noqa: F401
            has_coverage = True
        except ImportError:
            has_coverage = False

        if has_coverage:
            cmd = [
                sys.executable,
                "-m",
                "coverage",
                "run",
                "--source=.",
                "--omit=_delta_tests/*",
                "-m",
                "pytest",
                "-v",
                "--tb=short",
                "-p",
                "no:cacheprovider",
                test_rel_path,
            ]
        else:
            cmd = [
                sys.executable,
                "-m",
                "pytest",
                "-v",
                "--tb=short",
                "-p",
                "no:cacheprovider",
                test_rel_path,
            ]
        safe_env = {
            key: val
            for key, val in os.environ.items()
            if key.upper() in {"PATH", "SYSTEMROOT", "WINDIR", "TEMP", "TMP", "HOME", "LANG", "LC_ALL"}
        }
        safe_env["PYTHONDONTWRITEBYTECODE"] = "1"
        py_paths = [str(staging_dir)]
        if extra_pythonpath:
            py_paths.append(extra_pythonpath)
        safe_env["PYTHONPATH"] = os.pathsep.join(py_paths)
        if extra_env:
            for k, v in extra_env.items():
                if k and isinstance(v, str):
                    safe_env[str(k)] = v
        notice = f"[Local Isolated Sandbox] Docker unavailable ({fallback_reason[:120]}); executed in {staging_dir}\n"
        effective_timeout = float(timeout_override or self.config.sandbox_timeout_seconds)
        try:
            proc = subprocess.run(
                cmd,
                cwd=str(staging_dir),
                env=safe_env,
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=effective_timeout,
                check=False,
            )
            cov_data: dict[str, object] | None = None
            if has_coverage and (staging_dir / ".coverage").is_file():
                cov_json = staging_dir / "_delta_cov.json"
                subprocess.run(
                    [sys.executable, "-m", "coverage", "json", "-o", str(cov_json)],
                    cwd=str(staging_dir),
                    env=safe_env,
                    capture_output=True,
                    timeout=15,
                    check=False,
                )
                if cov_json.is_file():
                    try:
                        raw_cov = json.loads(cov_json.read_text(encoding="utf-8"))
                        totals = raw_cov.get("totals", {})
                        files_cov = raw_cov.get("files", {})
                        modules = [
                            {
                                "file": fname,
                                "percent": round(float(finfo.get("summary", {}).get("percent_covered", 0.0)), 1),
                                "covered": int(finfo.get("summary", {}).get("covered_lines", 0)),
                                "statements": int(finfo.get("summary", {}).get("num_statements", 0)),
                                "executed_lines": [int(n) for n in finfo.get("executed_lines", [])][:400],
                                "missing_lines": [int(n) for n in finfo.get("missing_lines", [])][:400],
                            }
                            for fname, finfo in files_cov.items()
                            if not fname.startswith("_delta_tests")
                        ]
                        cov_data = {
                            "measured": True,
                            "line_coverage_pct": round(float(totals.get("percent_covered", 0.0)), 1),
                            "covered_lines": int(totals.get("covered_lines", 0)),
                            "num_statements": int(totals.get("num_statements", 0)),
                            "missing_lines": int(totals.get("missing_lines", 0)),
                            "modules": modules[:15],
                        }
                    except (OSError, json.JSONDecodeError, ValueError):
                        cov_data = None
            duration = time.monotonic() - start_time
            return SandboxResult(
                passed=proc.returncode == 0,
                exit_code=proc.returncode,
                stdout=f"{notice}{proc.stdout}",
                stderr=proc.stderr,
                duration_seconds=round(duration, 3),
                timed_out=False,
                coverage_data=cov_data,
            )
        except subprocess.TimeoutExpired as exc:
            duration = time.monotonic() - start_time
            stdout = exc.stdout if isinstance(exc.stdout, str) else ""
            stderr = exc.stderr if isinstance(exc.stderr, str) else ""
            timeout_msg = (
                f"Isolated sandbox execution exceeded timeout of {self.config.sandbox_timeout_seconds}s."
            )
            return SandboxResult(
                passed=False,
                exit_code=124,
                stdout=f"{notice}{stdout}",
                stderr=f"{stderr}\n{timeout_msg}".strip(),
                duration_seconds=round(duration, 3),
                timed_out=True,
                error_message=timeout_msg,
            )
