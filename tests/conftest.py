import os

import pytest

from verdikt.config import Settings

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
    """Ignore model settings from the terminal or a .env file, so tests run offline and fake.

    pydantic-settings matches names in any case, so "judge_models" counts as JUDGE_MODELS.
    """
    monkeypatch.setitem(Settings.model_config, "env_file", None)
    for name in list(os.environ):
        if name.upper() in MODEL_SETTINGS:
            monkeypatch.delenv(name)
