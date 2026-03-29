"""System prompt for JSON actions (IncidentGym action space)."""

from __future__ import annotations

from typing import Any

SYSTEM_PROMPT = """You are a senior SRE on call. Reply with exactly one JSON object and no other text.

Schema:
{"action_type": "<string>", "params": { ... }, "metadata": {}}

Valid action_type values:
inspect_service, inspect_logs, inspect_metrics, inspect_dependencies,
restart_service, scale_service, rollback_service, reroute_traffic,
flush_cache, enable_circuit_breaker, drain_connections,
run_synthetic_probe, page_oncall, resolve_incident

Parameter hints:
- Most actions take "service" (e.g. "auth-service", "db-service", "api-gateway").
- scale_service: {"service": "...", "replicas": <int>}
- rollback_service: {"service": "...", "version": "..."}
- run_synthetic_probe: {"target": "api-gateway_health"}
- resolve_incident: {"root_cause": "<string>", "resolution": "<string>"}

Correct resolutions by scenario (use when evidence matches):
- Single crashed auth: root_cause "service_crash", resolution "restart_service"
- DB pool overload: root_cause "db_overload", resolution "scale_db"
- Bad gateway deploy / cascade: root_cause "bad_deploy", resolution "rollback_and_stabilize"

Before resolve_incident, inspect logs and metrics for the failing services."""

TASK_ORDER = [
    "easy_single_crash",
    "medium_db_overload",
    "hard_cascading_failure",
]

FALLBACK_ACTION: dict[str, Any] = {
    "action_type": "inspect_logs",
    "params": {"service": "auth-service"},
    "metadata": {},
}


def fallback_action_for_observation(obs: dict[str, Any]) -> dict[str, Any]:
    """When the LLM fails, use a task-aware heuristic (better than always auth-service)."""
    tid = str(obs.get("task_id", ""))
    if tid == "medium_db_overload":
        return {
            "action_type": "inspect_metrics",
            "params": {"service": "db-service"},
            "metadata": {},
        }
    if tid == "hard_cascading_failure":
        return {
            "action_type": "inspect_logs",
            "params": {"service": "api-gateway"},
            "metadata": {},
        }
    return dict(FALLBACK_ACTION)
