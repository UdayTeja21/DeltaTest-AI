"""Application security middleware: CSP nonces, security headers, rate limiting, CSRF guard, and Cloudflare integration."""

from __future__ import annotations

import hashlib
import hmac
import ipaddress
import json
import re
import secrets
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from collections import deque
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any, Callable
from urllib.parse import urlparse


@dataclass(frozen=True, slots=True)
class RateLimitResult:
    """Outcome of a sliding-window rate limit check."""

    allowed: bool
    limit: int
    remaining: int
    retry_after_seconds: int = 0


class SlidingWindowRateLimiter:
    """Thread-safe per-IP sliding-window rate limiter (Cloudflare-style edge throttling)."""

    def __init__(self, max_requests: int = 120, window_seconds: float = 60.0) -> None:
        self.max_requests = max(1, max_requests)
        self.window_seconds = max(1.0, window_seconds)
        self._lock = threading.Lock()
        self._buckets: dict[str, deque[float]] = {}

    def check(self, key: str, *, now: float | None = None) -> RateLimitResult:
        ts = time.monotonic() if now is None else now
        cutoff = ts - self.window_seconds
        with self._lock:
            dq = self._buckets.get(key)
            if dq is None:
                dq = deque()
                self._buckets[key] = dq
            while dq and dq[0] <= cutoff:
                dq.popleft()

            if len(dq) >= self.max_requests:
                oldest = dq[0]
                retry_after = max(1, int(self.window_seconds - (ts - oldest)) + 1)
                return RateLimitResult(
                    allowed=False,
                    limit=self.max_requests,
                    remaining=0,
                    retry_after_seconds=retry_after,
                )

            dq.append(ts)
            remaining = max(0, self.max_requests - len(dq))
            return RateLimitResult(
                allowed=True,
                limit=self.max_requests,
                remaining=remaining,
                retry_after_seconds=0,
            )


def generate_csp_nonce() -> str:
    """Return a fresh cryptographically random CSP nonce."""
    return secrets.token_urlsafe(16)


def build_csp_header(nonce: str, *, allow_turnstile: bool = False) -> str:
    """Build a strict Content-Security-Policy header without unsafe-eval or unsafe-inline scripts."""
    script_src = f"'self' 'nonce-{nonce}'"
    frame_src = "'none'"
    connect_src = "'self'"
    if allow_turnstile:
        script_src += " https://challenges.cloudflare.com"
        frame_src = "https://challenges.cloudflare.com"
        connect_src += " https://challenges.cloudflare.com"

    directives = [
        "default-src 'self'",
        f"script-src {script_src}",
        "style-src 'self' 'unsafe-inline'",
        "img-src 'self' data:",
        f"connect-src {connect_src}",
        f"frame-src {frame_src}",
        "object-src 'none'",
        "base-uri 'self'",
        "frame-ancestors 'none'",
        "form-action 'self'",
    ]
    return "; ".join(directives)


def extract_client_ip(
    headers: Any,
    remote_addr: str,
    *,
    trust_proxy_headers: bool = True,
) -> str:
    """Resolve client IP, honoring Cloudflare CF-Connecting-IP when trusted."""
    if trust_proxy_headers and headers is not None:
        cf_ip = (headers.get("CF-Connecting-IP") or "").strip()
        if cf_ip:
            return cf_ip
        true_ip = (headers.get("True-Client-IP") or "").strip()
        if true_ip:
            return true_ip
        xff = (headers.get("X-Forwarded-For") or "").strip()
        if xff:
            first = xff.split(",")[0].strip()
            if first:
                return first
    return remote_addr or "unknown"


def is_https_request(headers: Any) -> bool:
    """Detect HTTPS behind Cloudflare or a reverse proxy."""
    if headers is None:
        return False
    proto = (headers.get("X-Forwarded-Proto") or "").strip().lower()
    if proto == "https":
        return True
    cf_visitor = (headers.get("CF-Visitor") or "").strip()
    if '"scheme":"https"' in cf_visitor or '"scheme": "https"' in cf_visitor:
        return True
    return False


def check_csrf_origin(
    headers: Any,
    *,
    allowed_origins: tuple[str, ...] = (),
) -> tuple[bool, str | None]:
    """Verify Origin/Referer on mutating requests matches Host or configured allowlist."""
    if headers is None:
        return True, None

    origin = (headers.get("Origin") or "").strip()
    referer = (headers.get("Referer") or "").strip()
    candidate = origin or referer
    if not candidate or candidate == "null":
        # Non-browser clients (curl/urllib) typically omit Origin/Referer.
        # Browsers sending Origin: null on cross-origin/sandboxed POSTs are rejected unless no Origin was sent.
        if origin == "null":
            return False, "Blocked request with null Origin."
        return True, None

    parsed = urlparse(candidate)
    if not parsed.netloc:
        return False, "Blocked request with malformed Origin/Referer."

    if allowed_origins:
        normalized_origin = f"{parsed.scheme}://{parsed.netloc}".lower()
        if normalized_origin in {o.rstrip("/").lower() for o in allowed_origins}:
            return True, None

    host_header = (
        headers.get("X-Forwarded-Host")
        or headers.get("Host")
        or ""
    ).strip().lower()
    if not host_header:
        return True, None

    # Support comma-separated X-Forwarded-Host
    expected_hosts = {h.strip().lower() for h in host_header.split(",") if h.strip()}
    if parsed.netloc.lower() in expected_hosts:
        return True, None

    return False, f"Cross-origin POST blocked (origin={parsed.netloc}, host={host_header})."


def verify_access_token(headers: Any, expected_token: str) -> bool:
    """Constant-time validation of Bearer or X-API-Key access token."""
    if not expected_token:
        return True
    if headers is None:
        return False
    api_key = (headers.get("X-API-Key") or "").strip()
    if api_key and hmac.compare_digest(api_key, expected_token):
        return True
    auth = (headers.get("Authorization") or "").strip()
    if auth.lower().startswith("bearer "):
        bearer = auth[7:].strip()
        if bearer and hmac.compare_digest(bearer, expected_token):
            return True
    return False


def verify_cf_access_headers(headers: Any, *, required: bool = False) -> tuple[bool, str | None]:
    """Check Cloudflare Zero Trust Access JWT assertion header when enabled."""
    if not required:
        return True, None
    if headers is None:
        return False, "Cloudflare Access header missing."
    jwt_assertion = (headers.get("Cf-Access-Jwt-Assertion") or "").strip()
    if not jwt_assertion:
        return False, "Cloudflare Zero Trust Access assertion (Cf-Access-Jwt-Assertion) is required."
    return True, None


def verify_turnstile_token(
    token: str,
    secret_key: str,
    *,
    remote_ip: str = "",
    urlopen_fn: Callable[..., Any] = urllib.request.urlopen,
) -> tuple[bool, str | None]:
    """Verify Cloudflare Turnstile response token server-side via siteverify (fail-closed)."""
    if not secret_key:
        return True, None
    clean_token = (token or "").strip()
    if not clean_token or len(clean_token) > 2048:
        return False, "Cloudflare Turnstile verification token is missing or invalid."

    form_data = {
        "secret": secret_key,
        "response": clean_token,
    }
    if remote_ip and remote_ip != "unknown":
        form_data["remoteip"] = remote_ip

    encoded = urllib.parse.urlencode(form_data).encode("utf-8")
    req = urllib.request.Request(
        "https://challenges.cloudflare.com/turnstile/v0/siteverify",
        data=encoded,
        headers={"Content-Type": "application/x-www-form-urlencoded"},
        method="POST",
    )
    try:
        with urlopen_fn(req, timeout=10.0) as resp:
            if getattr(resp, "status", 200) != 200:
                return False, f"Turnstile verification failed (HTTP {resp.status})."
            result = json.loads(resp.read().decode("utf-8"))
    except (urllib.error.URLError, TimeoutError, json.JSONDecodeError, OSError) as exc:
        return False, f"Turnstile verification error (fail-closed): {exc}"

    if not isinstance(result, dict) or not result.get("success"):
        codes = result.get("error-codes") if isinstance(result, dict) else None
        return False, f"Turnstile challenge rejected ({codes or 'verification failed'})."
    return True, None


def inspect_path_safety(raw_path: str) -> tuple[bool, str | None]:
    """Reject basic path-traversal / null-byte injection probes on HTTP routes."""
    if "\x00" in raw_path:
        return False, "Null byte detected in URL path."
    lowered = raw_path.lower()
    if "/../" in lowered or lowered.endswith("/..") or "%2e%2e" in lowered:
        return False, "Path traversal sequence blocked."
    return True, None


_SAFE_COMMIT_REF_RE = re.compile(r"^[A-Za-z0-9._/~^-]{1,120}$")
_WAF_XSS_RE = re.compile(r"(?:<\s*script\b|javascript\s*:|\bon(?:error|load|click)\s*=)", re.IGNORECASE)
_POISON_KEYS = frozenset({"__proto__", "constructor", "prototype"})


def scan_json_payload_waf(
    obj: Any,
    *,
    depth: int = 0,
    skip_keys: frozenset[str] = frozenset(),
) -> tuple[bool, str | None]:
    """Inspect parsed JSON payloads against prototype pollution, deep nesting, null bytes, and XSS probes."""
    if depth > 12:
        return False, "WAF Guard: JSON payload nesting exceeds safe depth limit."
    if isinstance(obj, dict):
        for key, val in obj.items():
            k_str = str(key)
            if k_str in _POISON_KEYS:
                return False, f"WAF Guard: Blocked unsafe JSON key '{k_str}'."
            if "\x00" in k_str:
                return False, "WAF Guard: Null byte detected in JSON key."
            if k_str in skip_keys:
                continue
            ok, err = scan_json_payload_waf(val, depth=depth + 1, skip_keys=skip_keys)
            if not ok:
                return False, err
    elif isinstance(obj, list):
        for item in obj:
            ok, err = scan_json_payload_waf(item, depth=depth + 1, skip_keys=skip_keys)
            if not ok:
                return False, err
    elif isinstance(obj, str):
        if "\x00" in obj:
            return False, "WAF Guard: Null byte detected in JSON string."
        if _WAF_XSS_RE.search(obj):
            return False, "WAF Guard: Blocked potentially unsafe script/XSS payload."
    return True, None
_SECRET_AND_RISKY_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("Hardcoded API/Cloud token", re.compile(r"(?:AIza[0-9A-Za-z_-]{20,}|ghp_[0-9A-Za-z]{20,}|AKIA[0-9A-Z]{16}|sk-[A-Za-z0-9]{20,})")),
    ("Dynamic eval/exec call", re.compile(r"\b(?:eval|exec)\s*\(")),
    ("Shell injection risk (shell=True)", re.compile(r"subprocess\.\w+\([^)]*shell\s*=\s*True")),
    ("Unsafe deserialization (pickle.loads)", re.compile(r"\bpickle\.loads?\s*\(")),
    ("Unsafe YAML load", re.compile(r"\byaml\.load\s*\((?![^)]*SafeLoader)")),
)


class SecurityTelemetry:
    """Thread-safe counters tracking active WAF, SSRF, CSRF, auth, and rate-limit enforcement."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self.requests_inspected: int = 0
        self.waf_blocks: int = 0
        self.csrf_blocks: int = 0
        self.rate_limit_blocks: int = 0
        self.ssrf_blocks: int = 0
        self.auth_blocks: int = 0
        self.last_blocked_reason: str | None = None
        self.last_event_at: str | None = None

    def record_request(self) -> None:
        with self._lock:
            self.requests_inspected += 1

    def record_block(self, category: str, reason: str) -> None:
        with self._lock:
            if category == "rate_limit":
                self.rate_limit_blocks += 1
            elif category == "csrf":
                self.csrf_blocks += 1
            elif category == "ssrf":
                self.ssrf_blocks += 1
            elif category == "auth":
                self.auth_blocks += 1
            else:
                self.waf_blocks += 1
            self.last_blocked_reason = reason
            self.last_event_at = datetime.now(timezone.utc).isoformat()

    def snapshot(self) -> dict[str, Any]:
        with self._lock:
            total_blocks = (
                self.waf_blocks
                + self.csrf_blocks
                + self.rate_limit_blocks
                + self.ssrf_blocks
                + self.auth_blocks
            )
            return {
                "requests_inspected": self.requests_inspected,
                "total_blocks": total_blocks,
                "waf_blocks": self.waf_blocks,
                "csrf_blocks": self.csrf_blocks,
                "rate_limit_blocks": self.rate_limit_blocks,
                "ssrf_blocks": self.ssrf_blocks,
                "auth_blocks": self.auth_blocks,
                "last_blocked_reason": self.last_blocked_reason,
                "last_event_at": self.last_event_at,
            }


def validate_github_url(raw_url: str) -> tuple[bool, str | None]:
    """Enforce HTTPS-only GitHub/Git URLs and block SSRF targets (loopback, link-local, private IPs)."""
    clean = (raw_url or "").strip()
    if not clean:
        return False, "Repository URL cannot be empty."
    parsed = urlparse(clean)
    if parsed.scheme.lower() != "https":
        return False, "SSRF Guard: Only HTTPS repository URLs are permitted."
    host = (parsed.hostname or "").strip().lower()
    if not host:
        return False, "SSRF Guard: Missing repository hostname."
    if host in {"localhost", "localhost.localdomain"} or host.endswith(".local"):
        return False, f"SSRF Guard: Blocked local hostname '{host}'."
    try:
        ip_obj = ipaddress.ip_address(host)
    except ValueError:
        ip_obj = None
    if ip_obj is not None and (
        ip_obj.is_private
        or ip_obj.is_loopback
        or ip_obj.is_link_local
        or ip_obj.is_reserved
        or ip_obj.is_multicast
    ):
        return False, f"SSRF Guard: Blocked non-public IP address '{host}'."
    return True, None


def validate_commit_ref(ref: str) -> tuple[bool, str | None]:
    """Validate commit SHAs and branch refs against argument injection and traversal."""
    clean = (ref or "").strip()
    if not clean:
        return False, "Commit reference cannot be empty."
    if clean.startswith("-") or ".." in clean or "\x00" in clean:
        return False, "WAF Guard: Unsafe commit reference syntax blocked."
    if not _SAFE_COMMIT_REF_RE.match(clean):
        return False, "WAF Guard: Commit reference contains disallowed characters."
    return True, None


def inspect_code_security(files_and_diffs: list[tuple[str, str]]) -> dict[str, Any]:
    """Scan changed code snippets for common secrets and dangerous sinks."""
    findings: list[dict[str, str]] = []
    for file_path, snippet in files_and_diffs:
        if not snippet:
            continue
        for label, pattern in _SECRET_AND_RISKY_PATTERNS:
            if pattern.search(snippet):
                findings.append({"file": file_path, "issue": label})
    return {
        "status": "warnings" if findings else "clean",
        "findings_count": len(findings),
        "findings": findings[:20],
    }


def verify_github_webhook_signature(
    raw_body: bytes,
    signature_header: str,
    secret: str,
) -> tuple[bool, str | None]:
    """Verify GitHub X-Hub-Signature-256 HMAC signature in constant time."""
    if not secret:
        return False, "GitHub webhook secret (GITHUB_WEBHOOK_SECRET) is not configured."
    sig = (signature_header or "").strip()
    if not sig.startswith("sha256="):
        return False, "Missing or invalid X-Hub-Signature-256 header."
    expected = "sha256=" + hmac.new(secret.encode("utf-8"), raw_body, hashlib.sha256).hexdigest()
    if not hmac.compare_digest(expected, sig):
        return False, "Invalid GitHub webhook signature."
    return True, None
