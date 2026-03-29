"""Load task scenarios from packaged JSON."""

from __future__ import annotations

import json
from pathlib import Path


def _task_dir() -> Path:
    return Path(__file__).resolve().parent / "data" / "tasks"


def load_task(task_name: str) -> dict:
    path = _task_dir() / f"{task_name}.json"
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def list_tasks() -> list[str]:
    return sorted(p.stem for p in _task_dir().glob("*.json"))
