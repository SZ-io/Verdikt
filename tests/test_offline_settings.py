"""Proof that tests/conftest.py ignores model settings from the terminal or a .env file."""

import os

import pytest
from pydantic import ValidationError

from verdikt.config import HearingMode, Settings

# Values that would mean real models, a real key and other pools if they reached Settings.
TERMINAL_VALUES = {
    "OPENROUTER_API_KEY": "sk-or-not-a-real-key",
    "JUDGE_MODELS": '["real/judge"]',
    "REPRESENTATIVE_MODELS": '["real/rep"]',
    "REQUIRE_DISTINCT_FAMILIES": "true",
    "CHECK_CATALOG": "true",
    "HEARING_MODE": "single",
    "SINGLE_MODELS": '["real/single-1", "real/single-2"]',
    "MAX_RUNNING_HEARINGS": "bogus",
    "DEMO_PACE_S": "0.5",
}


@pytest.fixture(scope="module")
def terminal_settings():
    """Set the settings as a terminal would, in both letter cases.

    Module scope makes this run before the function-scoped conftest fixture, so the test sees
    what that fixture left behind, exactly as it would with values from a real terminal.
    """
    with pytest.MonkeyPatch.context() as patch:
        for name, value in TERMINAL_VALUES.items():
            patch.setenv(name, value)
            patch.setenv(name.lower(), value)
        yield


def test_terminal_settings_never_reach_the_tests(terminal_settings):
    settings = Settings(_env_file=None)

    assert settings.demo_mode
    assert settings.openrouter_api_key is None
    assert settings.judge_models == Settings.model_fields["judge_models"].default
    assert settings.representative_models == Settings.model_fields["representative_models"].default
    assert not settings.require_distinct_families
    assert not settings.check_catalog
    assert settings.hearing_mode is HearingMode.MULTI
    assert settings.single_models == Settings.model_fields["single_models"].default
    assert settings.max_running_hearings == 3
    assert settings.demo_pace_s == 0
    assert not any(name.upper() in TERMINAL_VALUES for name in os.environ)


def test_a_dot_env_file_never_reaches_the_tests(tmp_path, monkeypatch):
    env_lines = [f"{name}={value}" for name, value in TERMINAL_VALUES.items()]
    (tmp_path / ".env").write_text("\n".join(env_lines) + "\n", encoding="utf-8")
    monkeypatch.chdir(tmp_path)  # Settings looks for .env in the current folder

    settings = Settings()

    assert settings.demo_mode
    assert settings.judge_models == Settings.model_fields["judge_models"].default
    assert not settings.check_catalog


def test_max_running_hearings_defaults_to_3_and_is_at_least_1():
    assert Settings(_env_file=None).max_running_hearings == 3
    assert Settings(_env_file=None, max_running_hearings=1).max_running_hearings == 1
    with pytest.raises(ValidationError):
        Settings(_env_file=None, max_running_hearings=0)


def test_max_running_hearings_set_to_0_in_the_environment_is_refused(monkeypatch):
    monkeypatch.setenv("MAX_RUNNING_HEARINGS", "0")

    with pytest.raises(ValidationError):
        Settings(_env_file=None)
