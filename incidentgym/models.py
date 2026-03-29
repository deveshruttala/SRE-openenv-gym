"""Pydantic models for IncidentGym (OpenEnv-compatible)."""

from __future__ import annotations

from typing import Any, Literal

from openenv.core.env_server.types import Action, Observation, State
from pydantic import BaseModel, Field


class IncidentAction(Action):
    """Operational action for incident response."""

    action_type: Literal[
        "inspect_service",
        "inspect_logs",
        "inspect_metrics",
        "inspect_dependencies",
        "restart_service",
        "scale_service",
        "rollback_service",
        "reroute_traffic",
        "flush_cache",
        "enable_circuit_breaker",
        "drain_connections",
        "run_synthetic_probe",
        "page_oncall",
        "resolve_incident",
    ]
    params: dict[str, Any] = Field(default_factory=dict)


class IncidentObservation(Observation):
    """What the on-call sees in the paging console."""

    task_id: str
    summary: str
    alerts: list[str]
    visible_services: list[dict[str, Any]]
    visible_logs: list[str]
    visible_metrics: list[str]
    dependency_hints: list[str]
    available_actions: list[str]
    step_count: int
    steps_remaining: int
    last_action_result: str | None = None
    last_action_error: bool = False
    grader_score: float = 0.0
    reward_reason: str = ""
    incident_resolved: bool = False
    recent_actions: list[str] = Field(default_factory=list)


class IncidentState(State):
    """Serializable internal state for /state and debugging."""

    task_name: str | None = None
    task_id: str | None = None
    difficulty: str | None = None
    incident_status: Literal["open", "mitigated", "resolved"] = "open"
    resolved: bool = False
    root_cause_hypothesis: str | None = None
    action_history: list[str] = Field(default_factory=list)
    services: dict[str, Any] = Field(default_factory=dict)
    visible_logs: list[str] = Field(default_factory=list)
    visible_metrics: list[str] = Field(default_factory=list)
    queue_depth: int | None = None
    cache_hit_rate: float | None = None
    circuit_breaker_open: dict[str, bool] = Field(default_factory=dict)
    oncall_paged: bool = False
    grader_snapshot: float | None = None


AVAILABLE_ACTION_TYPES: list[str] = [
    "inspect_service",
    "inspect_logs",
    "inspect_metrics",
    "inspect_dependencies",
    "restart_service",
    "scale_service",
    "rollback_service",
    "reroute_traffic",
    "flush_cache",
    "enable_circuit_breaker",
    "drain_connections",
    "run_synthetic_probe",
    "page_oncall",
    "resolve_incident",
]
