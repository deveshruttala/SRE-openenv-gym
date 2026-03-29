"""Incident response simulation environment."""

from __future__ import annotations

from copy import deepcopy
from typing import Any, Optional
from uuid import uuid4

from openenv.core.env_server.interfaces import Environment
from openenv.core.env_server.types import EnvironmentMetadata

from incidentgym.graders import (
    compute_step_reward,
    expected_resolve,
    grade_episode,
)
from incidentgym.models import AVAILABLE_ACTION_TYPES, IncidentAction, IncidentObservation, IncidentState
from incidentgym.tasks import load_task


def _clamp(x: float, lo: float = 0.0, hi: float = 1.0) -> float:
    return max(lo, min(hi, x))


class IncidentEnvironment(Environment[IncidentAction, IncidentObservation, IncidentState]):
    """Stateful SRE incident simulator."""

    SUPPORTS_CONCURRENT_SESSIONS = False

    def __init__(self) -> None:
        super().__init__()
        self._task: dict[str, Any] | None = None
        self._state: dict[str, Any] | None = None
        self._episode_id: str | None = None

    def get_metadata(self) -> EnvironmentMetadata:
        return EnvironmentMetadata(
            name="IncidentGym",
            description=(
                "OpenEnv environment simulating on-call SRE incident response: "
                "inspect telemetry, mitigate microservices, and resolve outages."
            ),
            version="0.1.0",
            author="IncidentGym",
            documentation_url="https://github.com/meta-pytorch/OpenEnv",
        )

    def reset(
        self,
        seed: Optional[int] = None,
        episode_id: Optional[str] = None,
        **kwargs: Any,
    ) -> IncidentObservation:
        task_name = str(kwargs.get("task_name", "easy_single_crash"))
        self._task = load_task(task_name)
        self._episode_id = episode_id or str(uuid4())
        self._state = deepcopy(self._task["initial_state"])
        self._state["history"] = []
        self._state["step_count"] = 0
        self._state["resolved"] = False
        self._state["task_name"] = task_name
        if seed is not None:
            self._state["seed"] = seed
        return self._build_observation()

    def step(
        self,
        action: IncidentAction,
        timeout_s: Optional[float] = None,
        **kwargs: Any,
    ) -> IncidentObservation:
        del timeout_s, kwargs
        if self._state is None or self._task is None:
            raise RuntimeError("Environment not reset")

        self._state["step_count"] += 1
        last_error = False
        result_msg = "ok"
        action_key = self._action_to_key(action)
        self._state["history"].append(action_key)

        reward, reason = compute_step_reward(action_key, self._task)

        try:
            self._apply_action(action)
        except Exception as exc:  # noqa: BLE001 — surface invalid ops to agent
            reward = -0.05
            reason = f"Invalid action: {exc}"
            last_error = True
            result_msg = str(exc)

        done = False
        if action.action_type == "resolve_incident":
            rc = action.params.get("root_cause")
            res = action.params.get("resolution")
            exp_rc, exp_res = expected_resolve(self._task)
            if rc == exp_rc and res == exp_res:
                self._state["resolved"] = True
                self._state["incident_status"] = "resolved"
                reward += 0.35
                reason = "Correct incident resolution"
                done = True
            else:
                reward -= 0.28
                reason = "Incorrect incident resolution"

        max_steps = int(self._task.get("max_steps", 12))
        if self._state["step_count"] >= max_steps:
            done = True

        return self._build_observation(
            last_action_result=result_msg,
            last_action_error=last_error,
            step_reward=reward,
            reward_reason=reason,
            done=done,
        )

    @property
    def state(self) -> IncidentState:
        if self._state is None or self._task is None:
            return IncidentState(episode_id=self._episode_id, step_count=0)
        gs = grade_episode(
            self._state["history"],
            self._task,
            bool(self._state.get("resolved")),
        )
        return IncidentState(
            episode_id=self._episode_id,
            step_count=int(self._state.get("step_count", 0)),
            task_name=self._state.get("task_name"),
            task_id=self._task.get("task_id"),
            difficulty=self._task.get("difficulty"),
            incident_status=self._state.get("incident_status", "open"),
            resolved=bool(self._state.get("resolved")),
            action_history=list(self._state.get("history", [])),
            services=deepcopy(self._state.get("services", {})),
            visible_logs=list(self._state.get("visible_logs", [])),
            visible_metrics=list(self._state.get("visible_metrics", [])),
            queue_depth=self._state.get("queue_depth"),
            cache_hit_rate=self._state.get("cache_hit_rate"),
            circuit_breaker_open=dict(self._state.get("circuit_breaker_open", {})),
            oncall_paged=bool(self._state.get("oncall_paged")),
            grader_snapshot=gs,
        )

    def _action_to_key(self, action: IncidentAction) -> str:
        at = action.action_type
        p = action.params
        if at in {"inspect_logs", "inspect_metrics", "inspect_service"}:
            return f"{at}:{p.get('service')}"
        if at == "inspect_dependencies":
            return f"inspect_dependencies:{p.get('service')}"
        if at == "restart_service":
            return f"restart_service:{p.get('service')}"
        if at == "scale_service":
            return f"scale_service:{p.get('service')}:{p.get('replicas')}"
        if at == "rollback_service":
            return f"rollback_service:{p.get('service')}:{p.get('version')}"
        if at == "reroute_traffic":
            return f"reroute_traffic:{p.get('service')}"
        if at == "flush_cache":
            return f"flush_cache:{p.get('service')}"
        if at == "enable_circuit_breaker":
            return f"enable_circuit_breaker:{p.get('service')}"
        if at == "drain_connections":
            return f"drain_connections:{p.get('service')}"
        if at == "run_synthetic_probe":
            return f"run_synthetic_probe:{p.get('target')}"
        if at == "page_oncall":
            return "page_oncall"
        if at == "resolve_incident":
            return f"resolve_incident:{p.get('root_cause')}:{p.get('resolution')}"
        return at

    def _apply_action(self, action: IncidentAction) -> None:
        assert self._state is not None and self._task is not None
        services: dict[str, Any] = self._state["services"]
        at = action.action_type
        p = action.params

        if at == "inspect_service":
            svc = p.get("service")
            if not svc or svc not in services:
                raise ValueError("Unknown service")
            snap = services[svc]
            self._state["last_inspect"] = f"{svc}: {snap}"
            return

        if at == "inspect_logs":
            svc = p.get("service")
            if not svc:
                raise ValueError("service required")
            logs = self._task.get("logs", {}).get(svc, [])
            self._state["visible_logs"] = list(logs)
            return

        if at == "inspect_metrics":
            svc = p.get("service")
            if not svc:
                raise ValueError("service required")
            m = self._task.get("metrics", {}).get(svc)
            self._state["visible_metrics"] = [m] if m else ["no metrics"]
            return

        if at == "inspect_dependencies":
            svc = p.get("service")
            if not svc:
                raise ValueError("service required")
            deps = self._task.get("dependencies", {}).get(svc, [])
            self._state["dependency_view"] = list(deps)
            return

        if at == "restart_service":
            svc = p.get("service")
            if not svc or svc not in services:
                raise ValueError("Unknown service")
            s = services[svc]
            s["status"] = "healthy"
            s["error_rate"] = _clamp(float(s["error_rate"]) - 0.22, 0, 1)
            s["latency_ms"] = max(40.0, float(s["latency_ms"]) - 280.0)
            s["cpu"] = min(95.0, float(s["cpu"]) + 8.0)
            return

        if at == "scale_service":
            svc = p.get("service")
            rep = p.get("replicas")
            if not svc or svc not in services or rep is None:
                raise ValueError("service and replicas required")
            s = services[svc]
            s["replicas"] = int(rep)
            s["cpu"] = max(12.0, float(s["cpu"]) - 22.0)
            s["latency_ms"] = max(45.0, float(s["latency_ms"]) - 210.0)
            s["error_rate"] = _clamp(float(s["error_rate"]) - 0.12, 0, 1)
            return

        if at == "rollback_service":
            svc = p.get("service")
            ver = p.get("version")
            if not svc or svc not in services or not ver:
                raise ValueError("service and version required")
            s = services[svc]
            s["version"] = str(ver)
            s["status"] = "healthy"
            s["error_rate"] = _clamp(float(s["error_rate"]) - 0.28, 0, 1)
            s["latency_ms"] = max(40.0, float(s["latency_ms"]) - 360.0)
            return

        if at == "reroute_traffic":
            svc = p.get("service")
            if not svc or svc not in services:
                raise ValueError("Unknown service")
            s = services[svc]
            s["latency_ms"] = max(45.0, float(s["latency_ms"]) - 140.0)
            s["error_rate"] = _clamp(float(s["error_rate"]) - 0.08, 0, 1)
            return

        if at == "flush_cache":
            svc = p.get("service")
            if not svc:
                raise ValueError("service required")
            self._state["cache_hit_rate"] = min(
                1.0, float(self._state.get("cache_hit_rate") or 0.5) + 0.15
            )
            for name, s in services.items():
                if name in {svc, "api-gateway"}:
                    s["latency_ms"] = max(40.0, float(s["latency_ms"]) - 60.0)
            return

        if at == "enable_circuit_breaker":
            svc = p.get("service")
            if not svc or svc not in services:
                raise ValueError("Unknown service")
            cb = self._state.setdefault("circuit_breaker_open", {})
            cb[svc] = True
            for n, s in services.items():
                if n in {svc, "queue-service", "auth-service"}:
                    s["error_rate"] = _clamp(float(s["error_rate"]) - 0.07, 0, 1)
            qd = self._state.get("queue_depth")
            if isinstance(qd, int):
                self._state["queue_depth"] = max(0, qd - 400)
            return

        if at == "drain_connections":
            svc = p.get("service")
            if not svc or svc not in services:
                raise ValueError("Unknown service")
            s = services[svc]
            s["cpu"] = max(8.0, float(s["cpu"]) - 18.0)
            self._state["queue_depth"] = int(self._state.get("queue_depth") or 0) // 2
            return

        if at == "run_synthetic_probe":
            tgt = p.get("target")
            if not tgt:
                raise ValueError("target required")
            self._state["last_probe"] = f"probe:{tgt}:ok"
            return

        if at == "page_oncall":
            self._state["oncall_paged"] = True
            return

        if at == "resolve_incident":
            return

        raise ValueError(f"Unsupported action_type={at!r}")

    def _build_observation(
        self,
        *,
        last_action_result: str | None = None,
        last_action_error: bool = False,
        step_reward: float = 0.0,
        reward_reason: str = "",
        done: bool = False,
    ) -> IncidentObservation:
        assert self._state is not None and self._task is not None
        services = self._state["services"]
        visible = [
            {
                "name": name,
                "status": v["status"],
                "replicas": v["replicas"],
                "cpu": v["cpu"],
                "memory": v["memory"],
                "latency_ms": v["latency_ms"],
                "error_rate": v["error_rate"],
                "version": v["version"],
            }
            for name, v in services.items()
        ]
        max_steps = int(self._task.get("max_steps", 12))
        step_count = int(self._state["step_count"])
        gs = grade_episode(
            self._state["history"],
            self._task,
            bool(self._state.get("resolved")),
        )
        dep_hints: list[str] = []
        if self._state.get("dependency_view"):
            dep_hints = [str(x) for x in self._state["dependency_view"]]
        elif "dependencies" in self._task:
            dep_hints = [
                f"{k} -> {', '.join(v)}"
                for k, v in list(self._task["dependencies"].items())[:6]
            ]

        hist = list(self._state.get("history", []))
        return IncidentObservation(
            task_id=str(self._task["task_id"]),
            summary=str(self._task["summary"]),
            alerts=list(self._task.get("alerts", [])),
            visible_services=visible,
            visible_logs=list(self._state.get("visible_logs", [])),
            visible_metrics=list(self._state.get("visible_metrics", [])),
            dependency_hints=dep_hints,
            available_actions=AVAILABLE_ACTION_TYPES,
            step_count=step_count,
            steps_remaining=max(0, max_steps - step_count),
            last_action_result=last_action_result,
            last_action_error=last_action_error,
            grader_score=gs,
            reward_reason=reward_reason,
            incident_resolved=bool(self._state.get("resolved")),
            recent_actions=hist[-12:],
            reward=float(step_reward),
            done=done,
            metadata={
                "grader_score": gs,
                "reward_reason": reward_reason,
                "task_id": self._task["task_id"],
            },
        )
