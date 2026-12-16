"""Settings read from environment variables (or a local .env file).

Every setting has a safe default, so the app starts with no configuration at all.
"""

from enum import StrEnum

from pydantic import Field, SecretStr, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

# Single-model mode needs the chosen model plus at least one spare (lineup's MIN_SPARES = 1).
# It lives here, not in lineup, because config imports nothing from the app; lineup imports it.
MIN_SINGLE_MODELS = 2


class HearingMode(StrEnum):
    """How models are given out in a hearing (a lecturer requirement)."""

    MULTI = "multi"  # every speaker gets a different model
    SINGLE = "single"  # all seven speakers use one model


class HearingKind(StrEnum):
    """Who answers in a hearing. Set when it starts; it never changes."""

    REAL = "real"  # real models, paid for with the OpenRouter key
    OFFLINE = "offline"  # ready-made text from the fake client: no AI, no network, no cost


class Settings(BaseSettings):
    # env_ignore_empty: a variable left empty (as in .env.example) means "use the default".
    model_config = SettingsConfigDict(env_file=".env", extra="ignore", env_ignore_empty=True)

    # The OpenRouter key. SecretStr hides it when settings are printed or logged.
    # Missing or empty means only offline hearings can run: ready-made text, no internet, no cost.
    openrouter_api_key: SecretStr | None = None

    # Candidate models for one hearing, as "family/model" ids. Each hearing draws the judges
    # from the first pool and the representatives from the second; the rest are spares.
    # Set them as JSON lists, e.g. JUDGE_MODELS='["vendor/model-a", "vendor/model-b"]'.
    # The defaults are made-up names (MADE_UP_PREFIX), for offline hearings; while any list holds
    # one, real hearings are not open.
    judge_models: list[str] = [f"fake/judge-model-{i}" for i in range(1, 6)]
    representative_models: list[str] = [f"fake/rep-model-{i}" for i in range(1, 8)]

    # When on, no two models in a lineup may come from the same family (the part of the id
    # before the "/", usually the company). Off for the fake pools, which share one family.
    require_distinct_families: bool = False

    # The mode a hearing runs in when none is chosen for it: "multi" or "single".
    hearing_mode: HearingMode = HearingMode.MULTI

    # Single-model mode: the models one hearing may use, in order. The first is the default
    # model; when a speaker's model fails, that speaker moves to the next one in the list.
    # Set as a JSON list, like the pools. The defaults are made-up names, as above.
    # At least MIN_SINGLE_MODELS different ids, so the app refuses a bad list at startup (B87).
    single_models: list[str] = ["fake/single-model-1", "fake/single-model-2"]

    # When on, models that OpenRouter no longer lists are dropped from the pools before each
    # draw. Off by default: it needs the internet, and the fake pools are not listed anyway.
    check_catalog: bool = False

    # The most hearings of one kind (real, offline) that may run at once in this app. A start
    # over the limit is refused at once with a clear message; there is no queue (runner.py).
    max_running_hearings: int = Field(default=3, ge=1)

    # The credit, in US dollars, that the key must still have for each real hearing: the one
    # being started and every one already running (real.py). allow_inf_nan=False: see demo_pace_s.
    min_credit_per_hearing_usd: float = Field(default=1.0, gt=0, allow_inf_nan=False)

    # Offline hearings only: seconds the fake client waits between the pieces of text it hands
    # out, so one can be watched as it streams. 0 (no pause) by default, so tests and local
    # runs stay instant; the Docker image sets 0.1 (a hearing of about 14 s). The real client is
    # never paced. At most 1 s: slower is a typo, and a hearing holds a running slot throughout.
    # allow_inf_nan=False: "nan" would pass ge and le, since every comparison with it is false.
    demo_pace_s: float = Field(default=0.0, ge=0, le=1, allow_inf_nan=False)

    # Where ended hearings are saved (step 9, the storage package). Missing or empty means
    # storage is off: nothing is saved and the app works exactly as without it. A postgres://
    # or postgresql:// URL is used with the psycopg driver; locally, e.g. sqlite:///verdikt.db.
    # SecretStr, because a Postgres URL holds a password: it is never printed or logged.
    database_url: SecretStr | None = None

    @field_validator("single_models")
    @classmethod
    def _enough_different_single_models(cls, value: list[str]) -> list[str]:
        """Refuse fewer than MIN_SINGLE_MODELS different ids; a repeated id counts once."""
        different = len(set(value))
        if different < MIN_SINGLE_MODELS:
            raise ValueError(
                f"SINGLE_MODELS has {different} different model(s); it needs at least "
                f"{MIN_SINGLE_MODELS} different models (1 for the hearing + 1 spare)."
            )
        return value

    @property
    def demo_mode(self) -> bool:
        return self.openrouter_api_key is None or not self.openrouter_api_key.get_secret_value()


# Every made-up model name starts with this. No real model id on OpenRouter does.
MADE_UP_PREFIX = "fake/"

MODEL_LISTS = ("judge_models", "representative_models", "single_models")


def offline_settings(settings: Settings) -> Settings:
    """The settings of offline hearings: the same, but with every model setting at its default.

    Without this, real model names set for real hearings would show up in offline ones, and
    REQUIRE_DISTINCT_FAMILIES would refuse the made-up names, which share one family.
    """
    names = (*MODEL_LISTS, "require_distinct_families", "check_catalog")
    fields = Settings.model_fields
    defaults = {name: fields[name].get_default(call_default_factory=True) for name in names}
    return settings.model_copy(update=defaults)
