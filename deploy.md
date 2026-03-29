# Deploying IncidentGym (Hugging Face Spaces) and dev setup

This document focuses on **deployment**, **secrets**, and **development** concerns. For day-to-day usage and API details, see [README.md](README.md).

---

## 1. What you need before deploying

| Requirement | Notes |
|---------------|--------|
| **Hugging Face account** | [huggingface.co/join](https://huggingface.co/join) |
| **Git** | To push code to HF or GitHub-linked Spaces |
| **This repository** | Includes root `Dockerfile`, `openenv.yaml`, and README YAML front matter for a **Docker Space** |
| **Optional: Docker locally** | Only if you want to test the image before pushing (`docker build` / `docker run`) |

You do **not** need to provision GPUs for this environment: CPU is enough for the simulator.

---

## 2. What the Space runs (no LLM keys required)

The **Space container** only runs:

```text
uvicorn incidentgym.server.app:app --host 0.0.0.0 --port ${PORT:-7860}
```

It serves the OpenEnv HTTP API (`/health`, `/reset`, `/step`, `/state`, …).  
**The environment server does not call OpenAI or other LLM APIs** unless you add that yourself.

Therefore:

- **Do not** add `OPENAI_API_KEY`, `HF_TOKEN`, or `API_KEY` to the Space **unless** you deliberately run LLM code **inside** the Space (not the default for this project).
- **`inference.py`** runs **on your machine or in CI**: it needs API keys **there**, and it talks to the Space via **`ENV_URL`** only.

---

## 3. Repository artifacts used by Hugging Face

| File | Role |
|------|------|
| **`Dockerfile`** | Build image: `pip install -e .`, exposes `7860`, respects **`PORT`** |
| **`README.md` front matter** | `sdk: docker`, `app_port: 7860` — tells HF this is a Docker Space |
| **`openenv.yaml`** | OpenEnv metadata (`app: incidentgym.server.app:app`, `port: 7860`) |
| **`.dockerignore`** | Keeps `.venv`, `build`, caches out of the image |

Ensure you **never commit**:

- `.env` files with real secrets  
- API keys in source, YAML, or shell history you paste into the repo  

Use **HF Space “Secrets”** or **GitHub Actions secrets** for CI, not the git tree.

---

## 4. Deploy: create a Docker Space

### Option A — New Space from the UI

1. Open [Create a new Space](https://huggingface.co/new-space).
2. **Owner:** your user or org.  
3. **Space name:** e.g. `incidentgym`.  
4. **License:** match your repo (e.g. BSD-3-Clause if applicable).  
5. **SDK:** **Docker** (required — not “Gradio” or “Streamlit” as the primary SDK; your Dockerfile owns the process).  
6. **Hardware:** CPU basic tier is fine unless you changed the workload.  
7. **Visibility:** Public if hackathon / validators must reach the URL without auth.  
8. Create the Space — HF will show empty repo instructions.

### Option B — Push an existing Git repo

If the Space is empty:

```bash
# From your project root (with SSH or HTTPS remote HF gives you)
git remote add hf https://huggingface.co/spaces/<USER_OR_ORG>/<SPACE_NAME>
git push hf main
```

Or connect **GitHub** in the Space **Settings → Repository** and pick branch + Dockerfile path (root).

After the first push, HF **builds** from `Dockerfile`. Watch **Logs** until the build succeeds and the app shows **Running**.

---

## 5. Environment variables on Hugging Face

Configure under **Space → Settings → Variables and secrets** (names may vary slightly).

### Recommended for production API

| Name | Value | Purpose |
|------|--------|---------|
| *(none required)* | — | HTTP API works out of the box |

### Optional: Gradio UI on the Space

| Name | Value |
|------|--------|
| `ENABLE_WEB_INTERFACE` | `true` |

Redeploy or restart after changing variables. Then open the Space URL — `/` should redirect to `/web/`.

### Port

HF sets **`PORT`** automatically. The `Dockerfile` `CMD` already uses `${PORT:-7860}` — **do not hardcode a different port** in `CMD` unless you know the platform requirements.

---

## 6. Keys and secrets (where they belong)

| Secret | Used by | Put it on HF Space? |
|--------|---------|---------------------|
| **`OPENAI_API_KEY`** (or `API_KEY`) | `inference.py` / local LLM calls | **No** (unless you run inference on HF) |
| **`HF_TOKEN`** | Hugging Face Inference/Router clients, `huggingface-cli` | **No** for serving this env; **Yes** only if your custom code needs it on the Space |
| **Git push to HF** | Your laptop CI | [HF Access Token](https://huggingface.co/settings/tokens) with write access — store in **password manager** or **CI secrets**, not in repo |

### Local development

```bash
# Example: never commit this file; add .env to .gitignore if you use one
export OPENAI_API_KEY="sk-..."           # for inference.py only
export ENV_URL="http://127.0.0.1:7860"   # or your Space URL
```

For production inference against a deployed Space:

```bash
export ENV_URL="https://<USER>-<SPACE>.hf.space"
export OPENAI_API_KEY="..."
python inference.py
```

Rotate any key that was ever pasted into chat, logs, or a public issue.

---

## 7. After deploy — verify

From your laptop (with the project venv and `openenv` CLI installed):

```bash
openenv validate --url https://<USER>-<SPACE>.hf.space
```

Smoke test:

```bash
curl -s https://<USER>-<SPACE>.hf.space/health
curl -s -X POST https://<USER>-<SPACE>.hf.space/reset \
  -H "Content-Type: application/json" \
  -d '{"task_name":"easy_single_crash"}'
```

If validation fails: confirm HTTPS URL, Space **Running**, and build logs without `pip` errors.

---

## 8. Development vs production parity

| Topic | Local dev | HF Space |
|--------|-----------|----------|
| **Command** | `python -m uvicorn incidentgym.server.app:app --host 0.0.0.0 --port 7860` | Same app via Docker `CMD` |
| **Gradio** | `export ENABLE_WEB_INTERFACE=true` | Same env var in Space settings |
| **Port** | `7860` or `PORT` | HF sets `PORT` |
| **Tests** | `pytest tests/ -q` | Run locally; CI can use the same |

Building the Docker image locally before push:

```bash
docker build -t incidentgym .
docker run --rm -p 7860:7860 incidentgym
openenv validate --url http://127.0.0.1:7860
```

---

## 9. Troubleshooting (deployment)

| Problem | What to check |
|---------|----------------|
| Build fails | **Space → Logs**: missing files, `Dockerfile` path, `pip install -e .` errors |
| Wrong SDK | Space must be **Docker**, not a template that ignores your `Dockerfile` |
| 502 / sleeping | Cold start; open the Space URL in a browser and retry |
| Validator timeout | Region/network; ensure Space is public and URL is exact |
| Gradio 404 | Set `ENABLE_WEB_INTERFACE=true` and redeploy |

---

## 10. Checklist before sharing the Space URL

- [ ] Build succeeded and app is **Running**  
- [ ] `curl .../health` returns OK  
- [ ] `openenv validate --url https://...` passes  
- [ ] No secrets in git history for this push  
- [ ] `ENV_URL` for demos points to the **HTTPS** Space URL  

For application usage, HTTP details, and `inference.py` variables, see [README.md](README.md).
