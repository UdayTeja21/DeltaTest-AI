"""Unit tests for Git commit watching, diff extraction, and AST context parsing."""

from __future__ import annotations

import subprocess
from pathlib import Path

from agent.git_watcher import (
    extract_commit_context,
    extract_python_context,
    get_new_commits,
    load_state,
    save_state,
)


def _git(repo: Path, *args: str) -> str:
    proc = subprocess.run(
        ["git", "-C", str(repo), *args],
        capture_output=True,
        text=True,
        check=True,
    )
    return proc.stdout.strip()


def _init_repo(tmp_path: Path) -> Path:
    repo = tmp_path / "sample_repo"
    repo.mkdir()
    _git(repo, "init")
    _git(repo, "config", "user.name", "Test Author")
    _git(repo, "config", "user.email", "test@example.com")
    return repo


def test_extract_commit_context_for_python_root_and_followup_commits(tmp_path: Path) -> None:
    repo = _init_repo(tmp_path)
    src_file = repo / "calc.py"
    src_file.write_text(
        "def add(a: int, b: int) -> int:\n    return a + b\n",
        encoding="utf-8",
    )
    _git(repo, "add", "calc.py")
    _git(repo, "commit", "-m", "feat: add calc module")
    first_sha = _git(repo, "rev-parse", "HEAD")

    ctx1 = extract_commit_context(repo, first_sha)
    assert ctx1.sha == first_sha
    assert ctx1.is_testable is True
    assert ctx1.testable_files == ["calc.py"]
    assert "def add" in ctx1.unified_diff
    assert "def add" in ctx1.changed_files[0].context

    # Second commit modifies only README.md -> should be skipped cleanly
    readme = repo / "README.md"
    readme.write_text("# Sample Repo\n", encoding="utf-8")
    _git(repo, "add", "README.md")
    _git(repo, "commit", "-m", "docs: add readme")
    second_sha = _git(repo, "rev-parse", "HEAD")

    ctx2 = extract_commit_context(repo, second_sha)
    assert ctx2.is_testable is False
    assert ctx2.testable_files == []
    assert ctx2.skipped_files == ["README.md"]
    assert ctx2.skip_reason is not None


def test_skips_test_only_commit(tmp_path: Path) -> None:
    repo = _init_repo(tmp_path)
    tests_dir = repo / "tests"
    tests_dir.mkdir()
    (tests_dir / "test_calc.py").write_text("def test_ok():\n    assert True\n", encoding="utf-8")
    _git(repo, "add", "tests/test_calc.py")
    _git(repo, "commit", "-m", "test: add unit test")

    ctx = extract_commit_context(repo, "HEAD")
    assert ctx.is_testable is False
    assert "test files" in (ctx.skip_reason or "").lower()


def test_state_persistence_and_new_commit_detection(tmp_path: Path) -> None:
    repo = _init_repo(tmp_path)
    (repo / "app.py").write_text("x = 1\n", encoding="utf-8")
    _git(repo, "add", "app.py")
    _git(repo, "commit", "-m", "c1")
    sha1 = _git(repo, "rev-parse", "HEAD")

    state_file = tmp_path / ".agent_state.json"
    save_state(state_file, sha1, "main")
    assert load_state(state_file)["last_processed_sha"] == sha1

    (repo / "app.py").write_text("x = 2\n", encoding="utf-8")
    _git(repo, "add", "app.py")
    _git(repo, "commit", "-m", "c2")
    sha2 = _git(repo, "rev-parse", "HEAD")

    (repo / "app.py").write_text("x = 3\n", encoding="utf-8")
    _git(repo, "add", "app.py")
    _git(repo, "commit", "-m", "c3")
    sha3 = _git(repo, "rev-parse", "HEAD")

    head_sha, new_commits = get_new_commits(repo, sha1)
    assert head_sha == sha3
    assert new_commits == [sha2, sha3]


def test_extract_python_context_slices_large_files_by_ast() -> None:
    lines = ["import math", ""]
    lines.extend([f"# filler {i}" for i in range(190)])
    lines.extend(
        [
            "def untouched() -> int:",
            "    return 1",
            "",
            "def target_fn(x: int) -> int:",
            "    return x * 2",
        ]
    )
    source = "\n".join(lines) + "\n"
    diff = "@@ -195,2 +195,2 @@\n-    return x\n+    return x * 2\n"

    ctx = extract_python_context(source, diff)
    assert "import math" in ctx
    assert "def target_fn" in ctx
    assert "def untouched" not in ctx
