"""OpenAI Chat Completions agent — same message layout as the hackathon BrowserGym sample."""

from __future__ import annotations

import json
import re
import sys
from typing import Any

from openai import OpenAI

from incidentgym.baseline.config import BaselineConfig
from incidentgym.baseline.prompts import fallback_action_for_observation, SYSTEM_PROMPT


def _extract_json_object(text: str) -> dict[str, Any] | None:
    text = text.strip()
    if not text:
        return None
    try:
        out = json.loads(text)
        return out if isinstance(out, dict) else None
    except json.JSONDecodeError:
        pass
    m = re.search(r"\{[\s\S]*\}", text)
    if m:
        try:
            out = json.loads(m.group(0))
            return out if isinstance(out, dict) else None
        except json.JSONDecodeError:
            return None
    return None


def build_chat_messages(user_text: str) -> list[dict[str, Any]]:
    """Use content parts with type 'text' like the official sample."""
    return [
        {
            "role": "system",
            "content": [{"type": "text", "text": SYSTEM_PROMPT}],
        },
        {
            "role": "user",
            "content": [{"type": "text", "text": user_text}],
        },
    ]


class JsonActionAgent:
    """Calls the model and returns a validated IncidentGym action dict."""

    def __init__(self, cfg: BaselineConfig) -> None:
        self._cfg = cfg
        self._client = OpenAI(
            api_key=cfg.api_key,
            base_url=cfg.api_base_url,
            timeout=cfg.request_timeout_s,
        )

    def choose_action(self, observation: dict[str, Any]) -> dict[str, Any]:
        payload = json.dumps(observation, indent=2)[:12000]
        messages = build_chat_messages(payload)

        try:
            completion = self._client.chat.completions.create(
                model=self._cfg.model_name,
                messages=messages,
                temperature=self._cfg.temperature,
                max_tokens=self._cfg.max_tokens,
                stream=False,
            )
            response_text = (completion.choices[0].message.content or "").strip()
        except Exception as exc:  # noqa: BLE001
            print(
                f"Model request failed ({exc}). Using fallback action.",
                file=sys.stderr,
            )
            return fallback_action_for_observation(observation)

        parsed = _extract_json_object(response_text)
        if not parsed or "action_type" not in parsed:
            print(
                f"Unparseable model output: {response_text[:200]!r}. Using fallback.",
                file=sys.stderr,
            )
            return fallback_action_for_observation(observation)

        params = parsed.get("params") if isinstance(parsed.get("params"), dict) else {}
        meta = parsed.get("metadata") if isinstance(parsed.get("metadata"), dict) else {}
        return {
            "action_type": parsed["action_type"],
            "params": params,
            "metadata": meta,
        }
