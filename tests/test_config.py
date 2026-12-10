"""Unit tests for configuration loading and validation."""

from __future__ import annotations

from pathlib import Path

import pytest

from agent.config import AgentConfig, ConfigError


def test_config_loads_from_env_file(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    for key in [
        "GEMINI_API_KEY",
        "GEMINI_MODEL",
        "TARGET_REPO_PATH",
        "POLL_INTERVAL_SECONDS",
        "SANDBOX_IMAGE",
        "MAX_RETRIES",
        "MAX_REPAIR_ATTEMPTS",
    ]:
        monkeypatch.delenv(key, raising=False)

    env_file = tmp_path / ".env"
    env_file.write_text(
        "\n".join(
            [
                "GEMINI_API_KEY=test-key-123",
                "GEMINI_MODEL=gemini-3.8-flash",
                f"TARGET_REPO_PATH={tmp_path}",
                "POLL_INTERVAL_SECONDS=15",
                "SANDBOX_IMAGE=custom-sandbox:v1",
                "MAX_RETRIES=5",
                "MAX_REPAIR_ATTEMPTS=99",
            ]
        ),
        encoding="utf-8",
    )

    cfg = AgentConfig.from_env(env_file)
    assert cfg.gemini_api_key == "test-key-123"
    assert cfg.gemini_model == "gemini-3.8-flash"
    assert cfg.target_repo_path == tmp_path.resolve()
    assert cfg.poll_interval_seconds == 15
    assert cfg.sandbox_image == "custom-sandbox:v1"
    assert cfg.max_retries == 5
    # Hard safety cap: bounded repair never exceeds 1
    assert cfg.max_repair_attempts == 1


def test_config_rejects_missing_or_placeholder_api_key(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("GEMINI_API_KEY", "your_gemini_api_key_here")
    with pytest.raises(ConfigError, match="GEMINI_API_KEY"):
        AgentConfig.from_env(tmp_path / "nonexistent.env", require_api_key=True)


def test_config_allows_missing_api_key_when_not_required(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    cfg = AgentConfig.from_env(tmp_path / "nonexistent.env", require_api_key=False)
    assert cfg.gemini_api_key == ""


def test_config_rejects_invalid_integer(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("GEMINI_API_KEY", "valid-key")
    monkeypatch.setenv("POLL_INTERVAL_SECONDS", "not-an-int")
    with pytest.raises(ConfigError, match="POLL_INTERVAL_SECONDS"):
        AgentConfig.from_env(tmp_path / "nonexistent.env")
