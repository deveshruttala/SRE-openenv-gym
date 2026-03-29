"""Tests for IncidentGym environment logic."""

from incidentgym.environment import IncidentEnvironment
from incidentgym.graders import grade_episode
from incidentgym.models import IncidentAction
from incidentgym.tasks import list_tasks, load_task


def test_list_tasks():
    names = list_tasks()
    assert "easy_single_crash" in names
    assert len(names) >= 3


def test_reset_and_step_easy():
    env = IncidentEnvironment()
    obs = env.reset(task_name="easy_single_crash")
    assert obs.task_id == "easy_single_crash"
    assert obs.done is False
    assert obs.grader_score >= 0.0
    a = IncidentAction(action_type="inspect_logs", params={"service": "auth-service"})
    obs2 = env.step(a)
    assert "inspect_logs:auth-service" in env.state.action_history
    assert obs2.reward is not None
    assert 0.0 <= obs2.grader_score <= 1.0


def test_grader_range():
    task = load_task("medium_db_overload")
    h = [
        "inspect_metrics:db-service",
        "inspect_logs:db-service",
        "scale_service:db-service:4",
        "resolve_incident:db_overload:scale_db",
    ]
    g = grade_episode(h, task, resolved=True)
    assert 0.0 <= g <= 1.0


def test_invalid_action_error():
    env = IncidentEnvironment()
    env.reset(task_name="easy_single_crash")
    bad = IncidentAction(action_type="restart_service", params={})
    obs = env.step(bad)
    assert obs.last_action_error is True
