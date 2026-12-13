# Delta Test AI

**Delta Test AI** is an autonomous **Git-Commit AI Unit Testing, Coverage & Security Verification Platform** written in Python. It connects to **local Git repositories, remote GitHub URLs, or uploaded folder/ZIP snapshots**, analyzes real commit diffs and AST context, detects and installs dependencies in an isolated environment, generates behavioral unit tests via Google Gemini, executes them in a hardened Docker sandbox (with isolated temp fallback), measures line-by-line code coverage, performs categorized self-repair, and exports dynamic **PDF, Word (`.docx`), and SARIF v2.1.0** reports.

- **Live Deployment (Render)**: https://deltatest-ai.onrender.com
- **Custom Subdomain (`is-a.dev`)**: `https://deltatest-ai.is-a.dev` *(pending [is-a-dev/register#65312](https://github.com/is-a-dev/register/pull/65312))*

---

## Key Capabilities

- **Multi-Source Repository Ingestion**: Connect a local Git repo, clone & scan any public/private GitHub HTTPS URL (`repo_sources.py`), or upload a local folder / `.zip` archive with Zip-Slip protection.
- **11-Stage Execution Lifecycle & Accurate Counting**: Separates `tests_generated`, `tests_collected`, `tests_executed`, and `collection_errors` (`PASSED`, `FAILED`, `BLOCKED`, `TIMED_OUT`, `INFRA_ERROR`) and classifies failure causes accurately.
- **Dependency Isolation & Framework Detection**: Inspects `requirements.txt`, `pyproject.toml`, `uv.lock`, `poetry.lock`, and `package.json` (`dependency_manager.py`), caches isolated `--prefer-binary` installs, and detects `pytest` / `vitest` / `jest` / `node:test`.
- **Line-by-Line Coverage & Run Comparison**: Measures real line/module coverage with `coverage.py` (`Coverage Map` tab), compares any two historical runs (`GET /api/compare`), and generates AI Bug-Fix unified diff patches (`POST /api/runs/<id>/suggest-fix`).
- **Dynamic Reports & CI Integration**: Export multi-page **PDF**, **DOCX**, and **SARIF v2.1.0** reports (`report_exporter.py`), configure per-repo `.deltatest.yml` profiles (`project_profile.py`), and trigger runs via HMAC-SHA256 GitHub webhooks (`POST /api/webhooks/github`).
- **Integrated Security & Cloudflare Support**: Per-request cryptographic nonce CSP (`'unsafe-eval'` disabled), same-origin CSRF guard, sliding-window rate limiting, SSRF HTTPS/IP guard, JSON prototype-pollution/XSS WAF, static commit secret/sink scanning, and Cloudflare proxy/Zero Trust Access/Turnstile support (`security.py`).

---

## Architecture Overview

```mermaid
flowchart LR
    W["[WATCH] Git Watcher (.agent_state.json)"] --> D["[DIFF] Extract Diff + AST Context"]
    D -->|Non-code / Test-only| S["[RESULT] Skipped Report (JSON)"]
    D -->|Testable Python changes| G["[GEN] LLM Test Generator (Gemini Free Tier)"]
    G --> B["[SANDBOX] Docker Runner (--network none, CPU/RAM limits)"]
    B -->|Passed| R["[RESULT] Passed Report (JSON)"]
    B -->|Failed & Repair <= 1| F["[GEN] 1-Shot Bounded Repair"]
    F --> B2["[SANDBOX] Docker Re-run"]
    B2 --> R2["[RESULT] Passed/Failed Report (JSON)"]
```

### Project Layout

```text
DeltaTest AI/
├── .env.example              # Environment variable template
├── .gitignore
├── Dockerfile                # Production cloud container (Render / Railway)
├── Dockerfile.sandbox        # Lightweight non-root pytest sandbox image
├── railway.toml              # Railway deployment configuration
├── render.yaml               # Render Blueprint deployment configuration
├── deploy/
│   ├── docker-compose.yml    # App + Cloudflare Tunnel (cloudflared) stack
│   └── cloudflared-config.example.yml
├── pyproject.toml            # Package metadata & delta-test CLI entrypoint
├── requirements.txt          # Minimal Python dependencies
├── README.md
├── src/
│   └── agent/
│       ├── __init__.py
│       ├── config.py             # Typed dataclass config loader (.env)
│       ├── dependency_manager.py # Manifest detection & cached isolated pip install
│       ├── git_watcher.py        # Commit polling, diff & AST context extraction
│       ├── orchestrator.py       # 11-stage pipeline, repair ledger & reports
│       ├── project_profile.py    # .deltatest.yml/.json profiles & PR/alert hooks
│       ├── repo_sources.py       # GitHub URL cloning, branch scan & ZIP upload
│       ├── report_exporter.py    # Pure stdlib PDF, DOCX & SARIF v2.1.0 exporters
│       ├── sandbox_runner.py     # Docker isolation + local temp coverage sandbox
│       ├── security.py           # Nonce CSP, WAF, SSRF/CSRF, rate limit & Cloudflare
│       ├── test_generator.py     # Gemini LLM provider, shallow gate & bug-fix patch
│       ├── ui_server.py          # ThreadingHTTPServer REST API & static server
│       ├── ui_template.py        # Responsive Dark/Light SPA dashboard
│       └── cli.py                # CLI: watch, run-commit, build-sandbox, ui
└── tests/                        # 45 automated unit & integration tests
```

---

## Prerequisites

- **Python 3.11+**
- **Git** installed and on `PATH`
- **Docker** (Docker Desktop on Windows/macOS, or Docker Engine on Linux) running locally
- **Google AI Studio API Key** (free tier, no billing required): create one at Google AI Studio and set `GEMINI_API_KEY`

---

## Setup Instructions

### 1. Create and activate a virtual environment

**Windows (PowerShell):**
```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -e ".[dev]"
```

**macOS / Linux (bash/zsh):**
```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"
```

### 2. Configure `.env`

Copy `.env.example` to `.env` and set your `GEMINI_API_KEY` and `TARGET_REPO_PATH`:

**Windows (PowerShell):**
```powershell
Copy-Item .env.example .env
```

**macOS / Linux:**
```bash
cp .env.example .env
```

Edit `.env`:
```env
GEMINI_API_KEY=your_actual_google_ai_studio_key
GEMINI_MODEL=gemini-3.5-flash-lite
TARGET_REPO_PATH=/path/to/your/local/python/repo
POLL_INTERVAL_SECONDS=10
SANDBOX_IMAGE=delta-test-sandbox:latest
MAX_RETRIES=3
MAX_REPAIR_ATTEMPTS=1
```

### 3. Build the Docker Sandbox Image

Make sure Docker is running, then build `delta-test-sandbox:latest`:

```powershell
docker build -f Dockerfile.sandbox -t delta-test-sandbox:latest .
```
*(Or via the CLI: `delta-test build-sandbox` — and if your target repo needs third-party packages in the offline `--network none` sandbox, pass `--requirements path\to\requirements.txt`, e.g., `delta-test build-sandbox --requirements ..\my-repo\requirements.txt`.)*

---

## Usage

### Run on a specific commit (deterministic mode / demos)

```powershell
delta-test run-commit HEAD --repo "C:\path\to\your-python-repo"
```

Or target a specific commit SHA:
```powershell
delta-test run-commit a1b2c3d
```

Optional flags:
- `--repo <path>` — override `TARGET_REPO_PATH`
- `--no-repair` — disable the bounded 1-attempt self-correction loop
- `--env-file <path>` — load a custom `.env` file

### Continuous Watch Mode

Monitor `TARGET_REPO_PATH` continuously for new commits:
```powershell
delta-test watch --repo "C:\path\to\your-python-repo"
```

Useful `watch` flags:
- `--include-head` — if `.agent_state.json` does not exist yet, evaluate current `HEAD` immediately before polling for future commits
- `--once` — run one poll cycle and exit
- `--interval <seconds>` — override `POLL_INTERVAL_SECONDS`
- `--branch <name>` — watch a specific branch instead of current `HEAD`

*(If `delta-test` is not on your `PATH`, you can always invoke `python -m agent.cli ...`.)*

### Local Web Dashboard

Launch the local web dashboard to inspect run history, view generated `pytest` code and sandbox logs, and trigger commit runs from your browser:

```powershell
delta-test ui
```

Opens `http://127.0.0.1:8765` automatically (pass `--no-open` to skip opening a browser tab, or `--port <port>` to use a custom port).

---

## Sample Commit Demo

To test end-to-end on a tiny local Python repo:

```powershell
# 1. Create a temporary sample repository
mkdir demo_repo
cd demo_repo
git init
@"
def calculate_discount(price: float, percent: float) -> float:
    if price < 0:
        raise ValueError("price must be non-negative")
    if not 0 <= percent <= 100:
        raise ValueError("percent must be between 0 and 100")
    return round(price * (1 - percent / 100), 2)
"@ | Set-Content pricing.py
git add pricing.py
git commit -m "feat: add calculate_discount helper"

# 2. Run Delta Test AI against that commit (from the DeltaTest AI directory)
cd ..
delta-test run-commit HEAD --repo .\demo_repo
```

You will see staged progress output:
```text
[DIFF] Inspecting commit HEAD in ...\demo_repo...
[DIFF] Found 1 testable file(s): pricing.py
[GEN] Generating pytest unit tests using gemini (gemini-3.5-flash-lite)...
[GEN] Wrote generated test suite to runs\generated_tests\test_delta_<sha>.py
[SANDBOX] Running test_delta_<sha>.py in Docker (delta-test-sandbox:latest, --network none, mem=512m, cpus=1.0)...
[RESULT] Commit=<sha> | Status=PASSED | Attempts=1 | Repair=False | Duration=4.12s
[RESULT] Generated test: runs\generated_tests\test_delta_<sha>.py
[RESULT] Run report: runs\run_<timestamp>_<sha>.json
```

---

## Security & Pluggable Design

- **Zero host execution:** Generated tests are never imported or executed on the host. `SandboxRunner` exports only tracked commit files via `git archive` (excluding `.git` and untracked `.env` files), copies them into a fresh container, and executes `pytest` with:
  - `--network none`
  - `--memory 512m` and `--cpus 1.0` (configurable)
  - `--pids-limit 128`
  - `--security-opt no-new-privileges`
  - Non-root `sandbox` user inside `Dockerfile.sandbox`
  - Strict wall-clock timeout with forced container kill & cleanup
- **Bounded self-correction:** `MAX_REPAIR_ATTEMPTS` is hard-capped at `1` in `AgentConfig`, preventing infinite retry loops.
- **Pluggable LLM backend:** Implement the `LLMProvider` protocol (`generate(system_prompt: str, user_prompt: str) -> str`) in `src/agent/test_generator.py` and register it in `create_provider()` to swap in Ollama, vLLM, or any local/open model.

---

---

## Live Deployment & Links

| Resource | Link / Reference |
| :--- | :--- |
| **Live Web Dashboard (Render)** | https://deltatest-ai.onrender.com |
| **Health Check Endpoint** | https://deltatest-ai.onrender.com/api/health |
| **Custom Subdomain (`is-a.dev`)** | `https://deltatest-ai.is-a.dev` ([is-a-dev/register#65312](https://github.com/is-a-dev/register/pull/65312)) |
| **24/7 Keep-Alive Monitor (UptimeRobot)** | https://dashboard.uptimerobot.com/monitors/804996699 |
| **Source Repository (`prod1`)** | https://github.com/UdayTeja21/DeltaTest-AI/tree/prod1 |
| **Cloud Configs** | `Dockerfile`, `render.yaml`, `railway.toml`, `deploy/docker-compose.yml` |

### Self-Hosted Docker + Cloudflare Tunnel

```powershell
docker compose -f deploy/docker-compose.yml --profile cloudflare up -d
```

---

## Running the Agent's Own Test Suite

```powershell
pytest -v
```
