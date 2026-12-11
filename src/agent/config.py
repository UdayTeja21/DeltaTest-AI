"""Typed configuration loader for Delta Test AI."""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import dotenv_values, load_dotenv


class ConfigError(ValueError):
    """Raised when required configuration values are missing or invalid."""


def _parse_int(name: str, raw: str, minimum: int = 0) -> int:
    try:
        value = int(raw)
    except ValueError as exc:
        raise ConfigError(f"Environment variable {name} must be an integer, got {raw!r}.") from exc
    if value < minimum:
        raise ConfigError(f"Environment variable {name} must be >= {minimum}, got {value}.")
    return value


def _parse_float_str(name: str, raw: str, minimum: float = 0.1) -> str:
    try:
        value = float(raw)
    except ValueError as exc:
        raise ConfigError(f"Environment variable {name} must be numeric, got {raw!r}.") from exc
    if value < minimum:
        raise ConfigError(f"Environment variable {name} must be >= {minimum}, got {value}.")
    return raw.strip()


@dataclass(frozen=True, slots=True)
class AgentConfig:
    """Runtime configuration for Delta Test AI."""

    gemini_api_key: str
    gemini_model: str = "gemini-3.5-flash-lite"
    llm_provider: str = "gemini"
    target_repo_path: Path = Path(".")
    target_branch: str | None = None
    poll_interval_seconds: int = 10
    sandbox_image: str = "delta-test-sandbox:latest"
    sandbox_timeout_seconds: int = 60
    sandbox_memory: str = "512m"
    sandbox_cpus: str = "1.0"
    max_retries: int = 3
    max_repair_attempts: int = 1
    runs_dir: Path = Path("runs")
    state_file: Path = Path(".agent_state.json")
    rate_limit_per_minute: int = 120
    heavy_rate_limit_per_minute: int = 20
    dashboard_access_token: str = ""
    allowed_origins: tuple[str, ...] = ()
    trust_proxy_headers: bool = True
    cf_access_required: bool = False
    turnstile_site_key: str = ""
    turnstile_secret_key: str = ""
    github_webhook_secret: str = ""

    @property
    def generated_tests_dir(self) -> Path:
        """Directory where generated pytest files are persisted."""
        return self.runs_dir / "generated_tests"

    @classmethod
    def from_env(
        cls,
        env_file: Path | str | None = None,
        *,
        require_api_key: bool = True,
    ) -> AgentConfig:
        """Load configuration from environment variables and an optional .env file."""
        if env_file is not None:
            file_values = {
                k: v for k, v in dotenv_values(dotenv_path=Path(env_file)).items() if v is not None
            }
            env_map: dict[str, str] = {**os.environ, **file_values}
        else:
            load_dotenv(override=False)
            env_map = dict(os.environ)

        def get_env(key: str, default: str = "") -> str:
            return env_map.get(key, default)

        api_key = get_env("GEMINI_API_KEY", "").strip()
        model = get_env("GEMINI_MODEL", "gemini-3.5-flash-lite").strip() or "gemini-3.5-flash-lite"
        provider = get_env("LLM_PROVIDER", "gemini").strip().lower() or "gemini"
        repo_path = Path(get_env("TARGET_REPO_PATH", ".").strip() or ".").expanduser().resolve()
        raw_branch = get_env("TARGET_BRANCH", "").strip()
        branch = raw_branch if raw_branch else None

        poll_interval = _parse_int(
            "POLL_INTERVAL_SECONDS",
            get_env("POLL_INTERVAL_SECONDS", "10").strip() or "10",
            minimum=1,
        )
        sandbox_image = (
            get_env("SANDBOX_IMAGE", "delta-test-sandbox:latest").strip()
            or "delta-test-sandbox:latest"
        )
        sandbox_timeout = _parse_int(
            "SANDBOX_TIMEOUT_SECONDS",
            get_env("SANDBOX_TIMEOUT_SECONDS", "60").strip() or "60",
            minimum=5,
        )
        sandbox_memory = get_env("SANDBOX_MEMORY", "512m").strip() or "512m"
        sandbox_cpus = _parse_float_str(
            "SANDBOX_CPUS",
            get_env("SANDBOX_CPUS", "1.0").strip() or "1.0",
            minimum=0.1,
        )
        max_retries = _parse_int(
            "MAX_RETRIES",
            get_env("MAX_RETRIES", "3").strip() or "3",
            minimum=0,
        )
        raw_repairs = _parse_int(
            "MAX_REPAIR_ATTEMPTS",
            get_env("MAX_REPAIR_ATTEMPTS", "1").strip() or "1",
            minimum=0,
        )
        # Safety bound: never allow more than 1 self-correction attempt.
        max_repair_attempts = min(raw_repairs, 1)

        runs_dir = Path(get_env("RUNS_DIR", "runs").strip() or "runs").expanduser()
        state_file = Path(
            get_env("STATE_FILE", ".agent_state.json").strip() or ".agent_state.json"
        ).expanduser()

        rate_limit_per_minute = _parse_int(
            "RATE_LIMIT_PER_MINUTE",
            get_env("RATE_LIMIT_PER_MINUTE", "120").strip() or "120",
            minimum=1,
        )
        heavy_rate_limit_per_minute = _parse_int(
            "HEAVY_RATE_LIMIT_PER_MINUTE",
            get_env("HEAVY_RATE_LIMIT_PER_MINUTE", "20").strip() or "20",
            minimum=1,
        )
        dashboard_access_token = get_env("DASHBOARD_ACCESS_TOKEN", "").strip()
        raw_origins = get_env("ALLOWED_ORIGINS", "").strip()
        allowed_origins = tuple(o.strip() for o in raw_origins.split(",") if o.strip())
        trust_proxy_headers = get_env("TRUST_PROXY_HEADERS", "true").strip().lower() not in {"0", "false", "no"}
        cf_access_required = get_env("CF_ACCESS_REQUIRED", "false").strip().lower() in {"1", "true", "yes"}
        turnstile_site_key = get_env("TURNSTILE_SITE_KEY", "").strip()
        turnstile_secret_key = get_env("TURNSTILE_SECRET_KEY", "").strip()
        github_webhook_secret = get_env("GITHUB_WEBHOOK_SECRET", "").strip()

        config = cls(
            gemini_api_key=api_key,
            gemini_model=model,
            llm_provider=provider,
            target_repo_path=repo_path,
            target_branch=branch,
            poll_interval_seconds=poll_interval,
            sandbox_image=sandbox_image,
            sandbox_timeout_seconds=sandbox_timeout,
            sandbox_memory=sandbox_memory,
            sandbox_cpus=sandbox_cpus,
            max_retries=max_retries,
            max_repair_attempts=max_repair_attempts,
            runs_dir=runs_dir,
            state_file=state_file,
            rate_limit_per_minute=rate_limit_per_minute,
            heavy_rate_limit_per_minute=heavy_rate_limit_per_minute,
            dashboard_access_token=dashboard_access_token,
            allowed_origins=allowed_origins,
            trust_proxy_headers=trust_proxy_headers,
            cf_access_required=cf_access_required,
            turnstile_site_key=turnstile_site_key,
            turnstile_secret_key=turnstile_secret_key,
            github_webhook_secret=github_webhook_secret,
        )
        config.validate(require_api_key=require_api_key)
        return config

    def validate(self, *, require_api_key: bool = True) -> None:
        """Validate essential configuration invariants."""
        if require_api_key and self.llm_provider == "gemini":
            if not self.gemini_api_key or self.gemini_api_key == "your_gemini_api_key_here":
                raise ConfigError(
                    "GEMINI_API_KEY is missing or still set to the placeholder value. "
                    "Set a valid Google AI Studio key in .env or environment variables."
                )
        if not self.sandbox_image:
            raise ConfigError("SANDBOX_IMAGE must not be empty.")
