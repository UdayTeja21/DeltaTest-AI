"""Per-repository `.deltatest.yml` / `.deltatest.json` profile loader and alert dispatcher."""

from __future__ import annotations

import json
import urllib.error
import urllib.request
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable


@dataclass(frozen=True, slots=True)
class ProjectProfile:
    """Custom repository testing configuration loaded from `.deltatest.yml` or `.deltatest.json`."""

    found: bool = False
    source_file: str | None = None
    ignore_patterns: list[str] = field(default_factory=list)
    min_coverage_pct: float | None = None
    timeout_seconds: int | None = None
    max_repair_attempts: int | None = None
    mock_env: dict[str, str] = field(default_factory=dict)
    alert_webhook_url: str | None = None


def _parse_simple_yaml(raw: str) -> dict[str, Any]:
    """Parse straightforward flat keys, lists, and 1-level maps from `.deltatest.yml`."""
    data: dict[str, Any] = {}
    current_key: str | None = None
    for raw_line in raw.splitlines():
        stripped = raw_line.split("#", 1)[0].rstrip()
        if not stripped.strip():
            continue
        indent = len(stripped) - len(stripped.lstrip(" "))
        text = stripped.strip()
        if indent > 0 and current_key is not None:
            if text.startswith("- "):
                item = text[2:].strip().strip("'\"")
                existing = data.get(current_key)
                if not isinstance(existing, list):
                    existing = []
                    data[current_key] = existing
                existing.append(item)
            elif ":" in text:
                k, _, v = text.partition(":")
                existing = data.get(current_key)
                if not isinstance(existing, dict):
                    existing = {}
                    data[current_key] = existing
                existing[k.strip()] = v.strip().strip("'\"")
            continue

        if ":" in text:
            k, _, v = text.partition(":")
            key = k.strip()
            val = v.strip().strip("'\"")
            current_key = key
            if val:
                data[key] = val
    return data


def _coerce_float(val: Any) -> float | None:
    if val is None or val == "":
        return None
    try:
        return float(val)
    except (TypeError, ValueError):
        return None


def _coerce_int(val: Any) -> int | None:
    if val is None or val == "":
        return None
    try:
        return int(val)
    except (TypeError, ValueError):
        return None


def load_project_profile(repo_path: Path) -> ProjectProfile:
    """Load `.deltatest.json` or `.deltatest.yml` / `.deltatest.yaml` if present in `repo_path`."""
    candidates = [".deltatest.json", ".deltatest.yml", ".deltatest.yaml"]
    for name in candidates:
        fpath = repo_path / name
        if not fpath.is_file():
            continue
        try:
            raw = fpath.read_text(encoding="utf-8", errors="replace")
            if name.endswith(".json"):
                parsed = json.loads(raw)
            else:
                parsed = _parse_simple_yaml(raw)
        except (OSError, json.JSONDecodeError):
            continue
        if not isinstance(parsed, dict):
            continue
        ignore_raw = parsed.get("ignore") or []
        env_raw = parsed.get("env") or {}
        return ProjectProfile(
            found=True,
            source_file=name,
            ignore_patterns=[str(x) for x in ignore_raw] if isinstance(ignore_raw, list) else [],
            min_coverage_pct=_coerce_float(parsed.get("min_coverage")),
            timeout_seconds=_coerce_int(parsed.get("timeout_seconds")),
            max_repair_attempts=_coerce_int(parsed.get("max_repair_attempts")),
            mock_env={str(k): str(v) for k, v in env_raw.items()} if isinstance(env_raw, dict) else {},
            alert_webhook_url=str(parsed.get("alert_webhook_url") or parsed.get("slack_webhook_url") or "").strip() or None,
        )
    return ProjectProfile()


def send_failure_alert(
    webhook_url: str,
    report_summary: dict[str, Any],
    *,
    urlopen_fn: Callable[..., Any] = urllib.request.urlopen,
) -> tuple[bool, str | None]:
    """Send a Slack/Discord/webhook JSON alert when a run fails."""
    if not webhook_url or not webhook_url.startswith("https://"):
        return False, "Alert webhook must use HTTPS."
    payload = {
        "text": (
            f"Delta Test AI Alert [{report_summary.get('execution_status', 'FAILED')}]: "
            f"Commit {report_summary.get('short_sha')} ({report_summary.get('source_label', 'repo')})"
        ),
        "report": report_summary,
    }
    req = urllib.request.Request(
        webhook_url,
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urlopen_fn(req, timeout=5.0) as resp:
            return (200 <= getattr(resp, "status", 200) < 300), None
    except (urllib.error.URLError, TimeoutError, OSError) as exc:
        return False, str(exc)


def post_github_pr_comment(
    repo_full_name: str,
    pr_number: int,
    github_token: str,
    body_markdown: str,
    *,
    urlopen_fn: Callable[..., Any] = urllib.request.urlopen,
) -> tuple[bool, str | None]:
    """Post a Delta Test AI execution summary comment to a GitHub Pull Request."""
    if not repo_full_name or pr_number <= 0 or not github_token:
        return False, "Missing repository, PR number, or GitHub token."
    url = f"https://api.github.com/repos/{repo_full_name}/issues/{pr_number}/comments"
    req = urllib.request.Request(
        url,
        data=json.dumps({"body": body_markdown}).encode("utf-8"),
        headers={
            "Accept": "application/vnd.github+json",
            "Authorization": f"Bearer {github_token}",
            "Content-Type": "application/json",
            "User-Agent": "DeltaTest-AI",
        },
        method="POST",
    )
    try:
        with urlopen_fn(req, timeout=8.0) as resp:
            return (200 <= getattr(resp, "status", 200) < 300), None
    except (urllib.error.URLError, TimeoutError, OSError) as exc:
        return False, str(exc)
