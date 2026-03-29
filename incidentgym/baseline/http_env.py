"""HTTP client for OpenEnv IncidentGym server (/reset, /step)."""

from __future__ import annotations

from typing import Any

import requests


class IncidentGymHttpEnv:
    """Thin wrapper matching the hackathon pattern: reset → step loop."""

    def __init__(self, base_url: str, timeout_reset: int = 60, timeout_step: int = 120) -> None:
        self.base_url = base_url.rstrip("/")
        self._timeout_reset = timeout_reset
        self._timeout_step = timeout_step

    def reset(self, task_name: str) -> dict[str, Any]:
        r = requests.post(
            f"{self.base_url}/reset",
            json={"task_name": task_name},
            timeout=self._timeout_reset,
        )
        r.raise_for_status()
        return r.json()

    def step(self, action: dict[str, Any]) -> dict[str, Any]:
        r = requests.post(
            f"{self.base_url}/step",
            json={"action": action},
            timeout=self._timeout_step,
        )
        r.raise_for_status()
        return r.json()
