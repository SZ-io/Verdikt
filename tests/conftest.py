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
    """Clear model settings from the terminal, so every test runs offline with the fake pools."""
    for name in MODEL_SETTINGS:
        monkeypatch.delenv(name, raising=False)
