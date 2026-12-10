"""Unit tests for LLM test generation, HTTP 429 retry/backoff, and output parsing."""

from __future__ import annotations

import io
import json
import urllib.error
from email.message import Message

import pytest

from agent.git_watcher import ChangedFile, CommitContext
from agent.test_generator import (
    GeminiProvider,
    InvalidGeneratedCodeError,
    RateLimitError,
    TestGenerator,
    parse_llm_response,
)


class _FakeHTTPResponse:
    def __init__(self, payload: dict[str, object]) -> None:
        self._data = json.dumps(payload).encode("utf-8")

    def read(self) -> bytes:
        return self._data

    def __enter__(self) -> _FakeHTTPResponse:
        return self

    def __exit__(self, exc_type: object, exc: object, tb: object) -> None:
        return None


def _sample_commit() -> CommitContext:
    return CommitContext(
        sha="1234567890abcdef1234567890abcdef12345678",
        short_sha="1234567",
        message="feat: add clamp helper",
        author="Dev",
        timestamp="2026-12-09T10:00:00Z",
        branch="main",
        changed_files=[
            ChangedFile(
                path="utils.py",
                status="M",
                diff="@@ -1,1 +1,3 @@\n+def clamp(v, lo, hi):\n+    return max(lo, min(hi, v))\n",
                context="def clamp(v, lo, hi):\n    return max(lo, min(hi, v))\n",
                is_testable=True,
            )
        ],
        unified_diff="@@ -1,1 +1,3 @@\n+def clamp(v, lo, hi):\n+    return max(lo, min(hi, v))\n",
        testable_files=["utils.py"],
        is_testable=True,
    )


def test_parse_llm_response_handles_markdown_fenced_json() -> None:
    raw = """Here is the result:
```json
{
  "target_files": ["utils.py"],
  "rationale": "Tests clamping bounds.",
  "test_code": "def test_clamp():\\n    assert 1 == 1\\n"
}
```
"""
    parsed = parse_llm_response(raw, ["utils.py"], "1234567")
    assert parsed.target_files == ["utils.py"]
    assert parsed.rationale == "Tests clamping bounds."
    assert "def test_clamp():" in parsed.test_code
    assert parsed.test_filename == "test_delta_1234567.py"


def test_parse_llm_response_falls_back_to_python_fence() -> None:
    raw = """```python
def test_example():
    assert sum([1, 2]) == 3
```"""
    parsed = parse_llm_response(raw, ["utils.py"], "abc1234")
    assert "def test_example():" in parsed.test_code
    assert parsed.target_files == ["utils.py"]


def test_parse_llm_response_rejects_invalid_python_syntax() -> None:
    raw = json.dumps(
        {
            "target_files": ["utils.py"],
            "rationale": "broken",
            "test_code": "def test_broken(:\n    pass\n",
        }
    )
    with pytest.raises(InvalidGeneratedCodeError, match="invalid Python syntax"):
        parse_llm_response(raw, ["utils.py"], "1234567")


def test_gemini_provider_retries_on_429_and_succeeds() -> None:
    attempts = 0
    sleeps: list[float] = []

    def fake_urlopen(req: object, timeout: float = 60.0) -> _FakeHTTPResponse:
        nonlocal attempts
        attempts += 1
        if attempts == 1:
            hdrs = Message()
            hdrs["Retry-After"] = "1"
            raise urllib.error.HTTPError(
                url="https://example.test",
                code=429,
                msg="Too Many Requests",
                hdrs=hdrs,
                fp=io.BytesIO(b'{"error": "rate limit"}'),
            )
        return _FakeHTTPResponse(
            {
                "candidates": [
                    {
                        "content": {
                            "parts": [
                                {
                                    "text": json.dumps(
                                        {
                                            "target_files": ["utils.py"],
                                            "rationale": "ok",
                                            "test_code": "def test_ok():\n    assert True\n",
                                        }
                                    )
                                }
                            ]
                        }
                    }
                ]
            }
        )

    provider = GeminiProvider(
        api_key="test-key",
        max_retries=2,
        sleep_fn=sleeps.append,
        urlopen_fn=fake_urlopen,
    )
    gen = TestGenerator(provider)
    result = gen.generate_tests(_sample_commit())

    assert attempts == 2
    assert sleeps == [1.0]
    assert "def test_ok():" in result.test_code


def test_gemini_provider_raises_rate_limit_error_when_exhausted() -> None:
    def always_429(req: object, timeout: float = 60.0) -> _FakeHTTPResponse:
        raise urllib.error.HTTPError(
            url="https://example.test",
            code=429,
            msg="Too Many Requests",
            hdrs=Message(),
            fp=io.BytesIO(b"rate limited"),
        )

    provider = GeminiProvider(
        api_key="test-key",
        max_retries=1,
        base_backoff_seconds=0.01,
        sleep_fn=lambda _: None,
        urlopen_fn=always_429,
    )
    with pytest.raises(RateLimitError, match="HTTP 429"):
        provider.generate("sys", "user")
