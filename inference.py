"""
IncidentGym baseline inference (hackathon entrypoint).

MANDATORY environment variables
-----------------------------
  MODEL_NAME       Model id for OpenAI Chat Completions (e.g. gpt-4o-mini).
                   If you still use the tutorial placeholder ``your-model``, or leave
                   MODEL_NAME unset while using ``https://api.openai.com/v1``, the
                   baseline substitutes ``gpt-4o-mini`` and prints a note on stderr.
                   Override with OPENAI_DEFAULT_MODEL / HF_DEFAULT_MODEL.

  One API key (first match wins):
    OPENAI_API_KEY   e.g. direct OpenAI
    HF_TOKEN         Hugging Face token (typical for router.huggingface.co)
    API_KEY          Generic alias

  API_BASE_URL     OpenAI-compatible base URL. If unset, defaults to:
                   https://router.huggingface.co/v1

Optional
--------
  ENV_URL              IncidentGym HTTP server (default http://127.0.0.1:7860)
  MAX_STEPS_PER_TASK   Per-episode step cap (default 14; keep total run under ~20 min)
  TEMPERATURE, MAX_TOKENS
  OPENAI_TIMEOUT       HTTP timeout for LLM requests in seconds (default 120)
  OPENAI_DEFAULT_MODEL When MODEL_NAME is a placeholder, use this instead (any API)
  HF_DEFAULT_MODEL     Same, preferred when using a Hugging Face router base URL

LLM calls use the OpenAI Python client only, with the same structured message layout as
the official BrowserGym sample (system/user content as list of {type,text} parts).

The environment is contacted over HTTP (/reset, /step), not in-process.
"""

from __future__ import annotations

from incidentgym.baseline.runner import main


if __name__ == "__main__":
    main()
