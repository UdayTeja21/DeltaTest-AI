"""Zero-dependency dynamic web dashboard and test-report parser for Delta Test AI."""

from __future__ import annotations

import json
import re
import subprocess
import threading
import time
import uuid
from dataclasses import dataclass, field, replace
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any, Callable
from urllib.parse import parse_qs, unquote, urlparse

from agent.config import AgentConfig
from agent.git_watcher import GitError, extract_commit_context, load_state
from agent.orchestrator import Orchestrator
from agent.repo_sources import (
    MAX_UPLOAD_BYTES,
    RepoSource,
    RepoSourceError,
    clone_or_sync_github_repo,
    ingest_uploaded_files,
    ingest_uploaded_zip,
    scan_repository,
    switch_repo_branch,
)
from agent.report_exporter import build_docx_report, build_pdf_report
from agent.security import (
    RateLimitResult,
    SecurityTelemetry,
    SlidingWindowRateLimiter,
    build_csp_header,
    check_csrf_origin,
    extract_client_ip,
    generate_csp_nonce,
    inspect_path_safety,
    is_https_request,
    validate_commit_ref,
    validate_github_url,
    verify_access_token,
    verify_cf_access_headers,
    verify_turnstile_token,
)
from agent.ui_template import DASHBOARD_HTML

_DASHBOARD_HTML = DASHBOARD_HTML

_TEST_CASE_RE = re.compile(
    r"^(?P<nodeid>\S+?::\S+)\s+(?P<status>PASSED|FAILED|ERROR|SKIPPED|XFAIL|XPASS)\b(?:\s+\[\s*(?P<pct>\d+%)\])?",
    re.MULTILINE,
)
_ERROR_COLLECT_RE = re.compile(
    r"^ERROR\s+(?P<target>\S+)(?:\s+-\s+(?P<reason>.+))?$",
    re.MULTILINE,
)
_SUMMARY_TAIL_RE = re.compile(
    r"=+\s+(?P<body>.+?)\s+in\s+(?P<duration>[0-9.]+s)\s+=+",
)


def parse_pytest_results(stdout: str, stderr: str = "") -> dict[str, Any]:
    """Parse raw pytest output into structured test cases, counts, failures, and warnings."""
    cases: list[dict[str, str]] = []
    counts = {"passed": 0, "failed": 0, "error": 0, "skipped": 0, "xfail": 0, "xpass": 0}

    for match in _TEST_CASE_RE.finditer(stdout):
        nodeid = match.group("nodeid")
        status = match.group("status").lower()
        pct = match.group("pct") or ""
        file_part, _, test_name = nodeid.partition("::")
        if status in counts:
            counts[status] += 1
        cases.append(
            {
                "nodeid": nodeid,
                "file": Path(file_part).name,
                "name": test_name or nodeid,
                "status": status,
                "progress": pct,
            }
        )

    for match in _ERROR_COLLECT_RE.finditer(stdout):
        target = match.group("target")
        if not any(c["nodeid"] == target for c in cases):
            counts["error"] += 1
            cases.append(
                {
                    "nodeid": target,
                    "file": Path(target).name,
                    "name": f"Collection error: {Path(target).name}",
                    "status": "error",
                    "progress": "",
                }
            )

    warnings_count = 0
    pytest_duration = ""
    tail_match = _SUMMARY_TAIL_RE.search(stdout)
    if tail_match:
        body = tail_match.group("body")
        pytest_duration = tail_match.group("duration")
        warn_m = re.search(r"(\d+)\s+warning", body)
        if warn_m:
            warnings_count = int(warn_m.group(1))
        # Fallback counts when pytest printed only a summary line (e.g., stub outputs)
        if not cases:
            for key in ("passed", "failed", "error", "skipped"):
                m = re.search(rf"(\d+)\s+{key}", body)
                if m:
                    counts[key] = int(m.group(1))
    elif not cases and stdout.strip():
        for key in ("passed", "failed", "error", "skipped"):
            m = re.search(rf"\b(\d+)\s+{key}\b", stdout)
            if m:
                counts[key] = int(m.group(1))

    failures_block = _extract_section(stdout, ("FAILURES", "ERRORS"))
    warnings_block = _extract_section(stdout, ("warnings summary",))

    total_tests = sum(counts.values())
    pass_rate = round((counts["passed"] / total_tests) * 100, 1) if total_tests > 0 else 0.0

    return {
        "cases": cases,
        "counts": counts,
        "total": total_tests,
        "pass_rate": pass_rate,
        "warnings_count": warnings_count,
        "pytest_duration": pytest_duration,
        "failures_block": failures_block,
        "warnings_block": warnings_block,
        "stderr": stderr.strip(),
    }


def _extract_section(text: str, headers: tuple[str, ...]) -> str:
    lines = text.splitlines()
    captured: list[str] = []
    inside = False
    for line in lines:
        stripped = line.strip()
        if re.match(r"^=+\s+.+?\s+=+$", stripped):
            title = stripped.strip("= ").strip()
            if title in headers:
                inside = True
                captured.append(line)
                continue
            if inside:
                break
        if inside:
            captured.append(line)
    return "\n".join(captured).strip()


def load_run_reports(runs_dir: Path) -> list[dict[str, Any]]:
    """Load and sort all JSON run reports from `runs_dir` (newest first)."""
    if not runs_dir.exists():
        return []
    reports: list[dict[str, Any]] = []
    for path in runs_dir.glob("run_*.json"):
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            continue
        if isinstance(data, dict) and "run_id" in data:
            parsed = parse_pytest_results(
                str(data.get("stdout", "")),
                str(data.get("stderr", "")),
            )
            enriched = dict(data)
            enriched["parsed_tests"] = {
                "total": parsed["total"],
                "counts": parsed["counts"],
                "pass_rate": parsed["pass_rate"],
                "warnings_count": parsed["warnings_count"],
                "pytest_duration": parsed["pytest_duration"],
            }
            reports.append(enriched)
    reports.sort(key=lambda r: str(r.get("timestamp", "")), reverse=True)
    return reports


def compute_summary(reports: list[dict[str, Any]]) -> dict[str, Any]:
    """Compute aggregate KPI metrics across all run reports."""
    counts = {"passed": 0, "failed": 0, "skipped": 0, "error": 0}
    repaired_passed = 0
    repaired_total = 0
    total_unit_tests = 0
    total_unit_passed = 0
    durations: list[float] = []

    for report in reports:
        status = str(report.get("status", "error")).lower()
        if status in counts:
            counts[status] += 1
        if report.get("repair_attempted"):
            repaired_total += 1
            if status == "passed":
                repaired_passed += 1
        dur = report.get("duration_seconds")
        if isinstance(dur, (int, float)):
            durations.append(float(dur))
        pt = report.get("parsed_tests")
        if isinstance(pt, dict):
            total_unit_tests += int(pt.get("total", 0))
            total_unit_passed += int(pt.get("counts", {}).get("passed", 0))

    avg_duration = round(sum(durations) / len(durations), 2) if durations else 0.0
    return {
        "total": len(reports),
        **counts,
        "repaired_total": repaired_total,
        "repaired_passed": repaired_passed,
        "avg_duration_seconds": avg_duration,
        "total_unit_tests": total_unit_tests,
        "total_unit_passed": total_unit_passed,
    }


def list_recent_commits(
    repo_path: Path,
    limit: int = 15,
    *,
    branch: str | None = None,
) -> list[dict[str, str]]:
    """Return recent Git commits from `repo_path` for quick UI selection."""
    if not repo_path.exists():
        return []
    target_ref = branch.strip() if branch and branch.strip() else "HEAD"
    try:
        proc = subprocess.run(
            [
                "git",
                "-C",
                str(repo_path),
                "log",
                target_ref,
                f"-n{limit}",
                "--format=%H%x1f%h%x1f%s%x1f%an%x1f%cI",
            ],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            check=False,
        )
    except OSError:
        return []
    if proc.returncode != 0:
        return []

    commits: list[dict[str, str]] = []
    for line in proc.stdout.splitlines():
        if not line.strip():
            continue
        parts = line.split("\x1f")
        if len(parts) < 5:
            continue
        commits.append(
            {
                "sha": parts[0].strip(),
                "short_sha": parts[1].strip(),
                "message": parts[2].strip(),
                "author": parts[3].strip(),
                "timestamp": parts[4].strip(),
            }
        )
    return commits


def _resolve_generated_test_code(config: AgentConfig, report: dict[str, Any]) -> str:
    """Safely read generated pytest file if it resides under `config.runs_dir`."""
    raw_path = report.get("generated_test_path")
    if not raw_path:
        return ""
    candidate = Path(str(raw_path))
    if not candidate.is_absolute():
        candidate = Path.cwd() / candidate
    try:
        resolved = candidate.resolve()
        runs_resolved = config.runs_dir.resolve()
    except OSError:
        return ""

    if not (resolved == runs_resolved or runs_resolved in resolved.parents):
        return ""
    if not resolved.is_file():
        return ""
    try:
        return resolved.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return ""


@dataclass
class RunJob:
    """Tracks live progress of an asynchronously triggered commit evaluation."""

    job_id: str
    sha: str
    shas: list[str] = field(default_factory=list)
    current_sha: str = ""
    source_label: str = ""
    status: str = "queued"  # queued | running | completed | error
    stage: str = "queued"   # queued | diff | gen | sandbox | repair | done | error
    failed_stage: str | None = None
    repair_attempted: bool = False
    completed_count: int = 0
    total_count: int = 1
    logs: list[dict[str, str]] = field(default_factory=list)
    report: dict[str, Any] | None = None
    reports: list[dict[str, Any]] = field(default_factory=list)
    error: str | None = None
    started_at: float = field(default_factory=time.monotonic)

    def append_log(self, line: str) -> None:
        tag = "INFO"
        if line.startswith("[DIFF]"):
            tag = "DIFF"
            self.stage = "diff"
        elif line.startswith("[GEN]"):
            tag = "GEN"
            if "repair" in line.lower() or "self-correction" in line.lower():
                self.stage = "repair"
                self.repair_attempted = True
            else:
                self.stage = "gen"
        elif line.startswith("[SANDBOX]"):
            tag = "SANDBOX"
            if "re-running" in line.lower() or "self-correction" in line.lower():
                self.stage = "repair"
                self.repair_attempted = True
            else:
                self.stage = "sandbox"
        elif line.startswith("[REPAIR]"):
            tag = "REPAIR"
            self.stage = "repair"
            if "after self-repair" in line.lower() or "self-correction" in line.lower():
                self.repair_attempted = True
        elif line.startswith("[RESULT]"):
            tag = "RESULT"
            if line.startswith("[RESULT] Error:") or "Status=ERROR" in line:
                self.failed_stage = self.stage if self.stage in {"diff", "gen", "sandbox", "repair"} else "sandbox"
            else:
                self.stage = "done"

        self.logs.append(
            {
                "t": f"{round(time.monotonic() - self.started_at, 1)}s",
                "tag": tag,
                "text": line,
            }
        )

    def to_dict(self) -> dict[str, Any]:
        return {
            "job_id": self.job_id,
            "sha": self.sha,
            "shas": list(self.shas),
            "current_sha": self.current_sha,
            "source_label": self.source_label,
            "status": self.status,
            "stage": self.stage,
            "failed_stage": self.failed_stage,
            "repair_attempted": self.repair_attempted,
            "completed_count": self.completed_count,
            "total_count": self.total_count,
            "elapsed_seconds": round(time.monotonic() - self.started_at, 2),
            "logs": list(self.logs),
            "report": self.report,
            "reports": list(self.reports),
            "error": self.error,
        }


class DashboardState:
    """Thread-safe service state shared across HTTP handler threads."""

    def __init__(
        self,
        config: AgentConfig,
        orchestrator_factory: Callable[[AgentConfig], Orchestrator] | None = None,
        github_sync_fn: Callable[..., RepoSource] | None = None,
    ) -> None:
        self.config = config
        self._orchestrator_factory = orchestrator_factory or (lambda cfg: Orchestrator(cfg))
        self._github_sync = github_sync_fn or clone_or_sync_github_repo
        self.run_lock = threading.Lock()
        self.jobs_lock = threading.Lock()
        self.source_lock = threading.Lock()
        self.jobs: dict[str, RunJob] = {}

        self.local_source = RepoSource(
            source_id="local",
            source_type="local",
            label=f"Local: {config.target_repo_path.name or str(config.target_repo_path)}",
            repo_path=config.target_repo_path,
            repo_url=None,
            branch=config.target_branch,
            has_git_history=True,
        )
        self.active_source: RepoSource = self.local_source
        self.sources: dict[str, RepoSource] = {"local": self.local_source}

    @property
    def workspaces_dir(self) -> Path:
        return self.config.runs_dir / "workspaces"

    def get_active_source(self) -> RepoSource:
        with self.source_lock:
            return self.active_source

    def list_sources(self) -> list[RepoSource]:
        with self.source_lock:
            return list(self.sources.values())

    def _config_for_source(self, src: RepoSource) -> AgentConfig:
        return replace(
            self.config,
            target_repo_path=src.repo_path,
            target_branch=src.branch,
        )

    def scan_active_source(self, *, branch: str | None = None, limit: int = 200) -> dict[str, Any]:
        src = self.get_active_source()
        return scan_repository(src.repo_path, branch=branch or src.branch, limit=limit)

    def activate_local_source(self) -> tuple[RepoSource, dict[str, Any]]:
        with self.source_lock:
            self.active_source = self.local_source
            src = self.active_source
        scan = scan_repository(src.repo_path, branch=src.branch)
        return src, scan

    def activate_source_by_id(self, source_id: str) -> tuple[RepoSource, dict[str, Any]]:
        with self.source_lock:
            src = self.sources.get(source_id)
            if src is None:
                raise RepoSourceError(f"Unknown repository source: {source_id}")
            self.active_source = src
        scan = scan_repository(src.repo_path, branch=src.branch)
        return src, scan

    def connect_github_source(
        self,
        url: str,
        *,
        branch: str | None = None,
        token: str | None = None,
    ) -> tuple[RepoSource, dict[str, Any]]:
        src = self._github_sync(
            url,
            self.workspaces_dir,
            branch=branch,
            token=token,
        )
        scan = scan_repository(src.repo_path, branch=src.branch)
        if not src.branch and scan.get("branch"):
            src = replace(src, branch=str(scan["branch"]))
        with self.source_lock:
            self.sources[src.source_id] = src
            self.active_source = src
        return src, scan

    def upload_folder_source(
        self,
        folder_name: str,
        files: list[dict[str, str]],
    ) -> tuple[RepoSource, dict[str, Any]]:
        src = ingest_uploaded_files(files, folder_name, self.workspaces_dir)
        scan = scan_repository(src.repo_path, branch=src.branch)
        with self.source_lock:
            self.sources[src.source_id] = src
            self.active_source = src
        return src, scan

    def upload_zip_source(
        self,
        zip_bytes: bytes,
        filename: str,
    ) -> tuple[RepoSource, dict[str, Any]]:
        src = ingest_uploaded_zip(zip_bytes, filename, self.workspaces_dir)
        scan = scan_repository(src.repo_path, branch=src.branch)
        with self.source_lock:
            self.sources[src.source_id] = src
            self.active_source = src
        return src, scan

    def switch_branch(self, branch: str) -> tuple[RepoSource, dict[str, Any]]:
        src = self.get_active_source()
        new_branch = switch_repo_branch(src.repo_path, branch)
        updated = replace(src, branch=new_branch)
        scan = scan_repository(updated.repo_path, branch=new_branch)
        with self.source_lock:
            self.sources[updated.source_id] = updated
            self.active_source = updated
        return updated, scan

    def run_commit(self, sha: str, *, allow_repair: bool = True) -> dict[str, Any]:
        with self.run_lock:
            self.config.validate(require_api_key=True)
            src = self.get_active_source()
            orchestrator = self._orchestrator_factory(self._config_for_source(src))
            report = orchestrator.process_commit(
                sha,
                allow_repair=allow_repair,
                force_run=True,
                source_type=src.source_type,
                source_label=src.label,
                repo_url=src.repo_url,
            )
            return report.to_dict()

    def start_job(
        self,
        sha: str | None = None,
        *,
        shas: list[str] | None = None,
        allow_repair: bool = True,
    ) -> RunJob:
        self.config.validate(require_api_key=True)
        target_shas = [s.strip() for s in (shas or []) if s and s.strip()]
        if not target_shas and sha and sha.strip():
            target_shas = [sha.strip()]
        if not target_shas:
            raise ValueError("Field 'sha' or 'shas' is required.")

        src = self.get_active_source()
        display_sha = target_shas[0] if len(target_shas) == 1 else f"{len(target_shas)} commits"
        job = RunJob(
            job_id=uuid.uuid4().hex[:12],
            sha=display_sha,
            shas=target_shas,
            current_sha=target_shas[0],
            source_label=src.label,
            total_count=len(target_shas),
        )
        with self.jobs_lock:
            self.jobs[job.job_id] = job

        def _worker() -> None:
            job.status = "running"
            try:
                with self.run_lock:
                    orchestrator = self._orchestrator_factory(self._config_for_source(src))
                    original_out = orchestrator._out

                    def _tee(msg: str) -> None:
                        with self.jobs_lock:
                            job.append_log(msg)
                        if original_out:
                            original_out(msg)

                    orchestrator._out = _tee

                    for idx, target_sha in enumerate(target_shas, start=1):
                        with self.jobs_lock:
                            job.current_sha = target_sha
                            job.stage = "diff"
                            job.failed_stage = None
                            job.repair_attempted = False
                        if len(target_shas) > 1:
                            _tee(
                                f"[INFO] Evaluating selected commit {idx}/{len(target_shas)}: "
                                f"{target_sha[:12]} ({src.label})"
                            )
                        report = orchestrator.process_commit(
                            target_sha,
                            allow_repair=allow_repair,
                            force_run=True,
                            source_type=src.source_type,
                            source_label=src.label,
                            repo_url=src.repo_url,
                        )
                        report_dict = report.to_dict()
                        with self.jobs_lock:
                            job.reports.append(report_dict)
                            job.report = report_dict
                            job.completed_count = idx

                    with self.jobs_lock:
                        last_status = str((job.report or {}).get("status", "")).lower()
                        if len(target_shas) == 1 and last_status == "error":
                            job.error = str((job.report or {}).get("error") or "Run failed with an error.")
                            job.stage = job.failed_stage or "sandbox"
                            job.status = "error"
                        else:
                            job.stage = "done"
                            job.status = "completed"
            except Exception as exc:
                with self.jobs_lock:
                    job.error = str(exc)
                    job.stage = "error"
                    job.status = "error"

        thread = threading.Thread(target=_worker, daemon=True)
        thread.start()
        return job

    def get_job(self, job_id: str) -> dict[str, Any] | None:
        with self.jobs_lock:
            job = self.jobs.get(job_id)
            return job.to_dict() if job else None


_MAX_UPLOAD_BODY_BYTES = int(MAX_UPLOAD_BYTES * 1.5)


def create_ui_server(
    config: AgentConfig,
    *,
    host: str = "127.0.0.1",
    port: int = 8765,
    orchestrator_factory: Callable[[AgentConfig], Orchestrator] | None = None,
    github_sync_fn: Callable[..., RepoSource] | None = None,
    turnstile_urlopen_fn: Callable[..., Any] | None = None,
) -> ThreadingHTTPServer:
    """Create a configured `ThreadingHTTPServer` serving the Delta Test AI dashboard."""
    state = DashboardState(
        config,
        orchestrator_factory=orchestrator_factory,
        github_sync_fn=github_sync_fn,
    )
    general_limiter = SlidingWindowRateLimiter(max_requests=config.rate_limit_per_minute, window_seconds=60.0)
    heavy_limiter = SlidingWindowRateLimiter(max_requests=config.heavy_rate_limit_per_minute, window_seconds=60.0)
    telemetry = SecurityTelemetry()
    heavy_post_routes = {
        "/api/jobs",
        "/api/run-commit",
        "/api/sources/github",
        "/api/sources/upload",
        "/api/sources/upload-zip",
        "/api/scan",
    }

    class _DashboardHandler(BaseHTTPRequestHandler):
        def log_message(self, format: str, *args: object) -> None:
            return

        def _client_ip(self) -> str:
            return extract_client_ip(
                self.headers,
                self.client_address[0] if self.client_address else "",
                trust_proxy_headers=state.config.trust_proxy_headers,
            )

        def _send_security_headers(
            self,
            *,
            csp_nonce: str | None = None,
            rate_info: RateLimitResult | None = None,
        ) -> None:
            nonce = csp_nonce or generate_csp_nonce()
            allow_ts = bool(state.config.turnstile_site_key and state.config.turnstile_secret_key)
            self.send_header("Content-Security-Policy", build_csp_header(nonce, allow_turnstile=allow_ts))
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("X-Frame-Options", "DENY")
            self.send_header("Referrer-Policy", "strict-origin-when-cross-origin")
            self.send_header("Permissions-Policy", "camera=(), microphone=(), geolocation=(), payment=(), usb=()")
            self.send_header("Cross-Origin-Opener-Policy", "same-origin")
            self.send_header("Cross-Origin-Resource-Policy", "same-origin")
            if is_https_request(self.headers):
                self.send_header("Strict-Transport-Security", "max-age=31536000; includeSubDomains")
            if rate_info is not None:
                self.send_header("X-RateLimit-Limit", str(rate_info.limit))
                self.send_header("X-RateLimit-Remaining", str(rate_info.remaining))
                if not rate_info.allowed and rate_info.retry_after_seconds > 0:
                    self.send_header("Retry-After", str(rate_info.retry_after_seconds))

        def _send_json(
            self,
            status: int,
            payload: Any,
            *,
            rate_info: RateLimitResult | None = None,
        ) -> None:
            body = json.dumps(payload).encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self._send_security_headers(rate_info=rate_info)
            self.end_headers()
            self.wfile.write(body)

        def _send_html(self, html: str, *, rate_info: RateLimitResult | None = None) -> None:
            nonce = generate_csp_nonce()
            rendered = html.replace("<script>", f'<script nonce="{nonce}">', 1)
            body = rendered.encode("utf-8")
            self.send_response(HTTPStatus.OK)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self._send_security_headers(csp_nonce=nonce, rate_info=rate_info)
            self.end_headers()
            self.wfile.write(body)

        def _precheck_security(self, method: str, route: str) -> tuple[bool, RateLimitResult | None]:
            telemetry.record_request()
            safe_ok, safe_err = inspect_path_safety(self.path)
            if not safe_ok:
                telemetry.record_block("waf", safe_err or "Unsafe path")
                self._send_json(HTTPStatus.BAD_REQUEST, {"error": safe_err})
                return False, None

            client_ip = self._client_ip()
            rate_info = general_limiter.check(f"gen:{client_ip}")
            if not rate_info.allowed:
                msg = f"Rate limit exceeded. Retry after {rate_info.retry_after_seconds}s."
                telemetry.record_block("rate_limit", msg)
                self._send_json(
                    HTTPStatus.TOO_MANY_REQUESTS,
                    {"error": msg},
                    rate_info=rate_info,
                )
                return False, rate_info

            if method == "POST" and route in heavy_post_routes:
                heavy_info = heavy_limiter.check(f"heavy:{client_ip}")
                if not heavy_info.allowed:
                    msg = f"Too many compute/upload requests. Retry after {heavy_info.retry_after_seconds}s."
                    telemetry.record_block("rate_limit", msg)
                    self._send_json(
                        HTTPStatus.TOO_MANY_REQUESTS,
                        {"error": msg},
                        rate_info=heavy_info,
                    )
                    return False, heavy_info
                rate_info = heavy_info

            cf_ok, cf_err = verify_cf_access_headers(
                self.headers,
                required=state.config.cf_access_required,
            )
            if not cf_ok:
                telemetry.record_block("auth", cf_err or "CF Access denied")
                self._send_json(HTTPStatus.UNAUTHORIZED, {"error": cf_err}, rate_info=rate_info)
                return False, rate_info

            if method == "POST":
                csrf_ok, csrf_err = check_csrf_origin(
                    self.headers,
                    allowed_origins=state.config.allowed_origins,
                )
                if not csrf_ok:
                    telemetry.record_block("csrf", csrf_err or "CSRF origin blocked")
                    self._send_json(HTTPStatus.FORBIDDEN, {"error": csrf_err}, rate_info=rate_info)
                    return False, rate_info

            if (
                state.config.dashboard_access_token
                and route.startswith("/api/")
                and route not in {"/api/health", "/api/security"}
            ):
                if not verify_access_token(self.headers, state.config.dashboard_access_token):
                    self._send_json(
                        HTTPStatus.UNAUTHORIZED,
                        {"error": "Valid dashboard access token required (Authorization: Bearer or X-API-Key)."},
                        rate_info=rate_info,
                    )
                    return False, rate_info

            return True, rate_info

        def _verify_turnstile_if_enabled(self, token: str) -> bool:
            secret = state.config.turnstile_secret_key
            if not secret:
                return True
            kwargs: dict[str, Any] = {"remote_ip": self._client_ip()}
            if turnstile_urlopen_fn is not None:
                kwargs["urlopen_fn"] = turnstile_urlopen_fn
            ok, err = verify_turnstile_token(token, secret, **kwargs)
            if not ok:
                self._send_json(HTTPStatus.FORBIDDEN, {"error": err})
                return False
            return True

        def _read_body(self, max_bytes: int = 262_144) -> bytes | None:
            try:
                content_len = int(self.headers.get("Content-Length", "0"))
            except ValueError:
                self._send_json(HTTPStatus.BAD_REQUEST, {"error": "Invalid Content-Length"})
                return None
            if content_len < 0:
                self._send_json(HTTPStatus.BAD_REQUEST, {"error": "Invalid Content-Length"})
                return None
            if content_len > max_bytes:
                self._send_json(
                    HTTPStatus.REQUEST_ENTITY_TOO_LARGE,
                    {"error": f"Payload exceeds {max_bytes // (1024 * 1024)} MB limit"},
                )
                return None
            return self.rfile.read(content_len)

        def _read_json_body(self, max_bytes: int = 262_144) -> dict[str, Any] | None:
            raw_body = self._read_body(max_bytes=max_bytes)
            if raw_body is None:
                return None
            try:
                payload = json.loads(raw_body.decode("utf-8"))
            except (UnicodeDecodeError, json.JSONDecodeError):
                self._send_json(HTTPStatus.BAD_REQUEST, {"error": "Request body must be valid JSON"})
                return None
            if not isinstance(payload, dict):
                self._send_json(HTTPStatus.BAD_REQUEST, {"error": "JSON body must be an object"})
                return None
            return payload

        def do_GET(self) -> None:  # noqa: N802
            parsed = urlparse(self.path)
            route = parsed.path
            query = parse_qs(parsed.query)

            ok, rate_info = self._precheck_security("GET", route)
            if not ok:
                return

            if route == "/":
                self._send_html(_DASHBOARD_HTML, rate_info=rate_info)
                return

            if route == "/api/security":
                cf_ray = (self.headers.get("CF-RAY") or "").strip()
                cf_country = (self.headers.get("CF-IPCountry") or "").strip()
                cf_user = (self.headers.get("Cf-Access-Authenticated-User-Email") or "").strip()
                self._send_json(
                    HTTPStatus.OK,
                    {
                        "client_ip": self._client_ip(),
                        "https_proxied": is_https_request(self.headers),
                        "csp_nonce_active": True,
                        "csrf_origin_guard": True,
                        "rate_limit": {
                            "general_per_min": state.config.rate_limit_per_minute,
                            "heavy_per_min": state.config.heavy_rate_limit_per_minute,
                            "remaining": rate_info.remaining if rate_info else state.config.rate_limit_per_minute,
                        },
                        "auth_token_required": bool(state.config.dashboard_access_token),
                        "cloudflare": {
                            "proxy_headers_trusted": state.config.trust_proxy_headers,
                            "cf_ray": cf_ray or None,
                            "cf_country": cf_country or None,
                            "cf_access_required": state.config.cf_access_required,
                            "cf_access_user": cf_user or None,
                            "turnstile_enabled": bool(
                                state.config.turnstile_site_key and state.config.turnstile_secret_key
                            ),
                        },
                        "sandbox_isolation": [
                            "--network none",
                            "--security-opt no-new-privileges",
                            "non-root sandbox user",
                            "CPU / memory / PID / timeout limits",
                        ],
                        "waf_guards": [
                            "SSRF HTTPS URL Guard",
                            "Git-Ref Injection Guard",
                            "Zip-Slip Upload Guard",
                            "Path-Traversal Guard",
                            "Code Secret & Sink Scanner",
                        ],
                        "telemetry": telemetry.snapshot(),
                    },
                    rate_info=rate_info,
                )
                return

            if route == "/api/health":
                src = state.get_active_source()
                self._send_json(
                    HTTPStatus.OK,
                    {
                        "status": "ok",
                        "repo": str(src.repo_path),
                        "local_repo": str(state.config.target_repo_path),
                        "source": src.to_dict(),
                        "model": state.config.gemini_model,
                        "provider": state.config.llm_provider,
                        "sandbox_image": state.config.sandbox_image,
                        "watcher_state": load_state(state.config.state_file),
                        "auth_required": bool(state.config.dashboard_access_token),
                        "turnstile_site_key": state.config.turnstile_site_key or None,
                    },
                    rate_info=rate_info,
                )
                return

            if route == "/api/source":
                src = state.get_active_source()
                raw_limit = query.get("limit", ["200"])[0]
                limit = int(raw_limit) if raw_limit.isdigit() else 200
                scan_data: dict[str, Any] | None = None
                scan_error: str | None = None
                try:
                    scan_data = state.scan_active_source(limit=limit)
                except (GitError, RepoSourceError) as exc:
                    scan_error = str(exc)
                self._send_json(
                    HTTPStatus.OK,
                    {
                        "source": src.to_dict(),
                        "scan": scan_data,
                        "scan_error": scan_error,
                        "sources": [s.to_dict() for s in state.list_sources()],
                    },
                )
                return

            if route == "/api/runs":
                reports = load_run_reports(state.config.runs_dir)
                self._send_json(
                    HTTPStatus.OK,
                    {
                        "summary": compute_summary(reports),
                        "runs": reports,
                    },
                )
                return

            if route.startswith("/api/runs/") and route.endswith("/report"):
                run_id = unquote(route[len("/api/runs/") : -len("/report")]).strip("/")
                reports = load_run_reports(state.config.runs_dir)
                match = next((r for r in reports if str(r.get("run_id")) == run_id), None)
                if match is None:
                    self._send_json(HTTPStatus.NOT_FOUND, {"error": f"Run not found: {run_id}"})
                    return

                fmt = (query.get("format", ["pdf"])[0] or "pdf").strip().lower()
                if fmt == "doc":
                    fmt = "docx"
                if fmt not in {"docx", "pdf"}:
                    self._send_json(HTTPStatus.BAD_REQUEST, {"error": "Supported report formats: docx, pdf"})
                    return

                include_code_raw = (query.get("include_code", ["1"])[0] or "1").strip().lower()
                include_code = include_code_raw not in {"0", "false", "no"}
                parsed_tests = parse_pytest_results(
                    str(match.get("stdout", "")),
                    str(match.get("stderr", "")),
                )
                gen_code = _resolve_generated_test_code(state.config, match) if include_code else ""
                short_sha = str(match.get("short_sha", "commit"))

                if fmt == "docx":
                    payload = build_docx_report(match, parsed_tests, gen_code, include_code=include_code)
                    ctype = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
                    fname = f"unit_test_report_{short_sha}.docx"
                else:
                    payload = build_pdf_report(match, parsed_tests, gen_code, include_code=include_code)
                    ctype = "application/pdf"
                    fname = f"unit_test_report_{short_sha}.pdf"

                self.send_response(HTTPStatus.OK)
                self.send_header("Content-Type", ctype)
                self.send_header("Content-Length", str(len(payload)))
                self.send_header("Content-Disposition", f'attachment; filename="{fname}"')
                self.send_header("Cache-Control", "no-store")
                self._send_security_headers(rate_info=rate_info)
                self.end_headers()
                self.wfile.write(payload)
                return

            if route.startswith("/api/runs/"):
                run_id = unquote(route[len("/api/runs/") :]).strip("/")
                reports = load_run_reports(state.config.runs_dir)
                match = next((r for r in reports if str(r.get("run_id")) == run_id), None)
                if match is None:
                    self._send_json(HTTPStatus.NOT_FOUND, {"error": f"Run not found: {run_id}"})
                    return
                enriched = dict(match)
                enriched["generated_test_code"] = _resolve_generated_test_code(state.config, match)
                enriched["parsed_tests"] = parse_pytest_results(
                    str(match.get("stdout", "")),
                    str(match.get("stderr", "")),
                )
                self._send_json(HTTPStatus.OK, enriched)
                return

            if route == "/api/commits":
                src = state.get_active_source()
                raw_limit = query.get("limit", ["50"])[0]
                limit = max(1, min(int(raw_limit), 500)) if raw_limit.isdigit() else 50
                branch = query.get("branch", [None])[0] or src.branch
                commits = list_recent_commits(src.repo_path, limit=limit, branch=branch)
                self._send_json(HTTPStatus.OK, {"commits": commits, "source": src.to_dict()})
                return

            if route.startswith("/api/commits/"):
                ref = unquote(route[len("/api/commits/") :]).strip("/")
                if not ref:
                    self._send_json(HTTPStatus.BAD_REQUEST, {"error": "Commit ref required"})
                    return
                src = state.get_active_source()
                candidates = [src, *[s for s in state.list_sources() if s.source_id != src.source_id]]
                last_exc: Exception | None = None
                for candidate in candidates:
                    try:
                        ctx = extract_commit_context(candidate.repo_path, ref)
                        self._send_json(
                            HTTPStatus.OK,
                            {
                                "sha": ctx.sha,
                                "short_sha": ctx.short_sha,
                                "message": ctx.message,
                                "author": ctx.author,
                                "timestamp": ctx.timestamp,
                                "is_testable": ctx.is_testable,
                                "skip_reason": ctx.skip_reason,
                                "testable_files": ctx.testable_files,
                                "skipped_files": ctx.skipped_files,
                                "unified_diff": ctx.unified_diff,
                                "source_label": candidate.label,
                            },
                        )
                        return
                    except Exception as exc:
                        last_exc = exc
                self._send_json(HTTPStatus.NOT_FOUND, {"error": str(last_exc or "Commit not found")})
                return

            if route.startswith("/api/jobs/"):
                job_id = unquote(route[len("/api/jobs/") :]).strip("/")
                job_data = state.get_job(job_id)
                if job_data is None:
                    self._send_json(HTTPStatus.NOT_FOUND, {"error": f"Job not found: {job_id}"})
                    return
                self._send_json(HTTPStatus.OK, job_data)
                return

            self._send_json(HTTPStatus.NOT_FOUND, {"error": "Not found"})

        def do_POST(self) -> None:  # noqa: N802
            parsed = urlparse(self.path)
            route = parsed.path

            ok, rate_info = self._precheck_security("POST", route)
            if not ok:
                return

            if route == "/api/sources/upload-zip":
                if not self._verify_turnstile_if_enabled(self.headers.get("X-Turnstile-Token", "")):
                    return
                raw_bytes = self._read_body(max_bytes=MAX_UPLOAD_BYTES + 1024)
                if raw_bytes is None:
                    return
                filename = unquote(self.headers.get("X-Filename", "uploaded.zip")).strip() or "uploaded.zip"
                try:
                    src, scan = state.upload_zip_source(raw_bytes, filename)
                    self._send_json(HTTPStatus.OK, {"source": src.to_dict(), "scan": scan})
                except (RepoSourceError, GitError) as exc:
                    self._send_json(HTTPStatus.BAD_REQUEST, {"error": str(exc)})
                return

            if route == "/api/sources/upload":
                payload = self._read_json_body(max_bytes=_MAX_UPLOAD_BODY_BYTES)
                if payload is None:
                    return
                if not self._verify_turnstile_if_enabled(str(payload.get("cf_turnstile_token") or "")):
                    return
                folder_name = str(payload.get("folder_name") or "uploaded-folder").strip() or "uploaded-folder"
                raw_files = payload.get("files")
                if not isinstance(raw_files, list):
                    self._send_json(HTTPStatus.BAD_REQUEST, {"error": "Field 'files' must be a list"})
                    return
                try:
                    src, scan = state.upload_folder_source(folder_name, raw_files)
                    self._send_json(HTTPStatus.OK, {"source": src.to_dict(), "scan": scan})
                except (RepoSourceError, GitError) as exc:
                    self._send_json(HTTPStatus.BAD_REQUEST, {"error": str(exc)})
                return

            if route == "/api/sources/github":
                payload = self._read_json_body()
                if payload is None:
                    return
                if not self._verify_turnstile_if_enabled(str(payload.get("cf_turnstile_token") or "")):
                    return
                url = str(payload.get("url") or "").strip()
                url_ok, url_err = validate_github_url(url)
                if not url_ok:
                    telemetry.record_block("ssrf", url_err or "Blocked repository URL")
                    self._send_json(HTTPStatus.BAD_REQUEST, {"error": url_err})
                    return
                branch = str(payload.get("branch") or "").strip() or None
                token = str(payload.get("token") or "").strip() or None
                try:
                    src, scan = state.connect_github_source(url, branch=branch, token=token)
                    self._send_json(HTTPStatus.OK, {"source": src.to_dict(), "scan": scan})
                except (RepoSourceError, GitError) as exc:
                    self._send_json(HTTPStatus.BAD_REQUEST, {"error": str(exc)})
                return

            if route == "/api/sources/local":
                self._read_body()
                try:
                    src, scan = state.activate_local_source()
                    self._send_json(HTTPStatus.OK, {"source": src.to_dict(), "scan": scan})
                except (RepoSourceError, GitError) as exc:
                    self._send_json(HTTPStatus.BAD_REQUEST, {"error": str(exc)})
                return

            if route == "/api/sources/select":
                payload = self._read_json_body()
                if payload is None:
                    return
                source_id = str(payload.get("source_id") or "").strip()
                try:
                    src, scan = state.activate_source_by_id(source_id)
                    self._send_json(HTTPStatus.OK, {"source": src.to_dict(), "scan": scan})
                except (RepoSourceError, GitError) as exc:
                    self._send_json(HTTPStatus.BAD_REQUEST, {"error": str(exc)})
                return

            if route == "/api/sources/branch":
                payload = self._read_json_body()
                if payload is None:
                    return
                branch = str(payload.get("branch") or "").strip()
                try:
                    src, scan = state.switch_branch(branch)
                    self._send_json(HTTPStatus.OK, {"source": src.to_dict(), "scan": scan})
                except (RepoSourceError, GitError) as exc:
                    self._send_json(HTTPStatus.BAD_REQUEST, {"error": str(exc)})
                return

            if route == "/api/scan":
                payload = self._read_json_body() if int(self.headers.get("Content-Length", "0") or 0) > 0 else {}
                if payload is None:
                    return
                src = state.get_active_source()
                refresh = bool(payload.get("refresh", False))
                try:
                    if refresh and src.source_type == "github" and src.repo_url:
                        src, scan = state.connect_github_source(src.repo_url, branch=src.branch)
                    else:
                        scan = state.scan_active_source()
                    self._send_json(HTTPStatus.OK, {"source": src.to_dict(), "scan": scan})
                except (RepoSourceError, GitError) as exc:
                    self._send_json(HTTPStatus.BAD_REQUEST, {"error": str(exc)})
                return

            if route not in {"/api/run-commit", "/api/jobs"}:
                self._send_json(HTTPStatus.NOT_FOUND, {"error": "Not found"})
                return

            payload = self._read_json_body()
            if payload is None:
                return
            if not self._verify_turnstile_if_enabled(str(payload.get("cf_turnstile_token") or "")):
                return

            sha = str(payload.get("sha") or "").strip()
            raw_shas = payload.get("shas")
            shas = [str(s).strip() for s in raw_shas if str(s).strip()] if isinstance(raw_shas, list) else []
            if not sha and not shas:
                self._send_json(HTTPStatus.BAD_REQUEST, {"error": "Field 'sha' or 'shas' is required"})
                return
            for ref_candidate in ([sha] if sha else []) + shas:
                ref_ok, ref_err = validate_commit_ref(ref_candidate)
                if not ref_ok:
                    telemetry.record_block("waf", ref_err or "Unsafe commit reference")
                    self._send_json(HTTPStatus.BAD_REQUEST, {"error": ref_err})
                    return
            allow_repair = bool(payload.get("allow_repair", True))

            if route == "/api/jobs":
                try:
                    job = state.start_job(sha or None, shas=shas or None, allow_repair=allow_repair)
                    self._send_json(HTTPStatus.ACCEPTED, job.to_dict())
                except Exception as exc:
                    self._send_json(HTTPStatus.BAD_REQUEST, {"error": str(exc)})
                return

            target_sha = sha or shas[0]
            try:
                report = state.run_commit(target_sha, allow_repair=allow_repair)
                self._send_json(HTTPStatus.OK, {"report": report})
            except Exception as exc:
                self._send_json(HTTPStatus.INTERNAL_SERVER_ERROR, {"error": str(exc)})

    return ThreadingHTTPServer((host, port), _DashboardHandler)
