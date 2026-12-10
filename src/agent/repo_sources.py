"""Repository source management (local, folder/ZIP upload, GitHub URL) and deep repo scanning."""

from __future__ import annotations

import base64
import io
import os
import re
import shutil
import subprocess
import uuid
import zipfile
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path, PurePosixPath
from typing import Any, Callable, Literal
from urllib.parse import urlparse

from agent.git_watcher import (
    GitError,
    _is_test_path,
    _parse_name_status,
    classify_changed_file,
    ensure_git_repo,
    get_current_branch,
    resolve_commit_sha,
)

SourceType = Literal["local", "upload", "github"]

MAX_UPLOAD_BYTES = 50 * 1024 * 1024  # 50 MB
MAX_UPLOAD_FILES = 10_000
_COMMIT_SENTINEL = "__DELTATEST_COMMIT__"
_SAFE_NAME_RE = re.compile(r"^[A-Za-z0-9._-]+$")
_SKIP_UPLOAD_DIRS = {
    ".venv",
    "venv",
    "node_modules",
    "__pycache__",
    ".pytest_cache",
    ".mypy_cache",
    ".ruff_cache",
    "dist",
    "build",
}


class RepoSourceError(RuntimeError):
    """Raised when loading, uploading, cloning, or scanning a repository source fails."""


@dataclass(frozen=True, slots=True)
class RepoSource:
    """Represents the active repository source evaluated by Delta Test AI."""

    source_id: str
    source_type: SourceType
    label: str
    repo_path: Path
    repo_url: str | None = None
    branch: str | None = None
    has_git_history: bool = True
    created_at: str = ""

    def to_dict(self) -> dict[str, Any]:
        return {
            "source_id": self.source_id,
            "source_type": self.source_type,
            "label": self.label,
            "repo_path": str(self.repo_path),
            "repo_url": self.repo_url,
            "branch": self.branch,
            "has_git_history": self.has_git_history,
            "created_at": self.created_at,
        }


@dataclass(frozen=True, slots=True)
class ParsedGitHubUrl:
    """Normalized GitHub repository coordinates extracted from a user-supplied URL."""

    clone_url: str
    html_url: str
    owner: str
    repo: str
    branch: str | None = None


def _default_git_exec(
    args: list[str],
    *,
    cwd: Path | None = None,
    env: dict[str, str] | None = None,
    timeout: float = 180.0,
) -> subprocess.CompletedProcess[str]:
    cmd = ["git", *(["-C", str(cwd)] if cwd else []), *args]
    merged_env = {**os.environ, "GIT_TERMINAL_PROMPT": "0", **(env or {})}
    try:
        return subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            env=merged_env,
            timeout=timeout,
            check=False,
        )
    except FileNotFoundError as exc:
        raise RepoSourceError("Git executable was not found on PATH.") from exc
    except subprocess.TimeoutExpired as exc:
        raise RepoSourceError(f"Git operation timed out after {timeout:.0f}s.") from exc


def _redact_secret(text: str, secret: str | None) -> str:
    if not secret:
        return text
    b64 = base64.b64encode(f"x-access-token:{secret}".encode("utf-8")).decode("ascii")
    return text.replace(secret, "***").replace(b64, "***")


def parse_github_url(raw_url: str) -> ParsedGitHubUrl:
    """Validate and normalize a GitHub URL (HTTPS, SSH, /tree/branch, or owner/repo)."""
    cleaned = raw_url.strip()
    if not cleaned:
        raise RepoSourceError("GitHub repository URL is required.")
    if cleaned.startswith("-") or any(ch in cleaned for ch in ("\n", "\r", "\x00")):
        raise RepoSourceError("Invalid GitHub repository URL.")

    # Handle SSH format: git@github.com:owner/repo(.git)
    ssh_match = re.match(r"^git@github\.com:([^/]+)/([^/]+?)(?:\.git)?/?$", cleaned)
    if ssh_match:
        owner, repo = ssh_match.group(1), ssh_match.group(2)
        _validate_owner_repo(owner, repo)
        return ParsedGitHubUrl(
            clone_url=f"git@github.com:{owner}/{repo}.git",
            html_url=f"https://github.com/{owner}/{repo}",
            owner=owner,
            repo=repo,
            branch=None,
        )

    # Handle owner/repo shorthand
    if "://" not in cleaned and not cleaned.startswith("github.com"):
        parts = [p for p in cleaned.strip("/").split("/") if p]
        if len(parts) == 2:
            owner, repo = parts[0], parts[1].removesuffix(".git")
            _validate_owner_repo(owner, repo)
            return ParsedGitHubUrl(
                clone_url=f"https://github.com/{owner}/{repo}.git",
                html_url=f"https://github.com/{owner}/{repo}",
                owner=owner,
                repo=repo,
                branch=None,
            )
        raise RepoSourceError(
            "Enter a valid GitHub URL like https://github.com/owner/repo or owner/repo."
        )

    if cleaned.startswith("github.com/"):
        cleaned = f"https://{cleaned}"

    parsed = urlparse(cleaned)
    if parsed.scheme not in {"https", "http"} or parsed.netloc.lower() not in {"github.com", "www.github.com"}:
        raise RepoSourceError(
            "Only GitHub HTTPS/SSH URLs (github.com/owner/repo) are supported."
        )

    path_parts = [p for p in parsed.path.split("/") if p]
    if len(path_parts) < 2:
        raise RepoSourceError("GitHub URL must include both owner and repository name.")

    owner = path_parts[0]
    repo = path_parts[1].removesuffix(".git")
    _validate_owner_repo(owner, repo)

    branch: str | None = None
    if len(path_parts) >= 4 and path_parts[2] == "tree":
        branch = "/".join(path_parts[3:])

    return ParsedGitHubUrl(
        clone_url=f"https://github.com/{owner}/{repo}.git",
        html_url=f"https://github.com/{owner}/{repo}",
        owner=owner,
        repo=repo,
        branch=branch,
    )


def _validate_owner_repo(owner: str, repo: str) -> None:
    if (
        not owner
        or not repo
        or ".." in owner
        or ".." in repo
        or not _SAFE_NAME_RE.match(owner)
        or not _SAFE_NAME_RE.match(repo)
    ):
        raise RepoSourceError(f"Invalid GitHub owner/repository identifier: {owner}/{repo}")


def clone_or_sync_github_repo(
    raw_url: str,
    workspaces_dir: Path,
    *,
    branch: str | None = None,
    token: str | None = None,
    git_exec: Callable[..., subprocess.CompletedProcess[str]] = _default_git_exec,
) -> RepoSource:
    """Clone or update a GitHub repository into a managed workspace directory."""
    parsed = parse_github_url(raw_url)
    target_branch = (branch or "").strip() or parsed.branch
    if target_branch and (target_branch.startswith("-") or ".." in target_branch):
        raise RepoSourceError(f"Invalid branch name: {target_branch}")

    gh_dir = workspaces_dir / "github"
    gh_dir.mkdir(parents=True, exist_ok=True)
    slug = f"{parsed.owner}__{parsed.repo}"
    dest = gh_dir / slug

    auth_args: list[str] = []
    clean_token = (token or "").strip()
    if clean_token:
        b64 = base64.b64encode(f"x-access-token:{clean_token}".encode("utf-8")).decode("ascii")
        auth_args = ["-c", "credential.helper=", "-c", f"http.extraheader=AUTHORIZATION: Basic {b64}"]

    def _run(args: list[str], *, cwd: Path | None = None) -> str:
        # Without an explicit token, try anonymous clone/fetch first so stale host
        # credential helpers don't break public GitHub repos; fall back to host auth if needed.
        effective_args = [*auth_args, *args] if clean_token else ["-c", "credential.helper=", *args]
        proc = git_exec(effective_args, cwd=cwd)
        if proc.returncode != 0 and not clean_token:
            err_lower = (proc.stderr + proc.stdout).lower()
            if "authentication failed" in err_lower or "could not read username" in err_lower or "terminal prompts disabled" in err_lower:
                proc = git_exec(args, cwd=cwd)
        if proc.returncode != 0:
            err = _redact_secret(proc.stderr.strip() or proc.stdout.strip(), clean_token)
            if "authentication failed" in err.lower() or "could not read username" in err.lower():
                raise RepoSourceError(
                    f"GitHub authentication failed. If this is a private repository, enter a GitHub Personal Access Token. Detail: {err}"
                )
            raise RepoSourceError(f"GitHub sync failed: {err}")
        return proc.stdout

    if (dest / ".git").is_dir():
        _run(["remote", "set-url", "origin", parsed.clone_url], cwd=dest)
        _run(["fetch", "--all", "--prune"], cwd=dest)
    else:
        if dest.exists():
            shutil.rmtree(dest, ignore_errors=True)
        _run(["clone", "--no-single-branch", parsed.clone_url, str(dest)])

    active_branch = target_branch
    if active_branch:
        # Checkout remote branch cleanly if it exists on origin, else try local ref
        remote_check = git_exec(
            ["rev-parse", "--verify", f"origin/{active_branch}^{{commit}}"],
            cwd=dest,
        )
        if remote_check.returncode == 0:
            _run(["checkout", "-B", active_branch, f"origin/{active_branch}"], cwd=dest)
        else:
            _run(["checkout", active_branch], cwd=dest)
    else:
        # Fast-forward current default branch to origin if available
        try:
            current = get_current_branch(dest)
            remote_check = git_exec(
                ["rev-parse", "--verify", f"origin/{current}^{{commit}}"],
                cwd=dest,
            )
            if remote_check.returncode == 0:
                _run(["reset", "--hard", f"origin/{current}"], cwd=dest)
            active_branch = current
        except GitError:
            active_branch = None

    return RepoSource(
        source_id=f"github_{slug}",
        source_type="github",
        label=f"github.com/{parsed.owner}/{parsed.repo}",
        repo_path=dest.resolve(),
        repo_url=parsed.html_url,
        branch=active_branch,
        has_git_history=True,
        created_at=datetime.now(timezone.utc).isoformat(),
    )


def switch_repo_branch(
    repo_path: Path,
    branch: str,
    *,
    git_exec: Callable[..., subprocess.CompletedProcess[str]] = _default_git_exec,
) -> str:
    """Switch active branch on an existing local/cloned repository."""
    clean_branch = branch.strip()
    if not clean_branch or clean_branch.startswith("-") or ".." in clean_branch:
        raise RepoSourceError(f"Invalid branch name: {branch!r}")

    ensure_git_repo(repo_path)
    remote_ref = f"origin/{clean_branch}"
    remote_check = git_exec(["rev-parse", "--verify", f"{remote_ref}^{{commit}}"], cwd=repo_path)
    if remote_check.returncode == 0:
        proc = git_exec(["checkout", "-B", clean_branch, remote_ref], cwd=repo_path)
    else:
        proc = git_exec(["checkout", clean_branch], cwd=repo_path)

    if proc.returncode != 0:
        err = proc.stderr.strip() or proc.stdout.strip()
        raise RepoSourceError(f"Failed to switch to branch {clean_branch!r}: {err}")
    return clean_branch


def _sanitize_rel_path(raw_path: str) -> PurePosixPath | None:
    normalized = raw_path.replace("\\", "/").lstrip("/")
    if not normalized or normalized.startswith("~"):
        return None
    if len(normalized) >= 2 and normalized[1] == ":":
        raise RepoSourceError(f"Unsafe absolute path in upload: {raw_path}")
    pure = PurePosixPath(normalized)
    if pure.is_absolute() or ".." in pure.parts:
        raise RepoSourceError(f"Unsafe path traversal in upload: {raw_path}")
    if any(part == "" or part == "." for part in pure.parts):
        cleaned_parts = [p for p in pure.parts if p not in ("", ".")]
        if not cleaned_parts:
            return None
        pure = PurePosixPath(*cleaned_parts)
    if any(part in _SKIP_UPLOAD_DIRS for part in pure.parts):
        return None
    if pure.name == ".DS_Store":
        return None
    return pure


def _strip_common_root(entries: list[tuple[PurePosixPath, bytes]]) -> list[tuple[PurePosixPath, bytes]]:
    if not entries:
        return entries
    first_parts = {p.parts[0] for p, _ in entries}
    if len(first_parts) == 1 and all(len(p.parts) >= 2 for p, _ in entries):
        return [(PurePosixPath(*p.parts[1:]), data) for p, data in entries]
    return entries


def _finalize_uploaded_workspace(
    dest: Path,
    folder_name: str,
    git_exec: Callable[..., subprocess.CompletedProcess[str]] = _default_git_exec,
) -> RepoSource:
    has_git_history = False
    if (dest / ".git").is_dir():
        try:
            ensure_git_repo(dest)
            resolve_commit_sha(dest, "HEAD")
            has_git_history = True
        except GitError:
            shutil.rmtree(dest / ".git", ignore_errors=True)

    if not has_git_history:
        for cmd in (
            ["init"],
            ["config", "user.name", "Delta Test User"],
            ["config", "user.email", "upload@deltatest.local"],
            ["add", "-A"],
            ["commit", "-m", f"Uploaded project snapshot: {folder_name}"],
        ):
            proc = git_exec(cmd, cwd=dest)
            if proc.returncode != 0:
                err = proc.stderr.strip() or proc.stdout.strip()
                raise RepoSourceError(f"Failed to prepare uploaded project snapshot: {err}")

    try:
        branch = get_current_branch(dest)
    except GitError:
        branch = "main"

    safe_label = re.sub(r"[^A-Za-z0-9._ -]+", "_", folder_name).strip() or "uploaded-project"
    return RepoSource(
        source_id=f"upload_{dest.name}",
        source_type="upload",
        label=safe_label,
        repo_path=dest.resolve(),
        repo_url=None,
        branch=branch,
        has_git_history=has_git_history,
        created_at=datetime.now(timezone.utc).isoformat(),
    )


def ingest_uploaded_files(
    files: list[dict[str, str]],
    folder_name: str,
    workspaces_dir: Path,
    *,
    git_exec: Callable[..., subprocess.CompletedProcess[str]] = _default_git_exec,
) -> RepoSource:
    """Persist browser-uploaded folder files into a workspace and ensure a Git snapshot exists."""
    if not files:
        raise RepoSourceError("No files were provided in the uploaded folder.")
    if len(files) > MAX_UPLOAD_FILES:
        raise RepoSourceError(f"Upload exceeds maximum allowed file count ({MAX_UPLOAD_FILES}).")

    parsed_entries: list[tuple[PurePosixPath, bytes]] = []
    total_bytes = 0
    for item in files:
        raw_rel = str(item.get("path", "")).strip()
        rel = _sanitize_rel_path(raw_rel)
        if rel is None:
            continue
        b64 = item.get("content_b64")
        if b64 is not None:
            try:
                raw_bytes = base64.b64decode(str(b64), validate=True)
            except Exception as exc:
                raise RepoSourceError(f"Invalid base64 payload for {raw_rel}") from exc
        else:
            raw_bytes = str(item.get("content", "")).encode("utf-8")

        total_bytes += len(raw_bytes)
        if total_bytes > MAX_UPLOAD_BYTES:
            raise RepoSourceError(
                f"Uploaded folder exceeds maximum size limit ({MAX_UPLOAD_BYTES // (1024 * 1024)} MB)."
            )
        parsed_entries.append((rel, raw_bytes))

    parsed_entries = _strip_common_root(parsed_entries)
    if not parsed_entries:
        raise RepoSourceError("Uploaded folder contains no usable source files.")

    ts = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    slug = re.sub(r"[^A-Za-z0-9._-]+", "_", folder_name).strip("_") or "folder"
    dest = workspaces_dir / "uploads" / f"{slug[:32]}_{ts}_{uuid.uuid4().hex[:6]}"
    dest.mkdir(parents=True, exist_ok=True)

    dest_resolved = dest.resolve()
    for rel, raw_bytes in parsed_entries:
        out_path = (dest_resolved / rel.as_posix()).resolve()
        if dest_resolved not in out_path.parents:
            raise RepoSourceError(f"Unsafe path in upload: {rel}")
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_bytes(raw_bytes)

    return _finalize_uploaded_workspace(dest_resolved, folder_name, git_exec=git_exec)


def ingest_uploaded_zip(
    zip_bytes: bytes,
    filename: str,
    workspaces_dir: Path,
    *,
    git_exec: Callable[..., subprocess.CompletedProcess[str]] = _default_git_exec,
) -> RepoSource:
    """Extract an uploaded ZIP archive into a workspace and ensure a Git snapshot exists."""
    if not zip_bytes:
        raise RepoSourceError("Uploaded ZIP archive is empty.")
    if len(zip_bytes) > MAX_UPLOAD_BYTES:
        raise RepoSourceError(
            f"Uploaded ZIP archive exceeds maximum size limit ({MAX_UPLOAD_BYTES // (1024 * 1024)} MB)."
        )

    try:
        zf = zipfile.ZipFile(io.BytesIO(zip_bytes))
    except zipfile.BadZipFile as exc:
        raise RepoSourceError("Uploaded file is not a valid ZIP archive.") from exc

    parsed_entries: list[tuple[PurePosixPath, bytes]] = []
    total_uncompressed = 0
    with zf:
        infos = [info for info in zf.infolist() if not info.is_dir()]
        if len(infos) > MAX_UPLOAD_FILES:
            raise RepoSourceError(f"ZIP archive exceeds maximum file count ({MAX_UPLOAD_FILES}).")
        for info in infos:
            rel = _sanitize_rel_path(info.filename)
            if rel is None:
                continue
            total_uncompressed += info.file_size
            if total_uncompressed > MAX_UPLOAD_BYTES:
                raise RepoSourceError(
                    f"Extracted ZIP contents exceed {MAX_UPLOAD_BYTES // (1024 * 1024)} MB limit."
                )
            parsed_entries.append((rel, zf.read(info)))

    parsed_entries = _strip_common_root(parsed_entries)
    if not parsed_entries:
        raise RepoSourceError("ZIP archive contains no usable source files.")

    folder_name = Path(filename).stem or "uploaded-zip"
    ts = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    slug = re.sub(r"[^A-Za-z0-9._-]+", "_", folder_name).strip("_") or "zip"
    dest = workspaces_dir / "uploads" / f"{slug[:32]}_{ts}_{uuid.uuid4().hex[:6]}"
    dest.mkdir(parents=True, exist_ok=True)

    dest_resolved = dest.resolve()
    for rel, raw_bytes in parsed_entries:
        out_path = (dest_resolved / rel.as_posix()).resolve()
        if dest_resolved not in out_path.parents:
            raise RepoSourceError(f"Unsafe path in ZIP archive: {rel}")
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_bytes(raw_bytes)

    return _finalize_uploaded_workspace(dest_resolved, folder_name, git_exec=git_exec)


def scan_repository(
    repo_path: Path,
    *,
    branch: str | None = None,
    limit: int = 200,
    git_exec: Callable[..., subprocess.CompletedProcess[str]] = _default_git_exec,
) -> dict[str, Any]:
    """Scan branches, repository files, and commit history for a Git repository."""
    ensure_git_repo(repo_path)
    active_branch = branch.strip() if branch and branch.strip() else get_current_branch(repo_path)
    target_ref = branch.strip() if branch and branch.strip() else "HEAD"
    head_sha = resolve_commit_sha(repo_path, target_ref)

    # 1. List available branches (local + remote origin branches deduplicated)
    branches_proc = git_exec(
        ["for-each-ref", "--format=%(refname:short)", "refs/heads", "refs/remotes/origin"],
        cwd=repo_path,
    )
    branches: list[str] = []
    seen_branches: set[str] = set()
    if branches_proc.returncode == 0:
        for line in branches_proc.stdout.splitlines():
            ref = line.strip()
            if not ref or ref in {"origin", "origin/HEAD"}:
                continue
            normalized = ref.removeprefix("origin/")
            if normalized not in seen_branches:
                seen_branches.add(normalized)
                branches.append(normalized)
    if active_branch and active_branch != "HEAD" and active_branch not in seen_branches:
        branches.insert(0, active_branch)

    # 2. Total commit count on target_ref
    count_proc = git_exec(["rev-list", "--count", target_ref], cwd=repo_path)
    total_commits = int(count_proc.stdout.strip()) if count_proc.returncode == 0 and count_proc.stdout.strip().isdigit() else 0

    # 3. Scan tracked files at target_ref
    tree_proc = git_exec(["ls-tree", "-r", "--name-only", target_ref], cwd=repo_path)
    all_files = [ln.strip() for ln in tree_proc.stdout.splitlines() if ln.strip()] if tree_proc.returncode == 0 else []
    python_files: list[str] = []
    test_files: list[str] = []
    has_requirements = False
    has_pyproject = False

    for file_path in all_files:
        pure = PurePosixPath(file_path)
        name_lower = pure.name.lower()
        if name_lower == "requirements.txt":
            has_requirements = True
        elif name_lower == "pyproject.toml":
            has_pyproject = True
        if pure.suffix.lower() == ".py":
            if _is_test_path(file_path):
                test_files.append(file_path)
            else:
                python_files.append(file_path)

    # 4. Scan commits + changed files in one git log invocation
    safe_limit = max(1, min(limit, 500))
    log_proc = git_exec(
        [
            "log",
            target_ref,
            f"-n{safe_limit}",
            "--name-status",
            "-M",
            f"--format={_COMMIT_SENTINEL}%x1f%H%x1f%h%x1f%s%x1f%an%x1f%cI",
        ],
        cwd=repo_path,
    )
    commits = _parse_commit_scan_log(log_proc.stdout) if log_proc.returncode == 0 else []

    return {
        "branch": active_branch,
        "head_sha": head_sha,
        "branches": branches,
        "total_commits": total_commits,
        "scanned_commits": len(commits),
        "files_summary": {
            "total_files": len(all_files),
            "python_files": len(python_files),
            "test_files": len(test_files),
            "has_requirements": has_requirements,
            "has_pyproject": has_pyproject,
            "sample_python_files": python_files[:40],
        },
        "commits": commits,
    }


def _parse_commit_scan_log(raw_stdout: str) -> list[dict[str, Any]]:
    commits: list[dict[str, Any]] = []
    current: dict[str, Any] | None = None
    status_lines: list[str] = []

    def _flush() -> None:
        if current is None:
            return
        entries = _parse_name_status("\n".join(status_lines))
        testable_files: list[str] = []
        skipped_count = 0
        for status, path in entries:
            ok, _ = classify_changed_file(path, status)
            if ok:
                testable_files.append(path)
            else:
                skipped_count += 1
        current["changed_files_count"] = len(entries)
        current["testable_files"] = testable_files
        current["skipped_files_count"] = skipped_count
        current["is_testable"] = bool(testable_files)
        commits.append(current)

    for line in raw_stdout.splitlines():
        if line.startswith(_COMMIT_SENTINEL + "\x1f"):
            _flush()
            status_lines = []
            parts = line.split("\x1f", maxsplit=5)
            current = {
                "sha": parts[1].strip() if len(parts) > 1 else "",
                "short_sha": parts[2].strip() if len(parts) > 2 else "",
                "message": parts[3].strip() if len(parts) > 3 else "",
                "author": parts[4].strip() if len(parts) > 4 else "",
                "timestamp": parts[5].strip() if len(parts) > 5 else "",
            }
        elif current is not None and line.strip():
            status_lines.append(line)

    _flush()
    return commits
