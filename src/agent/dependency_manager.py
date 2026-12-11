"""Intelligent dependency detection and isolated installation for target repositories."""

from __future__ import annotations

import hashlib
import os
import re
import subprocess
import sys
import time
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any, Callable


@dataclass(frozen=True, slots=True)
class DependencyPlan:
    """Detected dependency manifests and package manager plan for a repository."""

    package_manager: str  # pip | uv | poetry | pipenv | npm | yarn | pnpm | none
    manifests: list[str] = field(default_factory=list)
    python_requirements_files: list[str] = field(default_factory=list)
    declared_packages: list[str] = field(default_factory=list)
    cache_key: str = ""

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(slots=True)
class DependencyInstallResult:
    """Outcome of isolated dependency installation and verification."""

    status: str  # none | cached | installed | failed
    package_manager: str
    manifests: list[str] = field(default_factory=list)
    declared_packages: list[str] = field(default_factory=list)
    site_packages_dir: str | None = None
    duration_seconds: float = 0.0
    logs: str = ""
    error: str | None = None

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


_REQ_PKG_RE = re.compile(r"^\s*([A-Za-z0-9][A-Za-z0-9._-]*)")


def _parse_requirements_packages(text: str) -> list[str]:
    pkgs: list[str] = []
    for raw in text.splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or line.startswith("-"):
            continue
        m = _REQ_PKG_RE.match(line)
        if m:
            pkgs.append(m.group(1).lower())
    return pkgs


def detect_dependencies(workspace_dir: Path) -> DependencyPlan:
    """Inspect manifests and lockfiles in `workspace_dir` to build a dependency plan."""
    candidate_names = [
        "requirements.txt",
        "requirements-dev.txt",
        "pyproject.toml",
        "poetry.lock",
        "uv.lock",
        "Pipfile",
        "package.json",
        "package-lock.json",
        "yarn.lock",
        "pnpm-lock.yaml",
    ]
    search_dirs = [workspace_dir]
    for sub in ("backend", "api", "server", "app", "frontend"):
        sub_path = workspace_dir / sub
        if sub_path.is_dir():
            search_dirs.append(sub_path)

    manifests: list[str] = []
    python_req_files: list[str] = []
    declared_packages: list[str] = []
    hasher = hashlib.sha256()
    hasher.update(sys.version.split()[0].encode("utf-8"))

    for directory in search_dirs:
        for name in candidate_names:
            fpath = directory / name
            if not fpath.is_file():
                continue
            rel = fpath.relative_to(workspace_dir).as_posix()
            if rel in manifests:
                continue
            manifests.append(rel)
            try:
                content = fpath.read_text(encoding="utf-8", errors="replace")
            except OSError:
                content = ""
            hasher.update(rel.encode("utf-8"))
            hasher.update(content.encode("utf-8"))

            if name in {"requirements.txt", "requirements-dev.txt"}:
                python_req_files.append(rel)
                declared_packages.extend(_parse_requirements_packages(content))

    # Determine primary package manager
    manifest_basenames = {Path(m).name for m in manifests}
    if "uv.lock" in manifest_basenames:
        pm = "uv"
    elif "poetry.lock" in manifest_basenames:
        pm = "poetry"
    elif "Pipfile" in manifest_basenames:
        pm = "pipenv"
    elif python_req_files or "pyproject.toml" in manifest_basenames:
        pm = "pip"
    elif "pnpm-lock.yaml" in manifest_basenames:
        pm = "pnpm"
    elif "yarn.lock" in manifest_basenames:
        pm = "yarn"
    elif "package.json" in manifest_basenames:
        pm = "npm"
    else:
        pm = "none"

    deduped_pkgs = list(dict.fromkeys(declared_packages))
    return DependencyPlan(
        package_manager=pm,
        manifests=manifests,
        python_requirements_files=python_req_files,
        declared_packages=deduped_pkgs,
        cache_key=hasher.hexdigest()[:16],
    )


def install_dependencies(
    plan: DependencyPlan,
    workspace_dir: Path,
    cache_root: Path,
    *,
    timeout_seconds: int = 120,
    run_fn: Callable[..., subprocess.CompletedProcess[str]] = subprocess.run,
) -> DependencyInstallResult:
    """Install Python dependencies into an isolated cached target directory."""
    started = time.monotonic()
    if not plan.python_requirements_files:
        return DependencyInstallResult(
            status="none",
            package_manager=plan.package_manager,
            manifests=list(plan.manifests),
            declared_packages=list(plan.declared_packages),
            duration_seconds=round(time.monotonic() - started, 3),
            logs="No Python requirements.txt manifests detected.",
        )

    target_dir = (cache_root / plan.cache_key).resolve()
    marker = target_dir / ".installed_ok"
    if marker.is_file():
        return DependencyInstallResult(
            status="cached",
            package_manager=plan.package_manager,
            manifests=list(plan.manifests),
            declared_packages=list(plan.declared_packages),
            site_packages_dir=str(target_dir),
            duration_seconds=round(time.monotonic() - started, 3),
            logs=f"Using cached isolated dependencies in {target_dir}",
        )

    target_dir.mkdir(parents=True, exist_ok=True)
    cmd = [
        sys.executable,
        "-m",
        "pip",
        "install",
        "--no-input",
        "--disable-pip-version-check",
        "--prefer-binary",
        "--target",
        str(target_dir),
    ]
    for rel_req in plan.python_requirements_files:
        cmd.extend(["-r", str((workspace_dir / rel_req).resolve())])

    try:
        proc = run_fn(
            cmd,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=timeout_seconds,
            check=False,
        )
    except (OSError, subprocess.TimeoutExpired) as exc:
        return DependencyInstallResult(
            status="failed",
            package_manager=plan.package_manager,
            manifests=list(plan.manifests),
            declared_packages=list(plan.declared_packages),
            site_packages_dir=str(target_dir),
            duration_seconds=round(time.monotonic() - started, 3),
            logs=str(exc),
            error=f"Dependency installation failed: {exc}",
        )

    combined_logs = "\n".join(part for part in (proc.stdout.strip(), proc.stderr.strip()) if part)
    if proc.returncode != 0:
        return DependencyInstallResult(
            status="failed",
            package_manager=plan.package_manager,
            manifests=list(plan.manifests),
            declared_packages=list(plan.declared_packages),
            site_packages_dir=str(target_dir),
            duration_seconds=round(time.monotonic() - started, 3),
            logs=combined_logs[-4000:],
            error=f"pip install exited with code {proc.returncode}",
        )

    marker.write_text("ok\n", encoding="utf-8")
    return DependencyInstallResult(
        status="installed",
        package_manager=plan.package_manager,
        manifests=list(plan.manifests),
        declared_packages=list(plan.declared_packages),
        site_packages_dir=str(target_dir),
        duration_seconds=round(time.monotonic() - started, 3),
        logs=combined_logs[-4000:],
    )


def detect_test_framework(workspace_dir: Path, target_files: list[str] | None = None) -> str:
    """Identify the primary testing framework (pytest, vitest, jest, or node:test) for the target files."""
    files = target_files or []
    is_js_only = bool(files) and all(
        f.lower().endswith((".js", ".jsx", ".ts", ".tsx", ".mjs", ".cjs")) for f in files
    )
    pkg_candidates = [workspace_dir / "package.json", workspace_dir / "frontend" / "package.json"]
    for pkg in pkg_candidates:
        if pkg.is_file():
            try:
                raw = pkg.read_text(encoding="utf-8", errors="replace").lower()
            except OSError:
                continue
            if "vitest" in raw and is_js_only:
                return "vitest"
            if "jest" in raw and is_js_only:
                return "jest"
    if is_js_only:
        return "node:test"
    return "pytest"
