---
title: IncidentGym
emoji: 🚨
colorFrom: red
colorTo: yellow
sdk: docker
app_port: 7860
tags:
  - openenv
  - reinforcement-learning
  - sre
  - devops
---

# IncidentGym

**IncidentGym** is an [OpenEnv](https://github.com/meta-pytorch/OpenEnv)-compatible simulation for **SRE-style incident response**: triage, inspect logs and metrics, mitigate (restart, scale, reroute, etc.), and resolve with a plausible root cause. The same process exposes a **FastAPI HTTP API** (for agents, `openenv validate`, and CI) and an optional **Gradio** browser UI for manual testing.

**Default port:** `7860` (aligned with Hugging Face Spaces and `openenv.yaml`).

---

## Table of contents

1. [What you get](#what-you-get)
2. [How it works](#how-it-works)
3. [Repository layout](#repository-layout)
4. [Requirements](#requirements)
5. [Installation](#installation)
6. [Run the server locally](#run-the-server-locally)
7. [Environment variables](#environment-variables)
8. [HTTP API](#http-api)
9. [Gradio Playground (`/web/`)](#gradio-playground-web)
10. [Example: `curl`](#example-curl)
11. [Actions and parameters](#actions-and-parameters)
12. [Tasks](#tasks)
13. [Docker](#docker)
14. [Deploy on Hugging Face Spaces](#deploy-on-hugging-face-spaces)
15. [Baseline agent (`inference.py`)](#baseline-agent-inferencepy)
16. [Validate, test, and pre-push](#validate-test-and-pre-push)
17. [Troubleshooting](#troubleshooting)
18. [License](#license)

---

## What you get

| Component | Purpose |
|-----------|---------|
| **`IncidentEnvironment`** | Loads scenarios from JSON under `incidentgym/data/tasks/`, applies actions, computes rewards and grading signals. |
| **OpenEnv HTTP server** | Endpoints such as `/health`, `/reset`, `/step`, `/state`, `/metadata`, `/schema` — compatible with OpenEnv clients and `openenv validate`. |
| **`inference.py`** | Optional **baseline** that calls the **HTTP** API (`ENV_URL`) and uses an **LLM** to choose actions; runs **outside** the server (your laptop or CI). |
| **`server/app.py`** | FastAPI entrypoint: shared environment instance across requests, optional Gradio, JSON `params` parsing for the Gradio text field. |

---

## How it works

1. **`POST /reset`** (optional body) starts an episode: loads a task by `task_name` (default `easy_single_crash`).
2. **`POST /step`** sends an **`IncidentAction`**: `action_type` + `params` (see [Actions](#actions-and-parameters)).
3. Each step returns an **observation** (alerts, services, logs, metrics, grader hints), **`reward`**, **`done`**, and step counters.
4. Agents or the baseline loop until `done` or a step limit.

The Gradio UI is **optional**; hackathon and tooling care about the **JSON API** contract.

---

## Repository layout

```
.
├── incidentgym/           # Python package: env, models, tasks, graders, baseline, data/tasks/*.json
├── server/app.py          # FastAPI app (import as incidentgym.server.app:app)
├── inference.py           # Baseline entrypoint → incidentgym.baseline.runner
├── pyproject.toml         # Package metadata and dependencies
├── uv.lock                # Lockfile (if you use uv)
├── openenv.yaml           # OpenEnv metadata (name, runtime, app path, port)
├── Dockerfile             # HF Spaces / local container
├── README.md              # This file (YAML front matter for HF Docker Space)
├── tests/                 # pytest
└── requirements.txt       # Optional pin file for non-uv workflows
```

---

## Requirements

- **Python** 3.10+ (Dockerfile uses 3.11)
- **Dependencies:** see `pyproject.toml` (`openenv-core`, FastAPI, Uvicorn, Pydantic, etc.)

---

## Installation

```bash
git clone <your-repo-url>
cd <repo>

python3 -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate

python -m pip install --upgrade pip
python -m pip install -e ".[dev]"  # editable install + pytest
```

Use **`python -m pip`** if the `pip` command is not on your PATH.

---

## Run the server locally

### API only (no browser UI)

```bash
python -m uvicorn incidentgym.server.app:app --host 0.0.0.0 --port 7860
```

- **`GET /`** returns JSON `{"status":"ok","name":"IncidentGym"}`.
- Use **`http://127.0.0.1:7860`** in clients and `openenv validate`.

### With Gradio dashboard

```bash
export ENABLE_WEB_INTERFACE=true
python -m uvicorn incidentgym.server.app:app --host 0.0.0.0 --port 7860
```

- **`GET /`** redirects to **`/web/`** (Playground).
- Prefer **`python -m uvicorn`** so you do not depend on a standalone `uvicorn` executable on PATH.

### Alternative entrypoint

After install, the console script **`server`** is available (see `pyproject.toml`):

```bash
server
```

It respects **`PORT`** (default `7860`).

---

## Environment variables

| Variable | Effect |
|----------|--------|
| **`ENABLE_WEB_INTERFACE`** | If `true` / `1` / `yes`, mounts Gradio at `/web/` and redirects `/` → `/web/`. |
| **`PORT`** | Listen port (default `7860`). Hugging Face Spaces sets this automatically. |

---

## HTTP API

OpenEnv uses Pydantic models for requests. Important details:

### `GET /health`

Liveness check for load balancers and scripts.

### `POST /reset`

Body is a **ResetRequest** (extra fields allowed). Pass **`task_name`** to select a scenario:

```json
{"task_name": "easy_single_crash"}
```

If omitted, the environment default is **`easy_single_crash`**.

Response includes **`observation`**, **`reward`**, **`done`**.

### `POST /step` — important: `action` wrapper

Body is a **StepRequest**. The action must be nested under **`action`**:

```json
{
  "action": {
    "action_type": "restart_service",
    "params": { "service": "auth-service" }
  }
}
```

Sending `action_type` and `params` at the **top level** will fail validation (`Field required` for `body.action`). This matches **`incidentgym/baseline/http_env.py`**, which posts `json={"action": action}`.

Optional: `timeout_s`, `request_id` (see OpenEnv `StepRequest`).

### `GET /state`

Returns serialized environment state (debugging / inspectors).

### Other OpenEnv routes

Typical OpenEnv apps also expose `/metadata`, `/schema`, docs under `/docs`, etc. Use the interactive OpenAPI UI at **`http://127.0.0.1:7860/docs`** while the server runs.

---

## Gradio Playground (`/web/`)

1. Open **`http://127.0.0.1:7860/`** (redirects to `/web/`).
2. Click **Reset** — starts an episode (default task **`easy_single_crash`**).
3. Choose **Action type** (e.g. `inspect_logs`, `restart_service`).
4. In **Params**, type **valid JSON** for the `params` dict only, e.g.:

   ```json
   {"service": "auth-service"}
   ```

5. Click **Step**. Inspect **Raw JSON response** for `observation`, `reward`, `done`.

**Notes:**

- The **left panel** shows generic OpenEnv/Python examples. That text is **not** pasted into Params — only JSON for `params`.
- Params are typed in a text box; this repo’s **`server/app.py`** parses JSON strings so validation succeeds.
- Example sequence (easy task): `inspect_logs` → `inspect_metrics` → `restart_service` (each with `{"service": "auth-service"}`), then `resolve_incident` with `{"root_cause": "service_crash", "resolution": "restart_service"}` (values from the task file).

---

## Example: `curl`

Set **`BASE`** once, then run commands one at a time (avoids shell parsing issues):

```bash
export BASE=http://127.0.0.1:7860

curl -s "${BASE}/health"

curl -s -X POST "${BASE}/reset" \
  -H "Content-Type: application/json" \
  -d '{"task_name":"easy_single_crash"}'

curl -s -X POST "${BASE}/step" \
  -H "Content-Type: application/json" \
  -d '{"action":{"action_type":"inspect_logs","params":{"service":"auth-service"}}}'

curl -s "${BASE}/state"
```

Use **ASCII** straight quotes in JSON, not “smart” quotes from word processors.

---

## Actions and parameters

`action_type` must be one of the literals in **`incidentgym.models.IncidentAction`**, including:

`inspect_service`, `inspect_logs`, `inspect_metrics`, `inspect_dependencies`, `restart_service`, `scale_service`, `rollback_service`, `reroute_traffic`, `flush_cache`, `enable_circuit_breaker`, `drain_connections`, `run_synthetic_probe`, `page_oncall`, `resolve_incident`.

| Situation | Example `params` |
|-----------|-------------------|
| Most service-scoped actions | `{"service": "auth-service"}` |
| `scale_service` | `{"service": "...", "replicas": 3}` |
| `rollback_service` | `{"service": "...", "version": "v1.2.3"}` |
| `resolve_incident` | `{"root_cause": "...", "resolution": "..."}` (see task JSON) |
| `page_oncall` | `{}` |
| `run_synthetic_probe` | `{"target": "..."}` |

---

## Tasks

Packaged JSON files (stems = `task_name`):

| `task_name` | File |
|-------------|------|
| `easy_single_crash` | `incidentgym/data/tasks/easy_single_crash.json` |
| `medium_db_overload` | `medium_db_overload.json` |
| `hard_cascading_failure` | `hard_cascading_failure.json` |

---

## Docker

```bash
docker build -t incidentgym .
docker run --rm -p 7860:7860 incidentgym
```

Gradio in Docker:

```bash
docker run --rm -e ENABLE_WEB_INTERFACE=true -p 7860:7860 incidentgym
```

The image runs **`uvicorn incidentgym.server.app:app`** on **`PORT`** (default `7860`).

---

## Deploy on Hugging Face Spaces

This repo targets a **Docker Space**: root **`Dockerfile`**, **`openenv.yaml`**, and this README’s **YAML front matter** (`sdk: docker`, `app_port: 7860`).

### Steps (summary)

1. Push code to GitHub or Hugging Face Git.
2. Create a Space → **SDK: Docker** → attach the repo.
3. Wait for **Build** to succeed; the Space sets **`PORT`** (usually `7860`).
4. Optional: **Settings → Variables** → `ENABLE_WEB_INTERFACE=true` for the Gradio UI.
5. **Do not** put LLM API keys on the Space unless you actually run **`inference.py`** there; the Space normally only **serves** the environment.

### Verify

```bash
openenv validate --url https://<user>-<repo>.hf.space
curl -s https://<user>-<repo>.hf.space/health
```

### Baseline against a deployed Space

```bash
export ENV_URL=https://<user>-<repo>.hf.space
export API_BASE_URL=https://api.openai.com/v1
export MODEL_NAME=gpt-4o-mini
export OPENAI_API_KEY=...   # never commit real keys
python inference.py
```

---

## Baseline agent (`inference.py`)

Runs **outside** the server: resets the remote env, loops **LLM → action → POST /step** until done or a cap.

### Required / important variables

| Variable | Meaning |
|----------|---------|
| **`MODEL_NAME`** | Chat model id (e.g. `gpt-4o-mini`). Placeholders like `your-model` are replaced with **`gpt-4o-mini`** when using `https://api.openai.com/v1` (stderr note). |
| **One of** `OPENAI_API_KEY`, **`HF_TOKEN`**, **`API_KEY`** | API authentication for the LLM. **Never commit keys.** |

### Defaults and optional

| Variable | Default / notes |
|----------|-----------------|
| **`API_BASE_URL`** | If unset, baseline config may use HF router-style defaults — see `incidentgym/baseline/config.py`. |
| **`ENV_URL`** | IncidentGym server URL (default `http://127.0.0.1:7860`). |
| **`MAX_STEPS_PER_TASK`** | Per-episode step cap (keep total runtime within organizer limits). |
| **`OPENAI_TIMEOUT`** | LLM HTTP timeout (seconds). |
| **`OPENAI_DEFAULT_MODEL` / `HF_DEFAULT_MODEL`** | Overrides when `MODEL_NAME` is a placeholder. |
| **`TEMPERATURE`**, **`MAX_TOKENS`** | Passed through where supported. |

### Example (local server + OpenAI)

```bash
export ENV_URL=http://127.0.0.1:7860
export API_BASE_URL=https://api.openai.com/v1
export MODEL_NAME=gpt-4o-mini
export OPENAI_API_KEY=...
python inference.py
```

---

## Validate, test, and pre-push

```bash
pytest tests/ -q
```

With the server running:

```bash
openenv validate --url http://127.0.0.1:7860
```

Use the **`openenv`** CLI from the same venv where you installed the project (`pip install -e ".[dev]"`).

### Git / GitHub

- `.gitignore` excludes `.venv/`, `build/`, `*.egg-info/`, `.pytest_cache/`, etc.
- Before pushing: tests pass; no secrets in the repo; optional `openenv validate` against your deployed URL.

### Server logs (Gradio)

- **`GET /manifest.json` 404** — harmless browser request.
- **Deprecation warnings** from Gradio/pandas/Python — noisy; not treated as test failures if `/health` and `/web/` work.

---

## Troubleshooting

| Symptom | What to do |
|---------|------------|
| `Field required` for `body.action` on `/step` | Wrap the action: `{"action":{...}}`. |
| `command not found: uvicorn` | Use `python -m uvicorn ...`. |
| Gradio Params validation error | Ensure Params are JSON like `{"service":"auth-service"}`; restart server after updating `server/app.py`. |
| zsh `parse error` pasting `curl` | Run `export BASE=...` alone; one `curl` per paste; check quotes. |
| HF build fails | Read Space **Logs**; confirm `Dockerfile` and `pip install` succeed. |
| Space cold / 502 | Open the Space URL once; wait for wake-up. |

---

## Configuration file (`openenv.yaml`)

```yaml
spec_version: 1
name: incidentgym
type: space
runtime: fastapi
app: incidentgym.server.app:app
port: 7860
```

Used by OpenEnv tooling to identify the app module and port.

---

## License

BSD-3-Clause.
