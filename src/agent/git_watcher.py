"""Git commit monitoring, state persistence, and diff/context extraction."""

from __future__ import annotations

import ast
import json
import re
import subprocess
from dataclasses import dataclass, field
from pathlib import Path, PurePosixPath

_HUNK_RE = re.compile(r"^@@ -\d+(?:,\d+)? \+(\d+)(?:,(\d+))? @@", re.MULTILINE)
_MAX_WHOLE_FILE_LINES = 180
_MAX_DIFF_CHARS = 24_000
_TESTABLE_EXTENSIONS = {".py"}


class GitError(RuntimeError):
    """Raised when a Git command fails or the target path is not a valid repo."""


@dataclass(frozen=True, slots=True)
class ChangedFile:
    """Represents a single changed file inside a commit."""

    path: str
    status: str
    diff: str = ""
    context: str = ""
    is_testable: bool = False
    skip_reason: str | None = None


@dataclass(frozen=True, slots=True)
class CommitContext:
    """Structured commit metadata, diff, and surrounding code context."""

    sha: str
    short_sha: str
    message: str
    author: str
    timestamp: str
    branch: str
    changed_files: list[ChangedFile] = field(default_factory=list)
    unified_diff: str = ""
    testable_files: list[str] = field(default_factory=list)
    skipped_files: list[str] = field(default_factory=list)
    is_testable: bool = False
    skip_reason: str | None = None


def _run_git(repo_path: Path, args: list[str]) -> str:
    """Run a git command inside `repo_path` and return stdout."""
    cmd = ["git", "-C", str(repo_path), *args]
    try:
        proc = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            check=False,
        )
    except FileNotFoundError as exc:
        raise GitError("Git executable was not found on PATH.") from exc

    if proc.returncode != 0:
        stderr = proc.stderr.strip() or proc.stdout.strip()
        raise GitError(f"Git command failed ({' '.join(args)}): {stderr}")
    return proc.stdout


def ensure_git_repo(repo_path: Path) -> None:
    """Verify that `repo_path` exists and is inside a Git working tree."""
    if not repo_path.exists():
        raise GitError(f"Target repository path does not exist: {repo_path}")
    out = _run_git(repo_path, ["rev-parse", "--is-inside-work-tree"]).strip().lower()
    if out != "true":
        raise GitError(f"Path is not a Git repository: {repo_path}")


def get_current_branch(repo_path: Path) -> str:
    """Return the active branch name, or 'HEAD' when detached."""
    branch = _run_git(repo_path, ["rev-parse", "--abbrev-ref", "HEAD"]).strip()
    return branch or "HEAD"


def resolve_commit_sha(repo_path: Path, ref: str = "HEAD") -> str:
    """Resolve a Git ref or abbreviated SHA to a full 40-char commit SHA."""
    ensure_git_repo(repo_path)
    return _run_git(repo_path, ["rev-parse", "--verify", f"{ref}^{{commit}}"]).strip()


def load_state(state_file: Path) -> dict[str, str]:
    """Load persisted watcher state from JSON."""
    if not state_file.exists():
        return {}
    try:
        raw = json.loads(state_file.read_text(encoding="utf-8"))
        if isinstance(raw, dict):
            return {str(k): str(v) for k, v in raw.items()}
    except (OSError, json.JSONDecodeError):
        return {}
    return {}


def save_state(state_file: Path, last_sha: str, branch: str) -> None:
    """Persist the latest processed commit SHA to `state_file`."""
    state_file.parent.mkdir(parents=True, exist_ok=True)
    payload = {
        "last_processed_sha": last_sha,
        "branch": branch,
    }
    state_file.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")


def get_new_commits(
    repo_path: Path,
    last_sha: str | None,
    branch: str | None = None,
) -> tuple[str, list[str]]:
    """Return `(head_sha, [new_shas_oldest_first])` since `last_sha`."""
    target_ref = branch or "HEAD"
    head_sha = resolve_commit_sha(repo_path, target_ref)

    if not last_sha:
        return head_sha, []
    if last_sha == head_sha:
        return head_sha, []

    # Verify last_sha still exists in repo (handles rebase/reset gracefully)
    try:
        _run_git(repo_path, ["cat-file", "-e", f"{last_sha}^{{commit}}"])
    except GitError:
        return head_sha, [head_sha]

    rev_out = _run_git(repo_path, ["rev-list", "--reverse", f"{last_sha}..{head_sha}"]).strip()
    if not rev_out:
        return head_sha, []
    commits = [line.strip() for line in rev_out.splitlines() if line.strip()]
    return head_sha, commits


def _is_test_path(posix_path: str) -> bool:
    """Return True if `posix_path` belongs to test suites rather than source code."""
    pure = PurePosixPath(posix_path)
    parts_lower = [part.lower() for part in pure.parts]
    name_lower = pure.name.lower()

    if any(part in {"test", "tests", "__tests__"} for part in parts_lower[:-1]):
        return True
    if name_lower == "conftest.py":
        return True
    if name_lower.startswith("test_") or name_lower.endswith("_test.py"):
        return True
    return False


def classify_changed_file(path: str, status: str) -> tuple[bool, str | None]:
    """Determine whether a changed file is testable source code."""
    if status.upper().startswith("D"):
        return False, "File deleted in commit"

    pure = PurePosixPath(path)
    if _is_test_path(path):
        return False, "Test file change"

    suffix = pure.suffix.lower()
    if suffix not in _TESTABLE_EXTENSIONS:
        return False, f"Non-Python or non-code file ({suffix or 'no extension'})"

    return True, None


def _extract_changed_line_ranges(diff_text: str) -> list[tuple[int, int]]:
    """Parse unified diff hunk headers into 1-based inclusive `(start, end)` ranges."""
    ranges: list[tuple[int, int]] = []
    for match in _HUNK_RE.finditer(diff_text):
        start = int(match.group(1))
        count = int(match.group(2)) if match.group(2) is not None else 1
        if count <= 0:
            ranges.append((max(1, start), max(1, start)))
        else:
            ranges.append((start, start + count - 1))
    return ranges


def _ranges_overlap(a_start: int, a_end: int, b_start: int, b_end: int) -> bool:
    return a_start <= b_end and b_start <= a_end


def extract_python_context(source: str, diff_text: str) -> str:
    """Extract imports and enclosing function/class definitions for changed lines."""
    lines = source.splitlines()
    if not lines:
        return ""
    if len(lines) <= _MAX_WHOLE_FILE_LINES:
        return source

    changed_ranges = _extract_changed_line_ranges(diff_text)
    if not changed_ranges:
        return "\n".join(lines[:120])

    try:
        tree = ast.parse(source)
    except SyntaxError:
        return _extract_line_windows(lines, changed_ranges)

    selected_blocks: list[tuple[int, int]] = []
    import_lines: list[str] = []

    for node in tree.body:
        if isinstance(node, (ast.Import, ast.ImportFrom)):
            start = node.lineno
            end = getattr(node, "end_lineno", node.lineno) or node.lineno
            import_lines.extend(lines[start - 1 : end])
        elif isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            start = node.lineno
            end = getattr(node, "end_lineno", node.lineno) or node.lineno
            if any(_ranges_overlap(start, end, r_start, r_end) for r_start, r_end in changed_ranges):
                selected_blocks.append((start, end))

    if not selected_blocks:
        return _extract_line_windows(lines, changed_ranges)

    parts: list[str] = []
    if import_lines:
        parts.append("# --- Module imports ---")
        parts.extend(import_lines)
        parts.append("")

    for start, end in selected_blocks:
        parts.append(f"# --- Lines {start}-{end} ---")
        parts.extend(lines[start - 1 : end])
        parts.append("")

    return "\n".join(parts).strip()


def _extract_line_windows(lines: list[str], changed_ranges: list[tuple[int, int]], pad: int = 15) -> str:
    snippets: list[str] = []
    for r_start, r_end in changed_ranges:
        start = max(1, r_start - pad)
        end = min(len(lines), r_end + pad)
        snippets.append(f"# --- Lines {start}-{end} ---")
        snippets.extend(lines[start - 1 : end])
        snippets.append("")
    return "\n".join(snippets).strip()


def _parse_name_status(raw: str) -> list[tuple[str, str]]:
    """Parse `git diff-tree --name-status` output into `(status, path)` tuples."""
    entries: list[tuple[str, str]] = []
    for line in raw.splitlines():
        if not line.strip():
            continue
        parts = line.split("\t")
        status = parts[0].strip()
        # Renames/copies have 3 columns: status, old_path, new_path
        path = parts[-1].strip()
        entries.append((status, path))
    return entries


def extract_commit_context(repo_path: Path, ref: str = "HEAD") -> CommitContext:
    """Extract commit metadata, diffs, and surrounding code context for `ref`."""
    sha = resolve_commit_sha(repo_path, ref)
    meta_raw = _run_git(
        repo_path,
        ["show", "-s", "--format=%H%x1f%h%x1f%an%x1f%cI%x1f%B", sha],
    )
    meta_parts = meta_raw.split("\x1f", maxsplit=4)
    full_sha = meta_parts[0].strip()
    short_sha = meta_parts[1].strip()
    author = meta_parts[2].strip()
    timestamp = meta_parts[3].strip()
    message = meta_parts[4].strip() if len(meta_parts) > 4 else ""
    branch = get_current_branch(repo_path)

    name_status_raw = _run_git(
        repo_path,
        ["diff-tree", "--no-commit-id", "--name-status", "-r", "--root", "-M", full_sha],
    )
    file_entries = _parse_name_status(name_status_raw)

    changed_files: list[ChangedFile] = []
    testable_files: list[str] = []
    skipped_files: list[str] = []
    diff_chunks: list[str] = []

    for status, path in file_entries:
        is_testable, skip_reason = classify_changed_file(path, status)
        file_diff = ""
        file_context = ""

        if not status.upper().startswith("D"):
            file_diff = _run_git(
                repo_path,
                ["show", "--no-color", "--unified=5", "--format=", full_sha, "--", path],
            ).strip()
            try:
                source_text = _run_git(repo_path, ["show", f"{full_sha}:{path}"])
                if path.lower().endswith(".py"):
                    file_context = extract_python_context(source_text, file_diff)
                else:
                    lines = source_text.splitlines()
                    file_context = "\n".join(lines[:220])[:8000]
            except GitError:
                file_context = ""

        if is_testable:
            testable_files.append(path)
            if file_diff:
                diff_chunks.append(file_diff)
        else:
            skipped_files.append(path)

        changed_files.append(
            ChangedFile(
                path=path,
                status=status,
                diff=file_diff,
                context=file_context,
                is_testable=is_testable,
                skip_reason=skip_reason,
            )
        )

    unified_diff = "\n\n".join(diff_chunks)
    if len(unified_diff) > _MAX_DIFF_CHARS:
        unified_diff = unified_diff[:_MAX_DIFF_CHARS] + "\n... [diff truncated]"

    commit_is_testable = bool(testable_files)
    commit_skip_reason: str | None = None
    if not commit_is_testable:
        if not file_entries:
            commit_skip_reason = "Commit contains no changed files."
        elif all(_is_test_path(p) for _, p in file_entries):
            commit_skip_reason = "Commit modifies only test files."
        else:
            commit_skip_reason = "Commit contains no testable Python source code changes."

    return CommitContext(
        sha=full_sha,
        short_sha=short_sha,
        message=message,
        author=author,
        timestamp=timestamp,
        branch=branch,
        changed_files=changed_files,
        unified_diff=unified_diff,
        testable_files=testable_files,
        skipped_files=skipped_files,
        is_testable=commit_is_testable,
        skip_reason=commit_skip_reason,
    )
