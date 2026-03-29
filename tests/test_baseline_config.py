"""Baseline config and imports."""

import pytest

from incidentgym.baseline.config import load_config, validate_config


def test_load_config_defaults_openai_substitutes_model(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("API_BASE_URL", "https://api.openai.com/v1")
    monkeypatch.delenv("MODEL_NAME", raising=False)
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    monkeypatch.delenv("HF_TOKEN", raising=False)
    monkeypatch.delenv("API_KEY", raising=False)
    cfg = load_config()
    assert cfg.model_name == "gpt-4o-mini"
    assert cfg.request_timeout_s >= 10


def test_placeholder_your_model_becomes_gpt4o_mini(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("API_BASE_URL", "https://api.openai.com/v1")
    monkeypatch.setenv("MODEL_NAME", "your-model")
    cfg = load_config()
    assert cfg.model_name == "gpt-4o-mini"


def test_validate_config_requires_api_key(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("API_BASE_URL", "https://api.openai.com/v1")
    monkeypatch.setenv("MODEL_NAME", "gpt-4o-mini")
    monkeypatch.setenv("OPENAI_API_KEY", "sk-test")
    cfg = load_config()
    validate_config(cfg)

    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    monkeypatch.delenv("HF_TOKEN", raising=False)
    monkeypatch.delenv("API_KEY", raising=False)
    cfg = load_config()
    with pytest.raises(ValueError, match="OPENAI_API_KEY"):
        validate_config(cfg)


def test_root_inference_delegates_to_runner() -> None:
    from pathlib import Path

    text = Path("inference.py").read_text(encoding="utf-8")
    assert "incidentgym.baseline.runner" in text
    assert 'if __name__ == "__main__"' in text
