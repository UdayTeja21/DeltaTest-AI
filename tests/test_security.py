"""Unit and integration tests for security middleware, headers, rate limiting, and Cloudflare guards."""

from __future__ import annotations

import io
import json
import re
import threading
import urllib.error
import urllib.request
from pathlib import Path

import pytest

from agent.config import AgentConfig
from agent.security import (
    SlidingWindowRateLimiter,
    build_csp_header,
    check_csrf_origin,
    extract_client_ip,
    inspect_path_safety,
    verify_access_token,
    verify_cf_access_headers,
    verify_turnstile_token,
)
from agent.ui_server import create_ui_server


def test_rate_limiter_enforces_limit_and_recovers() -> None:
    limiter = SlidingWindowRateLimiter(max_requests=2, window_seconds=10.0)
    r1 = limiter.check("1.2.3.4", now=100.0)
    r2 = limiter.check("1.2.3.4", now=101.0)
    r3 = limiter.check("1.2.3.4", now=102.0)
    assert r1.allowed is True and r1.remaining == 1
    assert r2.allowed is True and r2.remaining == 0
    assert r3.allowed is False and r3.retry_after_seconds >= 1

    # After window expires, requests are allowed again
    r4 = limiter.check("1.2.3.4", now=111.0)
    assert r4.allowed is True


def test_csp_header_uses_nonce_without_unsafe_eval() -> None:
    csp = build_csp_header("abc123nonce")
    assert "'nonce-abc123nonce'" in csp
    assert "unsafe-eval" not in csp
    assert "frame-ancestors 'none'" in csp


def test_cloudflare_ip_extraction_and_access_headers() -> None:
    headers = {"CF-Connecting-IP": "203.0.113.5", "X-Forwarded-For": "10.0.0.1"}
    assert extract_client_ip(headers, "127.0.0.1", trust_proxy_headers=True) == "203.0.113.5"
    assert extract_client_ip(headers, "127.0.0.1", trust_proxy_headers=False) == "127.0.0.1"

    ok, _ = verify_cf_access_headers({}, required=False)
    assert ok is True
    ok, err = verify_cf_access_headers({}, required=True)
    assert ok is False and "Cf-Access-Jwt-Assertion" in (err or "")
    ok, _ = verify_cf_access_headers({"Cf-Access-Jwt-Assertion": "jwt.tok"}, required=True)
    assert ok is True


def test_csrf_origin_and_access_token_and_path_safety() -> None:
    ok, _ = check_csrf_origin({"Host": "127.0.0.1:8765", "Origin": "http://127.0.0.1:8765"})
    assert ok is True
    ok, _ = check_csrf_origin({"Host": "127.0.0.1:8765", "Origin": "https://evil.example.com"})
    assert ok is False
    ok, _ = check_csrf_origin({"Host": "127.0.0.1:8765", "Origin": "null"})
    assert ok is False

    assert verify_access_token({"X-API-Key": "secret123"}, "secret123") is True
    assert verify_access_token({"Authorization": "Bearer secret123"}, "secret123") is True
    assert verify_access_token({"X-API-Key": "wrong"}, "secret123") is False

    assert inspect_path_safety("/api/runs")[0] is True
    assert inspect_path_safety("/api/runs/%2e%2e/etc/passwd")[0] is False


def test_turnstile_siteverify_passes_and_fails_closed() -> None:
    class _FakeResp:
        def __init__(self, status: int, body: dict) -> None:
            self.status = status
            self._buf = io.BytesIO(json.dumps(body).encode("utf-8"))

        def read(self) -> bytes:
            return self._buf.read()

        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

    ok, _ = verify_turnstile_token(
        "tok-1",
        "sec-1",
        remote_ip="203.0.113.5",
        urlopen_fn=lambda req, timeout=10.0: _FakeResp(200, {"success": True}),
    )
    assert ok is True

    ok, err = verify_turnstile_token(
        "tok-bad",
        "sec-1",
        urlopen_fn=lambda req, timeout=10.0: _FakeResp(200, {"success": False, "error-codes": ["invalid-input-response"]}),
    )
    assert ok is False and "rejected" in (err or "").lower()


def test_ui_server_security_headers_auth_csrf_and_rate_limit(tmp_path: Path) -> None:
    cfg = AgentConfig(
        gemini_api_key="test-key",
        target_repo_path=tmp_path,
        runs_dir=tmp_path / "runs",
        state_file=tmp_path / ".agent_state.json",
        rate_limit_per_minute=5,
        heavy_rate_limit_per_minute=2,
        dashboard_access_token="my-secret-token",
    )
    server = create_ui_server(cfg, host="127.0.0.1", port=0)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    base_url = f"http://127.0.0.1:{server.server_port}"

    try:
        # 1. HTML includes CSP nonce & security headers
        with urllib.request.urlopen(f"{base_url}/") as resp:
            html = resp.read().decode("utf-8")
            csp = resp.headers.get("Content-Security-Policy", "")
            assert resp.headers.get("X-Content-Type-Options") == "nosniff"
            assert resp.headers.get("X-Frame-Options") == "DENY"
            assert "unsafe-eval" not in csp
            m = re.search(r"'nonce-([^']+)'", csp)
            assert m is not None
            assert f'<script nonce="{m.group(1)}">' in html

        # 2. /api/security works without token and reports protections
        with urllib.request.urlopen(f"{base_url}/api/security") as resp:
            sec = json.loads(resp.read().decode("utf-8"))
            assert sec["csp_nonce_active"] is True
            assert sec["csrf_origin_guard"] is True
            assert sec["auth_token_required"] is True

        # 3. Protected endpoint rejects missing token (401)
        with pytest.raises(urllib.error.HTTPError) as exc_401:
            urllib.request.urlopen(f"{base_url}/api/runs")
        assert exc_401.value.code == 401

        # 4. Cross-origin POST rejected (403)
        bad_post = urllib.request.Request(
            f"{base_url}/api/sources/local",
            data=b"{}",
            headers={"Origin": "https://attacker.example", "X-API-Key": "my-secret-token"},
            method="POST",
        )
        with pytest.raises(urllib.error.HTTPError) as exc_403:
            urllib.request.urlopen(bad_post)
        assert exc_403.value.code == 403

        # 5. Rate limiter triggers HTTP 429 after exceeding 5 req/min
        with pytest.raises(urllib.error.HTTPError) as exc_429:
            for _ in range(4):
                urllib.request.urlopen(f"{base_url}/api/health")
        assert exc_429.value.code == 429
    finally:
        server.shutdown()
        server.server_close()


def test_ssrf_waf_commit_ref_and_code_security_scanner() -> None:
    from agent.security import inspect_code_security, validate_commit_ref, validate_github_url

    assert validate_github_url("https://github.com/UdayTeja21/DeltaTest-AI")[0] is True
    assert validate_github_url("http://github.com/user/repo")[0] is False
    assert validate_github_url("https://127.0.0.1/repo")[0] is False
    assert validate_github_url("https://169.254.169.254/latest/meta-data")[0] is False
    assert validate_github_url("https://localhost/repo")[0] is False

    assert validate_commit_ref("abc1234")[0] is True
    assert validate_commit_ref("feature/prod-1")[0] is True
    assert validate_commit_ref("--upload-pack=evil")[0] is False
    assert validate_commit_ref("abc;rm -rf /")[0] is False
    assert validate_commit_ref("a..b")[0] is False

    clean = inspect_code_security([("app.py", "def add(a, b):\n    return a + b\n")])
    assert clean["status"] == "clean"
    assert clean["findings_count"] == 0

    risky = inspect_code_security([("app.py", "x = eval(user_input)\n")])
    assert risky["status"] == "warnings"
    assert risky["findings_count"] >= 1
