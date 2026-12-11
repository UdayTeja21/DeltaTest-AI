"""LLM-powered pytest generation with a pluggable provider interface."""

from __future__ import annotations

import ast
import json
import random
import re
import time
import urllib.error
import urllib.request
from dataclasses import dataclass
from typing import Any, Callable, Protocol, runtime_checkable

from agent.config import AgentConfig
from agent.git_watcher import CommitContext

_JSON_FENCE_RE = re.compile(r"```(?:json)?\s*\n(.*?)```", re.DOTALL | re.IGNORECASE)
_PYTHON_FENCE_RE = re.compile(r"```(?:python|py)\s*\n(.*?)```", re.DOTALL | re.IGNORECASE)

SYSTEM_PROMPT = """You are Delta Test AI, an expert Python software quality engineer.
Your task is to generate clean, deterministic, self-contained pytest unit tests for a Git commit.

Rules:
1. Write tests ONLY using Python standard library + pytest (no third-party packages unless clearly part of the target code).
2. Cover normal behavior, boundary conditions, and edge/error cases for the modified functions or classes.
3. Keep tests 100% deterministic: avoid real network calls, wall-clock flakiness, or non-deterministic randomness (use pytest monkeypatch/unittest.mock if needed).
4. Assume pytest runs inside an isolated container or temp workspace rooted at the repository root (with PYTHONPATH including repo root and src/). Import Python target modules using their repository import path (e.g., if file is src/pkg/mod.py, import pkg.mod; if pkg/mod.py, import pkg.mod).
5. Never rely on trivial file-existence or non-empty-content checks when source code or a diff is provided. Inspect the actual exported functions, classes, API endpoints, request/response handling, headers, error paths, and boundary conditions, and write meaningful functional/behavioral assertions (executing via Node/subprocess if JS/TS, or direct Python imports for Python).
6. Return ONLY a JSON object with this exact schema:
{
  "target_files": ["path/to/file.py"],
  "rationale": "Brief explanation of what behaviors and edge cases the tests cover.",
  "test_code": "Full valid Python pytest module source code as a string."
}
"""


class LLMProviderError(RuntimeError):
    """Base error for LLM provider failures."""


class RateLimitError(LLMProviderError):
    """Raised when the LLM API returns HTTP 429 and retries are exhausted."""


class InvalidGeneratedCodeError(LLMProviderError):
    """Raised when the LLM output cannot be parsed into valid Python test code."""

    def __init__(self, message: str, *, raw_code: str = "") -> None:
        super().__init__(message)
        self.raw_code = raw_code


@dataclass(frozen=True, slots=True)
class GeneratedTests:
    """Structured output returned by the test generator."""

    test_code: str
    target_files: list[str]
    rationale: str
    test_filename: str
    raw_response: str = ""


@runtime_checkable
class LLMProvider(Protocol):
    """Pluggable LLM backend protocol so Gemini or local/open models can be swapped."""

    def generate(self, system_prompt: str, user_prompt: str) -> str:
        """Return the model's raw text response for the given prompts."""
        ...


class GeminiProvider:
    """Google AI Studio Gemini API provider using the zero-cost REST endpoint."""

    API_BASE = "https://generativelanguage.googleapis.com/v1beta/models"

    def __init__(
        self,
        api_key: str,
        model: str = "gemini-3.5-flash-lite",
        *,
        max_retries: int = 3,
        timeout_seconds: float = 60.0,
        base_backoff_seconds: float = 2.0,
        sleep_fn: Callable[[float], None] = time.sleep,
        urlopen_fn: Callable[..., Any] = urllib.request.urlopen,
    ) -> None:
        self.api_key = api_key
        self.model = model
        self.max_retries = max(0, max_retries)
        self.timeout_seconds = timeout_seconds
        self.base_backoff_seconds = base_backoff_seconds
        self._sleep = sleep_fn
        self._urlopen = urlopen_fn

    def generate(self, system_prompt: str, user_prompt: str) -> str:
        url = f"{self.API_BASE}/{self.model}:generateContent"
        payload = {
            "systemInstruction": {"parts": [{"text": system_prompt}]},
            "contents": [{"role": "user", "parts": [{"text": user_prompt}]}],
            "generationConfig": {
                "temperature": 0.2,
                "responseMimeType": "application/json",
            },
        }
        body = json.dumps(payload).encode("utf-8")
        headers = {
            "Content-Type": "application/json",
            "x-goog-api-key": self.api_key,
        }

        last_error: Exception | None = None
        for attempt in range(self.max_retries + 1):
            req = urllib.request.Request(url, data=body, headers=headers, method="POST")
            try:
                with self._urlopen(req, timeout=self.timeout_seconds) as resp:
                    raw_bytes = resp.read()
                data = json.loads(raw_bytes.decode("utf-8"))
                return _extract_gemini_text(data)
            except urllib.error.HTTPError as exc:
                err_body = _read_http_error_body(exc)
                last_error = exc
                retryable = exc.code == 429 or 500 <= exc.code < 600
                if not retryable or attempt >= self.max_retries:
                    if exc.code == 429:
                        raise RateLimitError(
                            f"Gemini API rate-limited (HTTP 429) after {attempt + 1} attempt(s): {err_body}"
                        ) from exc
                    raise LLMProviderError(
                        f"Gemini API HTTP {exc.code}: {err_body}"
                    ) from exc

                delay = _compute_backoff(
                    attempt=attempt,
                    base=self.base_backoff_seconds,
                    retry_after=exc.headers.get("Retry-After") if exc.headers else None,
                )
                self._sleep(delay)
            except (urllib.error.URLError, TimeoutError, json.JSONDecodeError) as exc:
                last_error = exc
                if attempt >= self.max_retries:
                    raise LLMProviderError(
                        f"Gemini API request failed after {attempt + 1} attempt(s): {exc}"
                    ) from exc
                delay = _compute_backoff(attempt=attempt, base=self.base_backoff_seconds)
                self._sleep(delay)

        raise LLMProviderError(f"Gemini API request failed: {last_error}")


def _read_http_error_body(exc: urllib.error.HTTPError) -> str:
    try:
        return exc.read().decode("utf-8", errors="replace").strip()
    except Exception:
        return str(exc.reason)


def _compute_backoff(attempt: int, base: float, retry_after: str | None = None) -> float:
    if retry_after:
        try:
            parsed = float(retry_after)
            if parsed > 0:
                return min(parsed, 60.0)
        except ValueError:
            pass
    jitter = random.uniform(0.0, 0.5)
    return min((base * (2**attempt)) + jitter, 60.0)


def _extract_gemini_text(response_json: dict[str, Any]) -> str:
    candidates = response_json.get("candidates")
    if not isinstance(candidates, list) or not candidates:
        prompt_feedback = response_json.get("promptFeedback")
        raise LLMProviderError(
            f"Gemini response returned no candidates (feedback={prompt_feedback!r})."
        )
    parts = candidates[0].get("content", {}).get("parts", [])
    texts = [part.get("text", "") for part in parts if isinstance(part, dict) and "text" in part]
    combined = "\n".join(t for t in texts if t).strip()
    if not combined:
        raise LLMProviderError("Gemini response candidate contained no text.")
    return combined


def create_provider(config: AgentConfig) -> LLMProvider:
    """Instantiate the configured LLM provider."""
    if config.llm_provider == "gemini":
        return GeminiProvider(
            api_key=config.gemini_api_key,
            model=config.gemini_model,
            max_retries=config.max_retries,
        )
    raise LLMProviderError(
        f"Unsupported LLM_PROVIDER {config.llm_provider!r}. "
        "Supported built-in provider: 'gemini'. Implement LLMProvider to plug in custom models."
    )


def build_generation_prompt(commit: CommitContext) -> str:
    """Construct the initial test generation prompt from a CommitContext."""
    sections = [
        f"Commit SHA: {commit.sha}",
        f"Commit Message:\n{commit.message}",
        f"Changed Testable Files: {', '.join(commit.testable_files)}",
        "",
        "=== UNIFIED DIFF ===",
        commit.unified_diff or "(empty diff)",
        "",
        "=== SURROUNDING FILE & FUNCTION CONTEXT ===",
    ]
    for changed in commit.changed_files:
        if not changed.is_testable:
            continue
        sections.append(f"--- File: {changed.path} (status={changed.status}) ---")
        sections.append(changed.context or "(no context extracted)")
        sections.append("")
    return "\n".join(sections).strip()


def build_repair_prompt(
    commit: CommitContext,
    previous: GeneratedTests,
    failure_output: str,
) -> str:
    """Construct a bounded 1-shot repair prompt using sandbox failure output."""
    clipped_failure = failure_output[-8000:] if len(failure_output) > 8000 else failure_output
    return "\n".join(
        [
            f"The generated pytest tests for commit {commit.short_sha} failed in the Docker sandbox.",
            "Fix the test code based on the error output below. Do NOT change the expected behavior of the target code unless the test itself had a wrong import, syntax error, fixture mistake, or invalid assumption.",
            "",
            f"Target Files: {', '.join(commit.testable_files)}",
            "",
            "=== PREVIOUS GENERATED TEST CODE ===",
            previous.test_code,
            "",
            "=== SANDBOX PYTEST OUTPUT ===",
            clipped_failure,
            "",
            "=== COMMIT DIFF REFERENCE ===",
            commit.unified_diff[:8000],
            "",
            "Return the corrected JSON object with keys: target_files, rationale, test_code.",
        ]
    )


def _is_shallow_test_suite(code: str, targets: list[str]) -> bool:
    """Return True if a Python-targeting test suite only checks file existence/text without importing target modules."""
    has_python_target = any(t.lower().endswith(".py") for t in targets)
    if not has_python_target:
        return False
    low = code.lower()
    has_shallow_markers = (".exists()" in low or ".is_file()" in low or "read_text(" in low)
    # Check for imports beyond stdlib/pytest
    stdlib_only = {"pytest", "pathlib", "os", "sys", "re", "json", "ast", "unittest", "typing"}
    imported_modules: set[str] = set()
    try:
        tree = ast.parse(code)
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    imported_modules.add(alias.name.split(".")[0])
            elif isinstance(node, ast.ImportFrom) and node.module:
                imported_modules.add(node.module.split(".")[0])
    except SyntaxError:
        return False
    app_imports = imported_modules - stdlib_only
    return has_shallow_markers and not app_imports


def parse_llm_response(
    raw_text: str,
    default_targets: list[str],
    short_sha: str,
) -> GeneratedTests:
    """Parse structured JSON or fenced Python output and validate Python syntax."""
    text = raw_text.strip()
    test_filename = f"test_delta_{short_sha}.py"

    parsed_obj = _try_parse_json_object(text)
    if parsed_obj is not None:
        raw_code = str(parsed_obj.get("test_code", "")).strip()
        code = _strip_python_fence(raw_code)
        targets_raw = parsed_obj.get("target_files")
        if isinstance(targets_raw, list) and targets_raw:
            targets = [str(item) for item in targets_raw]
        else:
            targets = list(default_targets)
        rationale = str(parsed_obj.get("rationale", "")).strip() or "Generated unit tests for commit diff."
    else:
        code = _extract_python_fallback(text)
        targets = list(default_targets)
        rationale = "Extracted Python test code from non-JSON model response."

    if not code:
        raise InvalidGeneratedCodeError(
            "LLM response contained empty test_code.",
            raw_code=raw_text[:4000],
        )

    try:
        ast.parse(code)
    except SyntaxError as exc:
        raise InvalidGeneratedCodeError(
            f"Generated test code has invalid Python syntax at line {exc.lineno}: {exc.msg}",
            raw_code=code,
        ) from exc

    if _is_shallow_test_suite(code, targets):
        raise InvalidGeneratedCodeError(
            "Generated tests only perform shallow file-existence or string-matching checks without importing or executing target behaviour.",
            raw_code=code,
        )

    return GeneratedTests(
        test_code=code.rstrip() + "\n",
        target_files=targets,
        rationale=rationale,
        test_filename=test_filename,
        raw_response=raw_text,
    )


def _try_parse_json_object(text: str) -> dict[str, Any] | None:
    candidates = [text]
    for match in _JSON_FENCE_RE.finditer(text):
        candidates.append(match.group(1).strip())

    # Also attempt slicing from first '{' to last '}' if prose surrounded JSON
    first_brace = text.find("{")
    last_brace = text.rfind("}")
    if first_brace != -1 and last_brace > first_brace:
        candidates.append(text[first_brace : last_brace + 1])

    for candidate in candidates:
        try:
            loaded = json.loads(candidate)
        except json.JSONDecodeError:
            continue
        if isinstance(loaded, dict) and "test_code" in loaded:
            return loaded
    return None


def _strip_python_fence(code: str) -> str:
    match = _PYTHON_FENCE_RE.search(code)
    if match:
        return match.group(1).strip()
    return code


def _extract_python_fallback(text: str) -> str:
    match = _PYTHON_FENCE_RE.search(text)
    if match:
        return match.group(1).strip()
    # Last resort: treat plain text as Python only if it looks like pytest code
    if "def test_" in text or "import " in text:
        return text.strip()
    return ""


class TestGenerator:
    """High-level test generation and single-step repair coordinator."""

    __test__ = False

    def __init__(self, provider: LLMProvider) -> None:
        self.provider = provider

    def generate_tests(self, commit: CommitContext) -> GeneratedTests:
        """Generate initial pytest suite for `commit`."""
        user_prompt = build_generation_prompt(commit)
        raw = self.provider.generate(SYSTEM_PROMPT, user_prompt)
        return parse_llm_response(raw, commit.testable_files, commit.short_sha)

    def repair_tests(
        self,
        commit: CommitContext,
        previous: GeneratedTests,
        failure_output: str,
    ) -> GeneratedTests:
        """Perform one bounded repair attempt using sandbox failure logs."""
        user_prompt = build_repair_prompt(commit, previous, failure_output)
        raw = self.provider.generate(SYSTEM_PROMPT, user_prompt)
        return parse_llm_response(raw, commit.testable_files, commit.short_sha)

    def suggest_source_patch(
        self,
        commit: CommitContext,
        failure_output: str,
    ) -> dict[str, str]:
        """Generate an AI root-cause diagnosis and unified diff patch for failing application code."""
        sys_prompt = (
            "You are Delta Test AI Bug-Fix Engineer. Analyze the commit code and real test failure traceback "
            "and return ONLY valid JSON: {\"root_cause\": \"...\", \"confidence\": \"high|medium|low\", \"patch\": \"unified diff string\"}."
        )
        files_ctx = "\n\n".join(
            f"### {cf.path}\n```\n{cf.context[:3000]}\n```"
            for cf in commit.changed_files
            if cf.is_testable and cf.context
        )
        user_prompt = (
            f"Commit {commit.short_sha}: {commit.message}\n\n"
            f"Failing Output:\n```\n{failure_output[:3500]}\n```\n\n"
            f"Source Files:\n{files_ctx or '(no source context)'}"
        )
        raw = self.provider.generate(sys_prompt, user_prompt).strip()
        parsed: dict[str, Any] | None = None
        for candidate in [raw, *(_JSON_FENCE_RE.findall(raw) or [])]:
            try:
                loaded = json.loads(candidate.strip())
            except json.JSONDecodeError:
                continue
            if isinstance(loaded, dict):
                parsed = loaded
                break
        if isinstance(parsed, dict):
            return {
                "root_cause": str(parsed.get("root_cause") or "Identified failing assertion."),
                "confidence": str(parsed.get("confidence") or "medium"),
                "patch": str(parsed.get("patch") or raw),
            }
        return {
            "root_cause": "Suggested source patch based on failure output.",
            "confidence": "medium",
            "patch": raw,
        }
