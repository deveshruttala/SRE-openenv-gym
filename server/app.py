"""FastAPI entrypoint using OpenEnv HTTP server."""

from __future__ import annotations

import json
import os

import uvicorn

# Gradio's Params textbox submits a *string* (e.g. '{"service":"auth-service"}').
# IncidentAction.params must be a dict — parse JSON before Pydantic validation.
#
# Importing `openenv.core.env_server.serialization` loads `env_server.__init__`, which
# imports `web_interface` and binds the *original* deserialize function. Patching only
# `serialization.deserialize_action_with_preprocessing` is not enough — we must also
# replace the name on `web_interface` so Gradio's step path uses the wrapper.
from openenv.core.env_server import serialization as _openenv_serialization

_orig_deserialize = _openenv_serialization.deserialize_action_with_preprocessing


def _deserialize_action_with_preprocessing(action_data, action_cls):
    if isinstance(action_data, dict):
        p = action_data.get("params")
        if isinstance(p, str) and p.strip():
            try:
                action_data = {**action_data, "params": json.loads(p.strip())}
            except json.JSONDecodeError:
                pass
    return _orig_deserialize(action_data, action_cls)


_openenv_serialization.deserialize_action_with_preprocessing = (
    _deserialize_action_with_preprocessing
)

from openenv.core.env_server import web_interface as _openenv_web_interface

_openenv_web_interface.deserialize_action_with_preprocessing = (
    _deserialize_action_with_preprocessing
)

from openenv.core.env_server.http_server import create_app

from incidentgym.environment import IncidentEnvironment
from incidentgym.models import IncidentAction, IncidentObservation

_singleton: IncidentEnvironment | None = None


def env_factory() -> IncidentEnvironment:
    """Return a process-wide environment so HTTP /reset and /step share state."""
    global _singleton
    if _singleton is None:
        _singleton = IncidentEnvironment()
    return _singleton


app = create_app(
    env_factory,
    IncidentAction,
    IncidentObservation,
    env_name="incidentgym",
    max_concurrent_envs=1,
)

# When ENABLE_WEB_INTERFACE=true, OpenEnv registers "/" → redirect to /web/ (Gradio).
# Only add a JSON root for API-only mode so the dashboard redirect is not overridden.
if os.getenv("ENABLE_WEB_INTERFACE", "false").lower() not in (
    "true",
    "1",
    "yes",
):

    @app.get("/")
    def root() -> dict[str, str]:
        return {"status": "ok", "name": "IncidentGym"}


def main(host: str = "0.0.0.0", port: int | None = None) -> None:
    listen_port = port if port is not None else int(os.environ.get("PORT", "7860"))
    uvicorn.run(app, host=host, port=listen_port)


if __name__ == "__main__":
    main()
