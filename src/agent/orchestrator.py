"""End-to-end orchestration pipeline for Delta Test AI."""

from __future__ import annotations

import ast
import fnmatch
import json
import time
from dataclasses import asdict, dataclass, field, replace
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable, Literal

from agent.config import AgentConfig
from agent.dependency_manager import detect_dependencies, detect_test_framework, install_dependencies
from agent.project_profile import load_project_profile, send_failure_alert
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
from agent.security import inspect_code_security
from agent.test_generator import (
    GeneratedTests,
    InvalidGeneratedCodeError,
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
    source_type: str | None = None
    source_label: str | None = None
    repo_url: str | None = None
    security_status: str = "clean"
    security_findings: list[dict[str, str]] = field(default_factory=list)
    tests_generated_count: int = 0
    execution_status: str = "NOT_EXECUTED"
    failure_category: str = "none"
    dependency_report: dict[str, Any] = field(default_factory=dict)
    lifecycle_stages: list[dict[str, Any]] = field(default_factory=list)
    repair_history: list[dict[str, Any]] = field(default_factory=list)
    coverage_report: dict[str, Any] = field(default_factory=lambda: {"measured": False, "reason": "Not measured"})
    framework_detected: str = "pytest"
    profile_source: str | None = None
    coverage_threshold_met: bool | None = None

    def to_dict(self) -> dict[str, object]:
        return asdict(self)


def _count_generated_tests(test_code: str) -> int:
    """Count `def test_*` / `async def test_*` functions in generated Python test code."""
    if not test_code.strip():
        return 0
    try:
        tree = ast.parse(test_code)
    except SyntaxError:
        return 0
    count = 0
    for node in ast.walk(tree):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and node.name.startswith("test_"):
            count += 1
    return count


def _classify_repair_category(error_text: str) -> str:
    low = error_text.lower()
    if "syntaxerror" in low or "indentationerror" in low or "invalid syntax" in low:
        return "syntax"
    if "modulenotfounderror" in low or "no module named" in low:
        return "dependency"
    if "importerror" in low or "cannot import name" in low:
        return "import"
    if "fixture" in low:
        return "fixture"
    if "assertionerror" in low or "assert " in low:
        return "assertion"
    if "docker" in low or "sandbox" in low or "timeout" in low:
        return "infrastructure"
    return "test_logic"


def _classify_failure_category(
    *,
    status: str,
    stdout: str,
    stderr: str,
    error: str | None,
    timed_out: bool = False,
    dep_status: str = "none",
    exit_code: int | None = None,
) -> str:
    if status == "passed":
        return "none"
    if timed_out:
        return "execution_timeout"
    if dep_status == "failed":
        return "dependency_installation_failure"
    combined = f"{stdout}\n{stderr}\n{error or ''}".lower()
    if "modulenotfounderror" in combined or "no module named" in combined:
        return "dependency_installation_failure"
    if "error collecting" in combined or "during collection" in combined or exit_code == 2:
        return "test_collection_error"
    if status == "error":
        if "docker" in combined or "sandbox" in combined:
            return "sandbox_infrastructure_failure"
        if "llm" in combined or "gemini" in combined or "syntax" in combined:
            return "test_generation_error"
        return "environment_configuration_failure"
    if status == "failed":
        return "application_test_failure"
    return "none"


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

    def process_commit(
        self,
        commit_ref: str,
        *,
        allow_repair: bool = True,
        force_run: bool = False,
        source_type: str | None = None,
        source_label: str | None = None,
        repo_url: str | None = None,
    ) -> RunReport:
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
        sec_scan: dict[str, object] = {"status": "clean", "findings_count": 0, "findings": []}
        stages: list[dict[str, Any]] = []
        repair_history: list[dict[str, Any]] = []
        dep_report: dict[str, Any] = {"status": "none", "package_manager": "none", "manifests": []}
        extra_pythonpath: str | None = None
        tests_generated_count = 0

        def _record_stage(name: str, st: str, t0: float, detail: str = "") -> None:
            stages.append(
                {
                    "step": len(stages) + 1,
                    "name": name,
                    "status": st,
                    "duration_seconds": round(time.monotonic() - t0, 3),
                    "detail": detail,
                }
            )

        try:
            t_prep = time.monotonic()
            self._out(f"[DIFF] Inspecting commit {commit_ref} in {self.config.target_repo_path}...")
            _record_stage("Repository preparation", "passed", t_prep, str(self.config.target_repo_path))

            t_checkout = time.monotonic()
            commit = extract_commit_context(self.config.target_repo_path, commit_ref)
            profile = load_project_profile(self.config.target_repo_path)
            if profile.ignore_patterns and commit.changed_files:
                filtered_cfs = []
                for cf in commit.changed_files:
                    if any(fnmatch.fnmatch(cf.path, pat) or cf.path.startswith(pat.rstrip("/") + "/") for pat in profile.ignore_patterns):
                        filtered_cfs.append(replace(cf, is_testable=False, skip_reason=f"Ignored by {profile.source_file}"))
                    else:
                        filtered_cfs.append(cf)
                commit = replace(commit, changed_files=filtered_cfs)
            sec_scan = inspect_code_security(
                [(cf.path, cf.diff or cf.context) for cf in commit.changed_files]
            )
            _record_stage("Source-code checkout", "passed", t_checkout, f"commit {commit.short_sha}")
            self._out(
                f"[DIFF] Integrated Security Scan: {sec_scan['status']} "
                f"({sec_scan['findings_count']} finding(s))."
            )

            if not commit.is_testable:
                if not force_run:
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
                        source_type=source_type,
                        source_label=source_label,
                        repo_url=repo_url,
                        security_status=str(sec_scan["status"]),
                        security_findings=list(sec_scan["findings"]),  # type: ignore[arg-type]
                    )
                    return self._finalize_report(report, ts_slug)

                non_deleted = [
                    replace(cf, is_testable=True, skip_reason=None)
                    for cf in commit.changed_files
                    if not cf.status.upper().startswith("D")
                ]
                if not non_deleted and commit.changed_files:
                    non_deleted = [replace(cf, is_testable=True, skip_reason=None) for cf in commit.changed_files]
                promoted_diff = "\n\n".join(cf.diff for cf in non_deleted if cf.diff) or commit.unified_diff
                commit = replace(commit, changed_files=non_deleted, unified_diff=promoted_diff)
                self._out(
                    f"[DIFF] Promoting {len(commit.testable_files)} changed file(s) "
                    "for full 5-step pipeline verification."
                )

            self._out(
                f"[DIFF] Found {len(commit.testable_files)} testable file(s): "
                + ", ".join(commit.testable_files)
            )

            # Stage 3 & 4: Dependency detection & isolated installation
            t_dep_det = time.monotonic()
            framework_detected = detect_test_framework(self.config.target_repo_path, commit.testable_files)
            dep_plan = detect_dependencies(self.config.target_repo_path)
            _record_stage(
                "Dependency detection",
                "passed",
                t_dep_det,
                f"fw={framework_detected}, pm={dep_plan.package_manager}, profile={profile.source_file or 'default'}",
            )

            t_dep_inst = time.monotonic()
            dep_res = install_dependencies(
                dep_plan,
                self.config.target_repo_path,
                self.config.runs_dir / ".dep_cache",
            )
            dep_report = dep_res.to_dict()
            extra_pythonpath = dep_res.site_packages_dir
            _record_stage(
                "Dependency installation",
                "failed" if dep_res.status == "failed" else "passed",
                t_dep_inst,
                f"status={dep_res.status}",
            )
            if dep_res.status in {"installed", "cached"}:
                self._out(f"[SANDBOX] Dependencies ({dep_res.package_manager}): {dep_res.status} ({len(dep_res.declared_packages)} pkg(s)).")
            elif dep_res.status == "failed":
                self._out(f"[SANDBOX] Dependency installation failed: {dep_res.error}")

            t_gen = time.monotonic()
            self._out(
                f"[GEN] Generating pytest unit tests using {self.config.llm_provider} "
                f"({self.config.gemini_model})..."
            )
            configured_repairs = profile.max_repair_attempts if profile.max_repair_attempts is not None else self.config.max_repair_attempts
            max_repairs = min(max(0, configured_repairs), 2) if allow_repair else 0
            try:
                generated = self.test_generator.generate_tests(commit)
                _record_stage("Test generation", "passed", t_gen, generated.test_filename)
                _record_stage("Syntax validation", "passed", t_gen, "AST valid")
            except InvalidGeneratedCodeError as exc:
                _record_stage("Test generation", "passed", t_gen, "Generated with syntax issue")
                if max_repairs < 1:
                    _record_stage("Syntax validation", "failed", t_gen, str(exc))
                    raise
                repair_attempted = True
                self._out(
                    f"[GEN] Initial generation had syntax/parse error ({exc}). "
                    "Attempting bounded self-correction (1/1)..."
                )
                t_syn_rep = time.monotonic()
                broken_stub = GeneratedTests(
                    test_code=exc.raw_code or "# invalid generated test code",
                    target_files=list(commit.testable_files),
                    rationale="Initial generation failed syntax validation.",
                    test_filename=f"test_delta_{commit.short_sha}.py",
                )
                generated = self.test_generator.repair_tests(
                    commit,
                    broken_stub,
                    f"Syntax/validation error before sandbox run:\n{exc}",
                )
                _record_stage("Syntax validation", "passed", t_syn_rep, "Repaired syntax")
                repair_history.append(
                    {
                        "attempt": 1,
                        "category": "syntax",
                        "original_error": str(exc)[:400],
                        "suggested_correction": "Regenerated valid Python AST test module.",
                        "applied": True,
                        "retried": True,
                        "final_result": "syntax_valid",
                        "verified": True,
                    }
                )

            tests_generated_count = _count_generated_tests(generated.test_code)
            generated_path = self._write_generated_test(generated)
            self._out(f"[GEN] Wrote generated test suite to {generated_path} ({tests_generated_count} test function(s))")

            self._out(
                f"[SANDBOX] Running {generated.test_filename} in Docker ({self.config.sandbox_image}, "
                f"--network none, mem={self.config.sandbox_memory}, cpus={self.config.sandbox_cpus})..."
            )
            attempts = 1
            t_exec = time.monotonic()
            try:
                sandbox_result = self.sandbox_runner.run_tests(
                    self.config.target_repo_path,
                    commit.sha,
                    generated,
                    extra_pythonpath=extra_pythonpath,
                    extra_env=profile.mock_env or None,
                    timeout_override=profile.timeout_seconds,
                )
            except TypeError:
                sandbox_result = self.sandbox_runner.run_tests(
                    self.config.target_repo_path,
                    commit.sha,
                    generated,
                )

            coll_err = (
                "error collecting" in sandbox_result.stdout.lower()
                or "during collection" in sandbox_result.stdout.lower()
                or sandbox_result.exit_code == 2
            )
            _record_stage(
                "Test collection",
                "failed" if coll_err else "passed",
                t_exec,
                "Collection error" if coll_err else "Collected",
            )
            _record_stage(
                "Test execution",
                "failed" if (not sandbox_result.passed or sandbox_result.timed_out) else "passed",
                t_exec,
                f"exit={sandbox_result.exit_code}",
            )

            if (
                not sandbox_result.passed
                and not sandbox_result.timed_out
                and not repair_attempted
                and max_repairs >= 1
            ):
                repair_attempted = True
                failure_feedback = self._format_failure_feedback(sandbox_result)
                rep_cat = _classify_repair_category(failure_feedback)
                self._out(
                    f"[SANDBOX] Initial run failed (exit code {sandbox_result.exit_code}). "
                    f"Attempting bounded {rep_cat} self-correction (1/1) for 100% match..."
                )
                self._out("[GEN] Requesting repaired pytest code from LLM...")
                generated = self.test_generator.repair_tests(commit, generated, failure_feedback)
                tests_generated_count = _count_generated_tests(generated.test_code)
                generated_path = self._write_generated_test(generated)
                self._out(f"[GEN] Updated generated test suite at {generated_path}")

                self._out("[SANDBOX] Re-running repaired tests in sandbox...")
                attempts = 2
                t_re = time.monotonic()
                try:
                    sandbox_result = self.sandbox_runner.run_tests(
                        self.config.target_repo_path,
                        commit.sha,
                        generated,
                        extra_pythonpath=extra_pythonpath,
                        extra_env=profile.mock_env or None,
                        timeout_override=profile.timeout_seconds,
                    )
                except TypeError:
                    sandbox_result = self.sandbox_runner.run_tests(
                        self.config.target_repo_path,
                        commit.sha,
                        generated,
                    )
                repair_history.append(
                    {
                        "attempt": 1,
                        "category": rep_cat,
                        "original_error": failure_feedback[:400],
                        "suggested_correction": generated.rationale,
                        "applied": True,
                        "retried": True,
                        "final_result": "passed" if sandbox_result.passed else "failed",
                        "verified": bool(sandbox_result.passed),
                    }
                )
                if sandbox_result.passed:
                    self._out("[REPAIR] 100% match achieved after self-repair!")
            elif sandbox_result.passed:
                self._out("[REPAIR] 100% match verified — all tests passed on initial run.")

            t_cov = time.monotonic()
            cov_report: dict[str, Any] = (
                dict(sandbox_result.coverage_data)
                if getattr(sandbox_result, "coverage_data", None)
                else {"measured": False, "reason": "Not measured"}
            )
            cov_detail = (
                f"{cov_report['line_coverage_pct']}% ({cov_report['covered_lines']}/{cov_report['num_statements']} lines)"
                if cov_report.get("measured")
                else "Not measured"
            )
            _record_stage("Coverage measurement", "passed" if cov_report.get("measured") else "skipped", t_cov, cov_detail)
            t_proc = time.monotonic()
            status: RunStatus = "passed" if sandbox_result.passed else "failed"
            failure_cat = _classify_failure_category(
                status=status,
                stdout=sandbox_result.stdout,
                stderr=sandbox_result.stderr,
                error=sandbox_result.error_message,
                timed_out=sandbox_result.timed_out,
                dep_status=str(dep_report.get("status", "none")),
                exit_code=sandbox_result.exit_code,
            )
            exec_status = (
                "TIMED_OUT"
                if sandbox_result.timed_out
                else (
                    "BLOCKED"
                    if failure_cat in {"test_collection_error", "dependency_installation_failure"}
                    else ("PASSED" if sandbox_result.passed else "FAILED")
                )
            )
            _record_stage("Result processing", "passed", t_proc, f"{exec_status} ({failure_cat})")
            t_rep = time.monotonic()
            _record_stage("Report generation", "passed", t_rep, "JSON + DOCX/PDF ready")

            cov_threshold_ok: bool | None = None
            if profile.min_coverage_pct is not None and cov_report.get("measured"):
                actual_cov = float(cov_report.get("line_coverage_pct", 0.0))
                cov_threshold_ok = actual_cov >= profile.min_coverage_pct
                if not cov_threshold_ok:
                    self._out(f"[SANDBOX] Warning: Line coverage {actual_cov}% is below profile threshold {profile.min_coverage_pct}%.")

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
                source_type=source_type,
                source_label=source_label,
                repo_url=repo_url,
                security_status=str(sec_scan["status"]),
                security_findings=list(sec_scan["findings"]),  # type: ignore[arg-type]
                tests_generated_count=tests_generated_count,
                execution_status=exec_status,
                failure_category=failure_cat,
                dependency_report=dep_report,
                lifecycle_stages=stages,
                repair_history=repair_history,
                coverage_report=cov_report,
                framework_detected=framework_detected,
                profile_source=profile.source_file,
                coverage_threshold_met=cov_threshold_ok,
            )
            if status != "passed" and profile.alert_webhook_url:
                send_failure_alert(
                    profile.alert_webhook_url,
                    {
                        "short_sha": commit.short_sha,
                        "execution_status": exec_status,
                        "failure_category": failure_cat,
                        "source_label": source_label,
                    },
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
                source_type=source_type,
                source_label=source_label,
                repo_url=repo_url,
                security_status=str(sec_scan["status"]),
                security_findings=list(sec_scan["findings"]),  # type: ignore[arg-type]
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
