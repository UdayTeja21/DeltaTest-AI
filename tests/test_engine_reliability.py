"""Acceptance & reliability tests for dependency detection, accurate counting, failure classification, and PDF export."""

from __future__ import annotations

import subprocess
from pathlib import Path

from agent.dependency_manager import detect_dependencies, install_dependencies
from agent.orchestrator import _classify_failure_category, _classify_repair_category, _count_generated_tests
from agent.report_exporter import build_pdf_report
from agent.ui_server import parse_pytest_results


def test_dependency_detection_and_cached_install(tmp_path: Path) -> None:
    (tmp_path / "backend").mkdir()
    (tmp_path / "backend" / "requirements.txt").write_text("fastapi==0.115.0\npytest>=8.0\n", encoding="utf-8")

    plan = detect_dependencies(tmp_path)
    assert plan.package_manager == "pip"
    assert "backend/requirements.txt" in plan.manifests
    assert "fastapi" in plan.declared_packages

    def fake_run(cmd: list[str], **kwargs: object) -> subprocess.CompletedProcess[str]:
        return subprocess.CompletedProcess(cmd, 0, stdout="Successfully installed fastapi\n", stderr="")

    cache_root = tmp_path / ".dep_cache"
    res1 = install_dependencies(plan, tmp_path, cache_root, run_fn=fake_run)
    assert res1.status == "installed"
    assert res1.site_packages_dir is not None

    # Second call should hit cache without running pip
    res2 = install_dependencies(plan, tmp_path, cache_root)
    assert res2.status == "cached"


def test_scenarios_a_through_h_counting_classification_and_pdf() -> None:
    # A: All deps install and all tests pass
    parsed_a = parse_pytest_results("a.py::test_1 PASSED\na.py::test_2 PASSED\n=== 2 passed in 0.12s ===\n")
    assert parsed_a["execution_status"] == "PASSED"
    assert parsed_a["tests_executed"] == 2
    assert parsed_a["pass_rate"] == 100.0
    pdf_a = build_pdf_report({"status": "passed", "execution_status": "PASSED", "short_sha": "aaa1111"}, parsed_a)
    assert pdf_a.startswith(b"%PDF-1.4")

    # B: Test assertion fails
    parsed_b = parse_pytest_results("a.py::test_1 FAILED\n=== 1 failed in 0.10s ===\n")
    assert parsed_b["execution_status"] == "FAILED"
    assert _classify_failure_category(status="failed", stdout="AssertionError", stderr="", error=None) == "application_test_failure"

    # C: Missing dependency (ModuleNotFoundError during collection)
    stdout_c = "collecting ... collected 0 items / 1 error\nERROR _delta_tests/test_x.py\nModuleNotFoundError: No module named 'fastapi'\n=== 1 error in 0.2s ===\n"
    parsed_c = parse_pytest_results(stdout_c)
    assert parsed_c["tests_collected"] == 0
    assert parsed_c["tests_executed"] == 0
    assert parsed_c["collection_errors"] == 1
    assert parsed_c["execution_status"] == "BLOCKED"
    assert _classify_failure_category(status="failed", stdout=stdout_c, stderr="", error=None, exit_code=2) == "dependency_installation_failure"
    assert _classify_repair_category("ModuleNotFoundError: No module named 'fastapi'") == "dependency"

    # D: Invalid syntax count
    assert _count_generated_tests("def test_broken(:\n    pass\n") == 0
    assert _count_generated_tests("def test_one(): pass\ndef test_two(): pass\n") == 2
    assert _classify_repair_category("SyntaxError: invalid syntax") == "syntax"

    # E: Test collection fails
    stdout_e = "collecting ... collected 0 items / 1 error\nERROR collecting test_x.py\n=== 1 error in 0.1s ===\n"
    parsed_e = parse_pytest_results(stdout_e)
    assert parsed_e["execution_status"] == "BLOCKED"
    assert _classify_failure_category(status="failed", stdout=stdout_e, stderr="", error=None, exit_code=2) == "test_collection_error"

    # F: Execution timeout
    assert _classify_failure_category(status="failed", stdout="", stderr="", error="Timeout", timed_out=True) == "execution_timeout"

    # G: Sandbox infrastructure error
    assert _classify_failure_category(status="error", stdout="", stderr="Docker daemon not running", error="Docker error") == "sandbox_infrastructure_failure"

    # H: Some pass, some fail
    parsed_h = parse_pytest_results("a.py::test_1 PASSED\na.py::test_2 FAILED\n=== 1 passed, 1 failed in 0.2s ===\n")
    assert parsed_h["execution_status"] == "FAILED"
    assert parsed_h["tests_executed"] == 2
    assert parsed_h["pass_rate"] == 50.0
    pdf_h = build_pdf_report({"status": "failed", "execution_status": "FAILED", "failure_category": "application_test_failure", "short_sha": "hhh8888"}, parsed_h)
    assert pdf_h.startswith(b"%PDF-1.4")


def test_waf_json_guard_and_pdf_lifecycle_coverage_bars() -> None:
    from agent.security import scan_json_payload_waf

    assert scan_json_payload_waf({"sha": "abc1234", "allow_repair": True})[0] is True
    assert scan_json_payload_waf({"__proto__": {"admin": True}})[0] is False
    assert scan_json_payload_waf({"sha": "<script>alert(1)</script>"})[0] is False
    assert scan_json_payload_waf({"files": [{"content": "<script>ok</script>"}]}, skip_keys=frozenset({"files"}))[0] is True

    pdf = build_pdf_report(
        {
            "status": "passed",
            "execution_status": "PASSED",
            "short_sha": "cov1234",
            "lifecycle_stages": [{"step": 1, "name": "Repository preparation", "status": "passed", "duration_seconds": 0.01, "detail": "ok"}],
            "coverage_report": {
                "measured": True,
                "line_coverage_pct": 92.5,
                "covered_lines": 37,
                "num_statements": 40,
                "modules": [{"file": "app/main.py", "covered": 37, "statements": 40, "percent": 92.5}],
            },
        },
        parse_pytest_results("test_a.py::test_ok PASSED\n=== 1 passed in 0.05s ===\n"),
    )
    assert pdf.startswith(b"%PDF-1.4")
    assert b"%%EOF" in pdf
