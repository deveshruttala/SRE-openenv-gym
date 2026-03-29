"""Dense reward hints and deterministic episode graders."""

from __future__ import annotations

from typing import Any


def compute_step_reward(action_key: str, task: dict) -> tuple[float, str]:
    """Per-step reward shaping (dense)."""
    if action_key in task.get("required_observations", []):
        return 0.08, "Relevant investigation"
    if action_key in task.get("optional_observations", []):
        return 0.04, "Useful context"
    if action_key in task.get("optimal_actions", []):
        return 0.22, "Correct operational action"
    if action_key in task.get("forbidden_actions", []):
        return -0.20, "Harmful or risky action"
    if action_key.startswith("page_oncall"):
        return -0.06, "Escalation without mitigation attempt"
    return -0.01, "Step cost"


def grade_episode(history: list[str], task: dict, resolved: bool) -> float:
    """Final deterministic score in [0, 1]."""
    score = 0.0
    for item in task.get("required_observations", []):
        if item in history:
            score += 0.14
    for item in task.get("optional_observations", []):
        if item in history:
            score += 0.06
    for item in task.get("optimal_actions", []):
        if item in history:
            score += 0.22
    for item in task.get("forbidden_actions", []):
        if item in history:
            score -= 0.18
    if resolved:
        score += 0.20
    return max(0.0, min(1.0, score))


def expected_resolve(task: dict) -> tuple[str, str]:
    meta: dict[str, Any] = task.get("expected_resolution") or {}
    return str(meta.get("root_cause", task["root_cause"])), str(
        meta.get("resolution", "resolved")
    )
