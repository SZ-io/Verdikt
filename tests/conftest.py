import os

import pytest

# Settings that would make tests use real models, the internet or other pools.
MODEL_SETTINGS = (
    "OPENROUTER_API_KEY",
    "JUDGE_MODELS",
    "REPRESENTATIVE_MODELS",
    "REQUIRE_DISTINCT_FAMILIES",
    "CHECK_CATALOG",
)


@pytest.fixture(autouse=True)
def offline_settings(monkeypatch):
    """Clear model settings from the terminal, so every test runs offline with the fake pools.

    pydantic-settings matches names in any case, so "judge_models" counts as JUDGE_MODELS.
    """
    for name in list(os.environ):
        if name.upper() in MODEL_SETTINGS:
            monkeypatch.delenv(name)
