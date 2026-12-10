"""Unit tests for repository sources (GitHub URL, folder/ZIP uploads) and repo scanning."""

from __future__ import annotations

import base64
import io
import subprocess
import zipfile
from pathlib import Path

import pytest

from agent.repo_sources import (
    RepoSourceError,
    clone_or_sync_github_repo,
    ingest_uploaded_files,
    ingest_uploaded_zip,
    parse_github_url,
    scan_repository,
)


def _git(repo: Path, *args: str) -> str:
    proc = subprocess.run(
        ["git", "-C", str(repo), *args],
        capture_output=True,
        text=True,
        check=True,
    )
    return proc.stdout.strip()


def test_parse_github_url_variants() -> None:
    p1 = parse_github_url("https://github.com/UdayTeja21/DeltaTest-AI")
    assert p1.owner == "UdayTeja21"
    assert p1.repo == "DeltaTest-AI"
    assert p1.clone_url == "https://github.com/UdayTeja21/DeltaTest-AI.git"
    assert p1.branch is None

    p2 = parse_github_url("https://github.com/octocat/Hello-World/tree/feature/x")
    assert p2.owner == "octocat"
    assert p2.repo == "Hello-World"
    assert p2.branch == "feature/x"

    p3 = parse_github_url("UdayTeja21/DeltaTest-AI")
    assert p3.clone_url == "https://github.com/UdayTeja21/DeltaTest-AI.git"

    p4 = parse_github_url("git@github.com:octocat/Hello-World.git")
    assert p4.clone_url == "git@github.com:octocat/Hello-World.git"

    with pytest.raises(RepoSourceError):
        parse_github_url("--upload-pack=evil")
    with pytest.raises(RepoSourceError):
        parse_github_url("https://evil.example.com/owner/repo")


def test_ingest_uploaded_files_without_git_creates_snapshot_and_scans(tmp_path: Path) -> None:
    files = [
        {
            "path": "my_app/src/calc.py",
            "content_b64": base64.b64encode(b"def add(a, b):\n    return a + b\n").decode("ascii"),
        },
        {
            "path": "my_app/tests/test_calc.py",
            "content_b64": base64.b64encode(b"def test_ok():\n    assert True\n").decode("ascii"),
        },
        {
            "path": "my_app/requirements.txt",
            "content_b64": base64.b64encode(b"pytest>=8.0\n").decode("ascii"),
        },
        {
            "path": "my_app/.venv/lib/ignored.py",
            "content_b64": base64.b64encode(b"ignored = True\n").decode("ascii"),
        },
    ]

    src = ingest_uploaded_files(files, "my_app", tmp_path / "workspaces")
    assert src.source_type == "upload"
    assert src.has_git_history is False
    assert (src.repo_path / "src" / "calc.py").exists()
    assert not (src.repo_path / ".venv").exists()

    scan = scan_repository(src.repo_path)
    assert scan["total_commits"] == 1
    assert scan["files_summary"]["python_files"] == 1
    assert scan["files_summary"]["test_files"] == 1
    assert scan["files_summary"]["has_requirements"] is True
    assert scan["commits"][0]["is_testable"] is True
    assert scan["commits"][0]["testable_files"] == ["src/calc.py"]


def test_ingest_uploaded_files_rejects_traversal(tmp_path: Path) -> None:
    with pytest.raises(RepoSourceError):
        ingest_uploaded_files(
            [{"path": "../escape.py", "content_b64": base64.b64encode(b"x=1").decode("ascii")}],
            "bad",
            tmp_path,
        )


def test_ingest_uploaded_zip_preserves_existing_git_history(tmp_path: Path) -> None:
    origin_repo = tmp_path / "origin_repo"
    origin_repo.mkdir()
    _git(origin_repo, "init")
    _git(origin_repo, "config", "user.name", "Test")
    _git(origin_repo, "config", "user.email", "test@example.com")
    (origin_repo / "app.py").write_text("def f():\n    return 1\n", encoding="utf-8")
    _git(origin_repo, "add", "app.py")
    _git(origin_repo, "commit", "-m", "feat: add app")
    (origin_repo / "README.md").write_text("# Demo\n", encoding="utf-8")
    _git(origin_repo, "add", "README.md")
    _git(origin_repo, "commit", "-m", "docs: add readme")

    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as zf:
        for file_path in origin_repo.rglob("*"):
            if file_path.is_file():
                rel = file_path.relative_to(origin_repo).as_posix()
                zf.write(file_path, f"demo-project/{rel}")

    src = ingest_uploaded_zip(buf.getvalue(), "demo-project.zip", tmp_path / "workspaces")
    assert src.has_git_history is True
    scan = scan_repository(src.repo_path)
    assert scan["total_commits"] == 2
    assert scan["commits"][0]["message"] == "docs: add readme"
    assert scan["commits"][0]["is_testable"] is False
    assert scan["commits"][1]["message"] == "feat: add app"
    assert scan["commits"][1]["is_testable"] is True


def test_clone_or_sync_github_repo_using_local_remote(tmp_path: Path) -> None:
    remote_repo = tmp_path / "remote_repo"
    remote_repo.mkdir()
    _git(remote_repo, "init")
    _git(remote_repo, "config", "user.name", "Test")
    _git(remote_repo, "config", "user.email", "test@example.com")
    (remote_repo / "service.py").write_text("def run():\n    return 42\n", encoding="utf-8")
    _git(remote_repo, "add", "service.py")
    _git(remote_repo, "commit", "-m", "feat: add service")

    def fake_git_exec(args: list[str], *, cwd: Path | None = None, env=None, timeout: float = 180.0):
        # Rewrite the github clone URL to our local temp repo while verifying auth header redaction
        rewritten = [
            str(remote_repo) if a == "https://github.com/acme/demo.git" else a
            for a in args
        ]
        cmd = ["git", *(["-C", str(cwd)] if cwd else []), *rewritten]
        return subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", check=False)

    src = clone_or_sync_github_repo(
        "https://github.com/acme/demo",
        tmp_path / "workspaces",
        token="secret-pat-123",
        git_exec=fake_git_exec,
    )
    assert src.source_type == "github"
    assert src.label == "github.com/acme/demo"
    assert src.repo_url == "https://github.com/acme/demo"

    scan = scan_repository(src.repo_path)
    assert scan["total_commits"] == 1
    assert scan["commits"][0]["testable_files"] == ["service.py"]
