"""Zero-dependency dynamic web dashboard and test-report parser for Delta Test AI."""

from __future__ import annotations

import json
import re
import subprocess
import threading
import time
import uuid
from dataclasses import dataclass, field
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any, Callable
from urllib.parse import unquote, urlparse

from agent.config import AgentConfig
from agent.git_watcher import extract_commit_context, load_state
from agent.orchestrator import Orchestrator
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


def list_recent_commits(repo_path: Path, limit: int = 15) -> list[dict[str, str]]:
    """Return recent Git commits from `repo_path` for quick UI selection."""
    if not repo_path.exists():
        return []
    try:
        proc = subprocess.run(
            [
                "git",
                "-C",
                str(repo_path),
                "log",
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
    status: str = "queued"  # queued | running | completed | error
    stage: str = "queued"   # queued | diff | gen | sandbox | repair | done | error
    repair_attempted: bool = False
    logs: list[dict[str, str]] = field(default_factory=list)
    report: dict[str, Any] | None = None
    error: str | None = None
    started_at: float = field(default_factory=time.monotonic)

    def append_log(self, line: str) -> None:
        tag = "INFO"
        if line.startswith("[DIFF]"):
            tag = "DIFF"
            self.stage = "diff"
        elif line.startswith("[GEN]"):
            tag = "GEN"
            if "repair" in line.lower():
                self.stage = "repair"
                self.repair_attempted = True
            else:
                self.stage = "gen"
        elif line.startswith("[SANDBOX]"):
            tag = "SANDBOX"
            if "re-running" in line.lower():
                self.stage = "repair"
                self.repair_attempted = True
            elif "self-correction" in line.lower():
                self.stage = "repair"
                self.repair_attempted = True
            else:
                self.stage = "sandbox"
        elif line.startswith("[RESULT]"):
            tag = "RESULT"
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
            "status": self.status,
            "stage": self.stage,
            "repair_attempted": self.repair_attempted,
            "elapsed_seconds": round(time.monotonic() - self.started_at, 2),
            "logs": list(self.logs),
            "report": self.report,
            "error": self.error,
        }


class DashboardState:
    """Thread-safe service state shared across HTTP handler threads."""

    def __init__(
        self,
        config: AgentConfig,
        orchestrator_factory: Callable[[AgentConfig], Orchestrator] | None = None,
    ) -> None:
        self.config = config
        self._orchestrator_factory = orchestrator_factory or (lambda cfg: Orchestrator(cfg))
        self.run_lock = threading.Lock()
        self.jobs_lock = threading.Lock()
        self.jobs: dict[str, RunJob] = {}

    def run_commit(self, sha: str, *, allow_repair: bool = True) -> dict[str, Any]:
        with self.run_lock:
            self.config.validate(require_api_key=True)
            orchestrator = self._orchestrator_factory(self.config)
            report = orchestrator.process_commit(sha, allow_repair=allow_repair)
            return report.to_dict()

    def start_job(self, sha: str, *, allow_repair: bool = True) -> RunJob:
        self.config.validate(require_api_key=True)
        job = RunJob(job_id=uuid.uuid4().hex[:12], sha=sha)
        with self.jobs_lock:
            self.jobs[job.job_id] = job

        def _worker() -> None:
            job.status = "running"
            try:
                with self.run_lock:
                    orchestrator = self._orchestrator_factory(self.config)
                    original_out = orchestrator._out

                    def _tee(msg: str) -> None:
                        with self.jobs_lock:
                            job.append_log(msg)
                        if original_out:
                            original_out(msg)

                    orchestrator._out = _tee
                    report = orchestrator.process_commit(sha, allow_repair=allow_repair)
                    with self.jobs_lock:
                        job.report = report.to_dict()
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


def create_ui_server(
    config: AgentConfig,
    *,
    host: str = "127.0.0.1",
    port: int = 8765,
    orchestrator_factory: Callable[[AgentConfig], Orchestrator] | None = None,
) -> ThreadingHTTPServer:
    """Create a configured `ThreadingHTTPServer` serving the Delta Test AI dashboard."""
    state = DashboardState(config, orchestrator_factory=orchestrator_factory)

    class _DashboardHandler(BaseHTTPRequestHandler):
        def log_message(self, format: str, *args: object) -> None:
            return

        def _send_json(self, status: int, payload: Any) -> None:
            body = json.dumps(payload).encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(body)

        def _send_html(self, html: str) -> None:
            body = html.encode("utf-8")
            self.send_response(HTTPStatus.OK)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(body)

        def do_GET(self) -> None:  # noqa: N802
            parsed = urlparse(self.path)
            route = parsed.path

            if route == "/":
                self._send_html(_DASHBOARD_HTML)
                return

            if route == "/api/health":
                self._send_json(
                    HTTPStatus.OK,
                    {
                        "status": "ok",
                        "repo": str(state.config.target_repo_path),
                        "model": state.config.gemini_model,
                        "provider": state.config.llm_provider,
                        "sandbox_image": state.config.sandbox_image,
                        "watcher_state": load_state(state.config.state_file),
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
                commits = list_recent_commits(state.config.target_repo_path)
                self._send_json(HTTPStatus.OK, {"commits": commits})
                return

            if route.startswith("/api/commits/"):
                ref = unquote(route[len("/api/commits/") :]).strip("/")
                if not ref:
                    self._send_json(HTTPStatus.BAD_REQUEST, {"error": "Commit ref required"})
                    return
                try:
                    ctx = extract_commit_context(state.config.target_repo_path, ref)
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
                        },
                    )
                except Exception as exc:
                    self._send_json(HTTPStatus.NOT_FOUND, {"error": str(exc)})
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
            if parsed.path not in {"/api/run-commit", "/api/jobs"}:
                self._send_json(HTTPStatus.NOT_FOUND, {"error": "Not found"})
                return

            try:
                content_len = int(self.headers.get("Content-Length", "0"))
            except ValueError:
                self._send_json(HTTPStatus.BAD_REQUEST, {"error": "Invalid Content-Length"})
                return

            raw_body = self.rfile.read(min(content_len, 65_536))
            try:
                payload = json.loads(raw_body.decode("utf-8"))
            except (UnicodeDecodeError, json.JSONDecodeError):
                self._send_json(HTTPStatus.BAD_REQUEST, {"error": "Request body must be valid JSON"})
                return

            sha = str(payload.get("sha", "")).strip() if isinstance(payload, dict) else ""
            if not sha:
                self._send_json(HTTPStatus.BAD_REQUEST, {"error": "Field 'sha' is required"})
                return
            allow_repair = bool(payload.get("allow_repair", True))

            if parsed.path == "/api/jobs":
                try:
                    job = state.start_job(sha, allow_repair=allow_repair)
                    self._send_json(HTTPStatus.ACCEPTED, job.to_dict())
                except Exception as exc:
                    self._send_json(HTTPStatus.BAD_REQUEST, {"error": str(exc)})
                return

            try:
                report = state.run_commit(sha, allow_repair=allow_repair)
                self._send_json(HTTPStatus.OK, {"report": report})
            except Exception as exc:
                self._send_json(HTTPStatus.INTERNAL_SERVER_ERROR, {"error": str(exc)})

    return ThreadingHTTPServer((host, port), _DashboardHandler)
