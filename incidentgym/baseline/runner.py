"""Run all benchmark tasks and print scores."""

from __future__ import annotations

from incidentgym.baseline.config import load_config, validate_config
from incidentgym.baseline.http_env import IncidentGymHttpEnv
from incidentgym.baseline.llm_agent import JsonActionAgent
from incidentgym.baseline.prompts import TASK_ORDER


def run_all_tasks() -> dict[str, float]:
    cfg = load_config()
    validate_config(cfg)

    env = IncidentGymHttpEnv(cfg.env_url)
    agent = JsonActionAgent(cfg)
    scores: dict[str, float] = {}

    for task_name in TASK_ORDER:
        print(f"\n=== Task: {task_name} ===", flush=True)
        reset_payload = env.reset(task_name)
        obs = reset_payload["observation"]
        final = float(obs.get("grader_score", 0.0))

        for step in range(cfg.max_steps_per_task):
            action = agent.choose_action(obs)
            print(
                f"  [{task_name}] step {step + 1}: {action.get('action_type')}",
                flush=True,
            )
            result = env.step(action)
            obs = result["observation"]
            final = float(obs.get("grader_score", final))
            reward = result.get("reward")
            done = result.get("done")
            err = obs.get("last_action_error", False)
            print(
                f"    reward={reward} done={done} grader={final:.3f} "
                f"last_action_error={err}",
                flush=True,
            )
            if done:
                print("    Episode complete.", flush=True)
                break
        else:
            print(
                f"  [{task_name}] reached max steps ({cfg.max_steps_per_task}).",
                flush=True,
            )

        scores[task_name] = final
        print(f"{task_name}: final_grader_score={final:.3f}", flush=True)

    avg = sum(scores.values()) / max(len(scores), 1)
    print(f"\naverage_score: {avg:.3f}", flush=True)
    return scores


def main() -> None:
    run_all_tasks()


if __name__ == "__main__":
    main()
