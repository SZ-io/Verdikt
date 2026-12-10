"""Saving ended hearings (the storage package, issue #83): the setting, the URL, the table, the
store's save and load, and secrets.

Every test uses SQLite in tmp_path. No test makes a Postgres engine connect: psycopg connects
through its own C library, which the no_network fixture in conftest.py cannot block.
"""

import re
from pathlib import Path

from conftest import CLEARED_SETTINGS
from pydantic import SecretStr

from verdikt.config import Settings

ROOT = Path(__file__).parents[1]

# A password built from parts, so no URL with a password is written in the repo (gitleaks).
FAKE_PASSWORD = "fake-" + "pw" * 4 + "-7Q"


# --- The setting (design D7) -------------------------------------------------------------------


def test_database_url_defaults_to_none():
    assert Settings(_env_file=None).database_url is None


def test_an_empty_database_url_counts_as_unset(monkeypatch):
    monkeypatch.setenv("DATABASE_URL", "")

    assert Settings(_env_file=None).database_url is None


def test_database_url_is_a_secret(tmp_path):
    url = f"sqlite:///{tmp_path}/v.db"

    settings = Settings(_env_file=None, database_url=url)

    assert isinstance(settings.database_url, SecretStr)
    assert settings.database_url.get_secret_value() == url


def test_printing_the_settings_hides_the_url():
    url = "sqlite://user:" + FAKE_PASSWORD + "@/v.db"

    settings = Settings(_env_file=None, database_url=url)

    assert FAKE_PASSWORD not in repr(settings)
    assert FAKE_PASSWORD not in str(settings)
    assert url not in repr(settings)


def test_conftest_clears_database_url():
    assert "DATABASE_URL" in CLEARED_SETTINGS


def test_cis_junk_database_url_can_never_reach_a_network():
    """CI's junk value must not be a Postgres URL: psycopg would get past the network block."""
    ci = (ROOT / ".github" / "workflows" / "ci.yml").read_text(encoding="utf-8")

    values = re.findall(r"^\s*DATABASE_URL:\s*(\S+)\s*$", ci, flags=re.MULTILINE)

    assert values == ["junk-database-url-for-ci"]
    assert "://" not in values[0]
