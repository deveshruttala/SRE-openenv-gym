"""Environment variables for baseline inference (hackathon-compatible)."""

from __future__ import annotations

import os
import sys
from dataclasses import dataclass

# Tutorial placeholders that are not valid model ids (OpenAI returns 404).
_PLACEHOLDER_MODELS = frozenset(
    {
        "your-model",
        "placeholder",
        "changeme",
        "model-name",
        "put-model-here",
        "example",
        "<model>",
    }
)


@dataclass(frozen=True)
class BaselineConfig:
    """Configuration read from the process environment."""

    api_base_url: str
    model_name: str
    api_key: str
    env_url: str
    max_steps_per_task: int
    temperature: float
    max_tokens: int
    request_timeout_s: float


def load_config() -> BaselineConfig:
    """
    Load config.

    Hackathon variables (all respected):
      API_BASE_URL — OpenAI-compatible HTTP base (e.g. OpenAI or HF router).
      MODEL_NAME — model id for chat.completions.
      HF_TOKEN — often used as API key when calling router.huggingface.co.
      OPENAI_API_KEY — alternative API key name (OpenAI direct).
      API_KEY — another alias for the key.

    Optional:
      ENV_URL — IncidentGym server (default http://127.0.0.1:7860).
      MAX_STEPS_PER_TASK — cap per episode (default 14, keeps total runtime < 20 min).
    """
    api_base = (
        os.getenv("API_BASE_URL", "").strip()
        or "https://router.huggingface.co/v1"
    )
    model = os.getenv("MODEL_NAME", "").strip()
    key = (
        os.getenv("OPENAI_API_KEY", "").strip()
        or os.getenv("HF_TOKEN", "").strip()
        or os.getenv("API_KEY", "").strip()
    )
    env_url = os.getenv("ENV_URL", "http://127.0.0.1:7860").strip().rstrip("/")
    max_steps = int(os.getenv("MAX_STEPS_PER_TASK", "14"))
    temperature = float(os.getenv("TEMPERATURE", "0.0"))
    max_tokens = int(os.getenv("MAX_TOKENS", "500"))
    timeout_s = float(os.getenv("OPENAI_TIMEOUT", "120"))

    resolved_model, _ = resolve_model_name(model, api_base)

    return BaselineConfig(
        api_base_url=api_base,
        model_name=resolved_model,
        api_key=key,
        env_url=env_url,
        max_steps_per_task=max(1, min(max_steps, 48)),
        temperature=temperature,
        max_tokens=max_tokens,
        request_timeout_s=max(10.0, min(timeout_s, 600.0)),
    )


def resolve_model_name(raw: str, api_base: str) -> tuple[str, bool]:
    """
    Replace tutorial placeholders like ``your-model`` with a real default.

    Returns (model_name, was_substituted).
    """
    name = raw.strip()
    is_placeholder = (
        not name
        or name.lower() in _PLACEHOLDER_MODELS
        or _looks_like_placeholder(name)
    )
    if not is_placeholder:
        return name, False

    override = (
        os.getenv("OPENAI_DEFAULT_MODEL", "").strip()
        or os.getenv("HF_DEFAULT_MODEL", "").strip()
    )
    if override:
        print(
            f"Note: MODEL_NAME was missing or a placeholder; using OPENAI_DEFAULT_MODEL/HF_DEFAULT_MODEL={override!r}.",
            file=sys.stderr,
        )
        return override, True

    base_l = api_base.lower()
    if "api.openai.com" in base_l or base_l.rstrip("/").endswith("openai.com/v1"):
        print(
            "Note: MODEL_NAME was missing or set to a placeholder (e.g. your-model); "
            "using gpt-4o-mini. Export MODEL_NAME to pick another OpenAI model.",
            file=sys.stderr,
        )
        return "gpt-4o-mini", True

    raise ValueError(
        "MODEL_NAME is missing or still a placeholder (e.g. 'your-model'). "
        "Set MODEL_NAME to a real model id for your API_BASE_URL, "
        "or set OPENAI_DEFAULT_MODEL / HF_DEFAULT_MODEL."
    )


def _looks_like_placeholder(name: str) -> bool:
    n = name.lower()
    return n.startswith("your-") or n.endswith("-model") and "your" in n


def validate_config(cfg: BaselineConfig) -> None:
    """Raise ValueError with a clear message if required fields are missing."""
    missing: list[str] = []
    if not cfg.model_name:
        missing.append("MODEL_NAME")
    if not cfg.api_key:
        missing.append("OPENAI_API_KEY or HF_TOKEN or API_KEY")
    if missing:
        raise ValueError(
            "Missing required environment variable(s): "
            + ", ".join(missing)
            + ". See inference.py docstring."
        )
