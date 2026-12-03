"""Settings read from environment variables (or a local .env file).

Every setting has a safe default, so the app starts with no configuration at all.
"""

from enum import StrEnum

from pydantic import Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class HearingMode(StrEnum):
    """How models are given out in a hearing (a lecturer requirement)."""

    MULTI = "multi"  # every speaker gets a different model
    SINGLE = "single"  # all seven speakers use one model


class Settings(BaseSettings):
    # env_ignore_empty: a variable left empty (as in .env.example) means "use the default".
    model_config = SettingsConfigDict(env_file=".env", extra="ignore", env_ignore_empty=True)

    # The OpenRouter key. SecretStr hides it when settings are printed or logged.
    # Missing or empty means demo mode: simulated answers, no internet, no cost.
    openrouter_api_key: SecretStr | None = None

    # Candidate models for one hearing, as "family/model" ids. Each hearing draws the judges
    # from the first pool and the representatives from the second; the rest are spares.
    # Set them as JSON lists, e.g. JUDGE_MODELS='["vendor/model-a", "vendor/model-b"]'.
    # The defaults are made-up names for demo mode; real ids go in before the first real run.
    judge_models: list[str] = [f"fake/judge-model-{i}" for i in range(1, 6)]
    representative_models: list[str] = [f"fake/rep-model-{i}" for i in range(1, 8)]

    # When on, no two models in a lineup may come from the same family (the part of the id
    # before the "/", usually the company). Off for the fake pools, which share one family.
    require_distinct_families: bool = False

    # The mode a hearing runs in when none is chosen for it: "multi" or "single".
    hearing_mode: HearingMode = HearingMode.MULTI

    # Single-model mode: the models one hearing may use, in order. The first is the default
    # model; when a speaker's model fails, that speaker moves to the next one in the list.
    # Set as a JSON list, like the pools. The defaults are made-up names for demo mode.
    single_models: list[str] = Field(
        default=["fake/single-model-1", "fake/single-model-2"], min_length=1
    )

    # When on, models that OpenRouter no longer lists are dropped from the pools before each
    # draw. Off by default: it needs the internet, and the fake pools are not listed anyway.
    check_catalog: bool = False

    # The most hearings that may run at once in this app. A start over the limit is refused at
    # once with a clear message; there is no queue (runner.py).
    max_running_hearings: int = Field(default=3, ge=1)

    @property
    def demo_mode(self) -> bool:
        return self.openrouter_api_key is None or not self.openrouter_api_key.get_secret_value()
