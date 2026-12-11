"""Command-line interface for Delta Test AI."""

from __future__ import annotations

import argparse
import os
import sys
import webbrowser
from dataclasses import replace
from pathlib import Path

from agent.config import AgentConfig, ConfigError
from agent.git_watcher import GitError
from agent.orchestrator import Orchestrator
from agent.sandbox_runner import SandboxError, SandboxRunner
from agent.ui_server import create_ui_server


def build_parser() -> argparse.ArgumentParser:
    """Construct the CLI argument parser."""
    parser = argparse.ArgumentParser(
        prog="delta-test",
        description="Delta Test AI — Autonomous Git-Commit Test Agent with Docker sandbox execution.",
    )
    parser.add_argument(
        "--env-file",
        type=Path,
        default=None,
        help="Optional path to a .env configuration file.",
    )

    subparsers = parser.add_subparsers(dest="command", required=True)

    watch_parser = subparsers.add_parser(
        "watch",
        help="Continuously poll a local Git repository for new commits.",
    )
    watch_parser.add_argument(
        "--repo",
        type=Path,
        default=None,
        help="Override TARGET_REPO_PATH.",
    )
    watch_parser.add_argument(
        "--branch",
        type=str,
        default=None,
        help="Override TARGET_BRANCH.",
    )
    watch_parser.add_argument(
        "--interval",
        type=int,
        default=None,
        help="Override POLL_INTERVAL_SECONDS.",
    )
    watch_parser.add_argument(
        "--include-head",
        action="store_true",
        help="If no state file exists yet, process current HEAD immediately before watching.",
    )
    watch_parser.add_argument(
        "--once",
        action="store_true",
        help="Run a single poll cycle and exit.",
    )

    run_parser = subparsers.add_parser(
        "run-commit",
        help="Generate and sandbox-run unit tests for a specific commit SHA or Git ref.",
    )
    run_parser.add_argument(
        "sha",
        type=str,
        help="Commit SHA or Git ref (e.g., HEAD, abc1234).",
    )
    run_parser.add_argument(
        "--repo",
        type=Path,
        default=None,
        help="Override TARGET_REPO_PATH.",
    )
    run_parser.add_argument(
        "--no-repair",
        action="store_true",
        help="Disable the bounded 1-attempt self-correction loop.",
    )

    build_parser_cmd = subparsers.add_parser(
        "build-sandbox",
        help="Build the isolated Docker sandbox image from Dockerfile.sandbox.",
    )
    build_parser_cmd.add_argument(
        "--dockerfile",
        type=Path,
        default=Path("Dockerfile.sandbox"),
        help="Path to the sandbox Dockerfile (default: Dockerfile.sandbox).",
    )
    build_parser_cmd.add_argument(
        "--requirements",
        type=Path,
        default=None,
        help="Optional target repo requirements.txt to bake into the offline sandbox image.",
    )

    ui_parser = subparsers.add_parser(
        "ui",
        help="Start the local web dashboard to inspect run reports and trigger commits.",
    )
    ui_parser.add_argument(
        "--host",
        type=str,
        default=None,
        help="Host interface to bind (default: 0.0.0.0 when PORT is set, else 127.0.0.1).",
    )
    ui_parser.add_argument(
        "--port",
        type=int,
        default=None,
        help="Port to serve the dashboard on (default: $PORT or 8765).",
    )
    ui_parser.add_argument(
        "--repo",
        type=Path,
        default=None,
        help="Override TARGET_REPO_PATH.",
    )
    ui_parser.add_argument(
        "--no-open",
        action="store_true",
        help="Do not automatically open the dashboard URL in your browser.",
    )

    return parser


def main(argv: list[str] | None = None) -> int:
    """CLI entry point."""
    parser = build_parser()
    args = parser.parse_args(argv)

    require_key = args.command not in {"build-sandbox", "ui"}
    try:
        config = AgentConfig.from_env(args.env_file, require_api_key=require_key)
    except ConfigError as exc:
        print(f"[ERROR] Configuration error: {exc}", file=sys.stderr)
        return 1

    if getattr(args, "repo", None) is not None:
        config = replace(config, target_repo_path=args.repo.expanduser().resolve())
    if getattr(args, "branch", None) is not None:
        config = replace(config, target_branch=args.branch)
    if getattr(args, "interval", None) is not None:
        if args.interval < 1:
            print("[ERROR] --interval must be >= 1 second.", file=sys.stderr)
            return 1
        config = replace(config, poll_interval_seconds=args.interval)

    if args.command == "build-sandbox":
        runner = SandboxRunner(config, dockerfile_path=args.dockerfile)
        try:
            print(f"[SANDBOX] Building Docker image {config.sandbox_image} from {args.dockerfile}...")
            runner.check_docker_available()
            runner.build_image(requirements_file=args.requirements)
            print(f"[SANDBOX] Image {config.sandbox_image} built successfully.")
            return 0
        except SandboxError as exc:
            print(f"[ERROR] {exc}", file=sys.stderr)
            return 1

    if args.command == "ui":
        env_port = os.environ.get("PORT", "").strip()
        bind_port = args.port if args.port is not None else (int(env_port) if env_port.isdigit() else 8765)
        bind_host = args.host or os.environ.get("HOST", "").strip() or ("0.0.0.0" if env_port else "127.0.0.1")
        server = create_ui_server(config, host=bind_host, port=bind_port)
        url = f"http://{bind_host}:{server.server_port}"
        print(f"[UI] Delta Test AI dashboard running at {url} (Ctrl+C to stop)")
        if not args.no_open and bind_host in {"127.0.0.1", "localhost"}:
            webbrowser.open(url)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            print("\n[UI] Dashboard stopped.")
        finally:
            server.server_close()
        return 0

    orchestrator = Orchestrator(config)

    if args.command == "run-commit":
        report = orchestrator.process_commit(args.sha, allow_repair=not args.no_repair)
        return 0 if report.status in {"passed", "skipped"} else 1

    if args.command == "watch":
        try:
            orchestrator.watch(include_head=args.include_head, once=args.once)
            return 0
        except (GitError, ConfigError) as exc:
            print(f"[ERROR] {exc}", file=sys.stderr)
            return 1

    parser.print_help()
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
