"""Proof that tests/conftest.py ignores model and database settings from the terminal or .env."""

import os

import pytest
from pydantic import ValidationError

from verdikt.config import (
    MADE_UP_PREFIX,
    MODEL_LISTS,
    HearingMode,
    Settings,
    offline_settings,
)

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
    "MIN_CREDIT_PER_HEARING_USD": "bogus",
    "DEMO_PACE_S": "0.5",
    # A SQLite file, never a Postgres URL: psycopg connects through its own C library, which
    # the no_network fixture can't block, so a leaked Postgres URL could reach a real server.
    "DATABASE_URL": "sqlite:///terminal-value-must-not-be-used.db",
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

    assert not settings.has_key
    assert settings.openrouter_api_key is None
    assert settings.judge_models == Settings.model_fields["judge_models"].default
    assert settings.representative_models == Settings.model_fields["representative_models"].default
    assert not settings.require_distinct_families
    assert not settings.check_catalog
    assert settings.hearing_mode is HearingMode.MULTI
    assert settings.single_models == Settings.model_fields["single_models"].default
    assert settings.max_running_hearings == 3
    assert settings.min_credit_per_hearing_usd == 1
    assert settings.demo_pace_s == 0
    assert settings.database_url is None
    assert not any(name.upper() in TERMINAL_VALUES for name in os.environ)


def test_a_dot_env_file_never_reaches_the_tests(tmp_path, monkeypatch):
    env_lines = [f"{name}={value}" for name, value in TERMINAL_VALUES.items()]
    (tmp_path / ".env").write_text("\n".join(env_lines) + "\n", encoding="utf-8")
    monkeypatch.chdir(tmp_path)  # Settings looks for .env in the current folder

    settings = Settings()

    assert not settings.has_key
    assert settings.judge_models == Settings.model_fields["judge_models"].default
    assert not settings.check_catalog
    assert settings.database_url is None


def test_max_running_hearings_defaults_to_3_and_is_at_least_1():
    assert Settings(_env_file=None).max_running_hearings == 3
    assert Settings(_env_file=None, max_running_hearings=1).max_running_hearings == 1
    with pytest.raises(ValidationError):
        Settings(_env_file=None, max_running_hearings=0)


def test_max_running_hearings_set_to_0_in_the_environment_is_refused(monkeypatch):
    monkeypatch.setenv("MAX_RUNNING_HEARINGS", "0")

    with pytest.raises(ValidationError):
        Settings(_env_file=None)


def test_the_credit_a_real_hearing_needs_defaults_to_one_dollar(monkeypatch):
    assert Settings(_env_file=None).min_credit_per_hearing_usd == 1.00
    monkeypatch.setenv("MIN_CREDIT_PER_HEARING_USD", "0.25")
    assert Settings(_env_file=None).min_credit_per_hearing_usd == 0.25


@pytest.mark.parametrize("value", ["junk", "0", "-1", "nan", "inf"])
def test_a_bad_minimum_credit_is_refused(monkeypatch, value):
    monkeypatch.setenv("MIN_CREDIT_PER_HEARING_USD", value)

    with pytest.raises(ValidationError, match="min_credit_per_hearing_usd"):
        Settings(_env_file=None)


def test_offline_settings_put_back_every_model_setting_and_keep_the_rest():
    real = Settings(
        _env_file=None,
        openrouter_api_key="sk-or-not-a-real-key",
        judge_models=["vendor-a/judge"],
        representative_models=["vendor-b/rep"],
        single_models=["vendor-c/one", "vendor-d/two"],
        require_distinct_families=True,
        check_catalog=True,
        demo_pace_s=0.1,
        max_running_hearings=2,
    )

    offline = offline_settings(real)

    defaults = Settings(_env_file=None)
    assert offline.judge_models == defaults.judge_models
    assert offline.representative_models == defaults.representative_models
    assert offline.single_models == defaults.single_models
    assert not offline.require_distinct_families and not offline.check_catalog
    assert (offline.demo_pace_s, offline.max_running_hearings) == (0.1, 2)
    assert real.judge_models == ["vendor-a/judge"]  # the original is not changed


def test_the_default_models_are_all_made_up():
    # real.py keeps real hearings closed while a list holds one of these names.
    defaults = Settings(_env_file=None)
    names = [name for setting in MODEL_LISTS for name in getattr(defaults, setting)]
    assert names and all(name.startswith(MADE_UP_PREFIX) for name in names)
