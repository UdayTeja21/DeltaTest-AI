"""End-to-end orchestration pipeline for Delta Test AI."""

from __future__ import annotations

import json
import time
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Callable, Literal

from agent.config import AgentConfig
from agent.git_watcher import (
    CommitContext,
    GitError,
    ensure_git_repo,
    extract_commit_context,
    get_current_branch,
    get_new_commits,
    load_state,
    resolve_commit_sha,
    save_state,
)
from agent.sandbox_runner import SandboxError, SandboxResult, SandboxRunner
from agent.test_generator import (
    GeneratedTests,
    LLMProviderError,
    TestGenerator,
    create_provider,
)

RunStatus = Literal["passed", "failed", "skipped", "error"]


@dataclass(slots=True)
class RunReport:
    """Structured JSON-serializable report for a single commit evaluation."""

    run_id: str
    timestamp: str
    commit_sha: str
    short_sha: str
    commit_message: str
    status: RunStatus
    duration_seconds: float
    skip_reason: str | None = None
    target_files: list[str] = field(default_factory=list)
    rationale: str | None = None
    generated_test_path: str | None = None
    attempts: int = 0
    repair_attempted: bool = False
    sandbox_exit_code: int | None = None
    stdout: str = ""
    stderr: str = ""
    error: str | None = None
    report_path: str | None = None

    def to_dict(self) -> dict[str, object]:
        return asdict(self)


class Orchestrator:
    """Coordinates commit watching, diff extraction, LLM generation, and sandbox runs."""

    def __init__(
        self,
        config: AgentConfig,
        *,
        test_generator: TestGenerator | None = None,
        sandbox_runner: SandboxRunner | None = None,
        output_fn: Callable[[str], None] = print,
        sleep_fn: Callable[[float], None] = time.sleep,
    ) -> None:
        self.config = config
        self.test_generator = test_generator or TestGenerator(create_provider(config))
        self.sandbox_runner = sandbox_runner or SandboxRunner(config)
        self._out = output_fn
        self._sleep = sleep_fn

    def process_commit(self, commit_ref: str, *, allow_repair: bool = True) -> RunReport:
        """Run the full Delta Test AI pipeline on a single commit ref or SHA."""
        started = time.monotonic()
        now = datetime.now(timezone.utc)
        ts_iso = now.isoformat()
        ts_slug = now.strftime("%Y%m%dT%H%M%SZ")

        commit: CommitContext | None = None
        generated: GeneratedTests | None = None
        generated_path: Path | None = None
        sandbox_result: SandboxResult | None = None
        attempts = 0
        repair_attempted = False

        try:
            self._out(f"[DIFF] Inspecting commit {commit_ref} in {self.config.target_repo_path}...")
            commit = extract_commit_context(self.config.target_repo_path, commit_ref)

            if not commit.is_testable:
                self._out(f"[DIFF] Commit {commit.short_sha} skipped: {commit.skip_reason}")
                report = RunReport(
                    run_id=f"run_{ts_slug}_{commit.short_sha}",
                    timestamp=ts_iso,
                    commit_sha=commit.sha,
                    short_sha=commit.short_sha,
                    commit_message=commit.message,
                    status="skipped",
                    skip_reason=commit.skip_reason,
                    duration_seconds=round(time.monotonic() - started, 3),
                )
                return self._finalize_report(report, ts_slug)

            self._out(
                f"[DIFF] Found {len(commit.testable_files)} testable file(s): "
                + ", ".join(commit.testable_files)
            )
            self._out(
                f"[GEN] Generating pytest unit tests using {self.config.llm_provider} "
                f"({self.config.gemini_model})..."
            )
            generated = self.test_generator.generate_tests(commit)
            generated_path = self._write_generated_test(generated)
            self._out(f"[GEN] Wrote generated test suite to {generated_path}")

            self._out(
                f"[SANDBOX] Running {generated.test_filename} in Docker ({self.config.sandbox_image}, "
                f"--network none, mem={self.config.sandbox_memory}, cpus={self.config.sandbox_cpus})..."
            )
            attempts = 1
            sandbox_result = self.sandbox_runner.run_tests(
                self.config.target_repo_path,
                commit.sha,
                generated,
            )

            max_repairs = min(self.config.max_repair_attempts, 1) if allow_repair else 0
            if not sandbox_result.passed and not sandbox_result.timed_out and max_repairs >= 1:
                repair_attempted = True
                self._out(
                    f"[SANDBOX] Initial run failed (exit code {sandbox_result.exit_code}). "
                    "Attempting bounded self-correction (1/1)..."
                )
                failure_feedback = self._format_failure_feedback(sandbox_result)
                self._out("[GEN] Requesting repaired pytest code from LLM...")
                generated = self.test_generator.repair_tests(commit, generated, failure_feedback)
                generated_path = self._write_generated_test(generated)
                self._out(f"[GEN] Updated generated test suite at {generated_path}")

                self._out("[SANDBOX] Re-running repaired tests in Docker sandbox...")
                attempts = 2
                sandbox_result = self.sandbox_runner.run_tests(
                    self.config.target_repo_path,
                    commit.sha,
                    generated,
                )

            status: RunStatus = "passed" if sandbox_result.passed else "failed"
            report = RunReport(
                run_id=f"run_{ts_slug}_{commit.short_sha}",
                timestamp=ts_iso,
                commit_sha=commit.sha,
                short_sha=commit.short_sha,
                commit_message=commit.message,
                status=status,
                target_files=generated.target_files,
                rationale=generated.rationale,
                generated_test_path=str(generated_path) if generated_path else None,
                attempts=attempts,
                repair_attempted=repair_attempted,
                duration_seconds=round(time.monotonic() - started, 3),
                sandbox_exit_code=sandbox_result.exit_code,
                stdout=sandbox_result.stdout,
                stderr=sandbox_result.stderr,
                error=sandbox_result.error_message,
            )
            return self._finalize_report(report, ts_slug)

        except (GitError, LLMProviderError, SandboxError, OSError) as exc:
            short_sha = commit.short_sha if commit else commit_ref[:7]
            full_sha = commit.sha if commit else commit_ref
            message = commit.message if commit else ""
            report = RunReport(
                run_id=f"run_{ts_slug}_{short_sha}",
                timestamp=ts_iso,
                commit_sha=full_sha,
                short_sha=short_sha,
                commit_message=message,
                status="error",
                target_files=generated.target_files if generated else [],
                rationale=generated.rationale if generated else None,
                generated_test_path=str(generated_path) if generated_path else None,
                attempts=attempts,
                repair_attempted=repair_attempted,
                duration_seconds=round(time.monotonic() - started, 3),
                sandbox_exit_code=sandbox_result.exit_code if sandbox_result else None,
                stdout=sandbox_result.stdout if sandbox_result else "",
                stderr=sandbox_result.stderr if sandbox_result else "",
                error=str(exc),
            )
            return self._finalize_report(report, ts_slug)

    def watch(self, *, include_head: bool = False, once: bool = False) -> None:
        """Continuously poll the target Git repo for new commits and run tests."""
        repo = self.config.target_repo_path
        ensure_git_repo(repo)
        branch = self.config.target_branch or get_current_branch(repo)
        state = load_state(self.config.state_file)
        last_sha = state.get("last_processed_sha")

        if not last_sha:
            head_sha = resolve_commit_sha(repo, self.config.target_branch or "HEAD")
            if include_head:
                self._out(
                    f"[WATCH] No prior state found. Processing current HEAD {head_sha[:7]} first..."
                )
                self.process_commit(head_sha)
            else:
                self._out(
                    f"[WATCH] Initialized state at HEAD {head_sha[:7]} on {branch}. "
                    "Waiting for new commits..."
                )
            save_state(self.config.state_file, head_sha, branch)
            last_sha = head_sha
            if once:
                return
        else:
            self._out(
                f"[WATCH] Monitoring {repo} (branch={branch}) from last commit {last_sha[:7]} "
                f"every {self.config.poll_interval_seconds}s..."
            )

        try:
            while True:
                head_sha, new_commits = get_new_commits(
                    repo,
                    last_sha,
                    branch=self.config.target_branch,
                )
                if new_commits:
                    self._out(f"[WATCH] Detected {len(new_commits)} new commit(s).")
                    for sha in new_commits:
                        self.process_commit(sha)
                        last_sha = sha
                        current_branch = self.config.target_branch or get_current_branch(repo)
                        save_state(self.config.state_file, sha, current_branch)
                elif head_sha != last_sha:
                    # Branch pointer moved without forward commits (e.g. fast-backward reset)
                    last_sha = head_sha
                    save_state(self.config.state_file, head_sha, branch)

                if once:
                    return
                self._sleep(self.config.poll_interval_seconds)
        except KeyboardInterrupt:
            self._out("\n[WATCH] Stopped by user.")

    def _write_generated_test(self, generated: GeneratedTests) -> Path:
        out_dir = self.config.generated_tests_dir
        out_dir.mkdir(parents=True, exist_ok=True)
        path = out_dir / generated.test_filename
        path.write_text(generated.test_code, encoding="utf-8")
        return path

    def _finalize_report(self, report: RunReport, ts_slug: str) -> RunReport:
        self.config.runs_dir.mkdir(parents=True, exist_ok=True)
        report_file = self.config.runs_dir / f"run_{ts_slug}_{report.short_sha}.json"
        # Avoid overwriting if two runs happen within the same second on the same SHA
        counter = 1
        while report_file.exists():
            report_file = self.config.runs_dir / f"run_{ts_slug}_{report.short_sha}_{counter}.json"
            counter += 1

        report.report_path = str(report_file)
        report_file.write_text(json.dumps(report.to_dict(), indent=2) + "\n", encoding="utf-8")
        self._print_summary(report)
        return report

    def _print_summary(self, report: RunReport) -> None:
        self._out(
            f"[RESULT] Commit={report.short_sha} | Status={report.status.upper()} | "
            f"Attempts={report.attempts} | Repair={report.repair_attempted} | "
            f"Duration={report.duration_seconds:.2f}s"
        )
        if report.skip_reason:
            self._out(f"[RESULT] Reason: {report.skip_reason}")
        if report.error:
            self._out(f"[RESULT] Error: {report.error}")
        if report.generated_test_path:
            self._out(f"[RESULT] Generated test: {report.generated_test_path}")
        self._out(f"[RESULT] Run report: {report.report_path}")

    @staticmethod
    def _format_failure_feedback(result: SandboxResult) -> str:
        parts = [f"Exit code: {result.exit_code}"]
        if result.stdout.strip():
            parts.append(f"STDOUT:\n{result.stdout.strip()}")
        if result.stderr.strip():
            parts.append(f"STDERR:\n{result.stderr.strip()}")
        return "\n\n".join(parts)
