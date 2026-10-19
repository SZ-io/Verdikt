"""Settings read from environment variables (or a local .env file).

Every setting has a safe default, so the app starts with no configuration at all.
"""

from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    # The OpenRouter key. SecretStr hides it when settings are printed or logged.
    # Missing or empty means demo mode: simulated answers, no internet, no cost.
    openrouter_api_key: SecretStr | None = None

    @property
    def demo_mode(self) -> bool:
        return self.openrouter_api_key is None or not self.openrouter_api_key.get_secret_value()
