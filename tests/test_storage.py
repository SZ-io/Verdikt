"""Saving ended hearings (the storage package, issue #83): the setting, the URL, the table, the
store's save and load, and secrets.

Every test uses SQLite in tmp_path. No test makes a Postgres engine connect: psycopg connects
through its own C library, which the no_network fixture in conftest.py cannot block.
"""

import re
from pathlib import Path
from urllib.parse import quote, quote_plus

import pytest
from conftest import CLEARED_SETTINGS
from pydantic import SecretStr
from sqlalchemy.exc import ArgumentError

from verdikt.config import Settings
from verdikt.storage import (
    HIDDEN,
    POSTGRES_DRIVER,
    TIMEOUT_S,
    UnsupportedDatabase,
    engine_options,
    engine_url,
    hidden_url,
    make_engine,
    redact,
)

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


# --- The URL and the engine (design D6) --------------------------------------------------------


@pytest.mark.parametrize(
    "raw",
    [
        "postgres://db.example:5432/verdikt?sslmode=require",
        "postgresql://db.example:5432/verdikt?sslmode=require",
    ],
)
def test_both_postgres_forms_use_psycopg_and_keep_the_rest(raw):
    url = engine_url(raw)

    assert url.drivername == POSTGRES_DRIVER
    assert (url.host, url.port, url.database) == ("db.example", 5432, "verdikt")
    assert dict(url.query) == {"sslmode": "require"}


def test_the_password_survives_the_mapping():
    password = FAKE_PASSWORD + "@/:"  # characters that must be quoted in a URL
    raw = "postgresql://user:" + quote(password, safe="") + "@db.example/verdikt"

    url = engine_url(raw)

    assert url.password == password
    assert url.username == "user"


@pytest.mark.parametrize(
    "raw", ["postgresql+psycopg://db.example/verdikt", "sqlite:///some/dir/v.db"]
)
def test_other_supported_urls_are_left_alone(raw):
    assert engine_url(raw).render_as_string(hide_password=False) == raw


@pytest.mark.parametrize(
    "raw", ["mysql://db.example/verdikt", "postgresql+psycopg2://db.example/verdikt", "http://x/y"]
)
def test_other_databases_are_refused_by_scheme(raw):
    with pytest.raises(UnsupportedDatabase, match="only Postgres"):
        engine_url(raw)


@pytest.mark.parametrize("raw", ["sqlite://", "sqlite:///:memory:"])
def test_an_in_memory_sqlite_database_is_refused(raw):
    with pytest.raises(UnsupportedDatabase, match="in-memory"):
        engine_url(raw)


@pytest.mark.parametrize("raw", ["garbage text", "postgress//user@host/db", ""])
def test_text_that_is_not_a_url_is_refused(raw):
    with pytest.raises(ArgumentError):
        engine_url(raw)


def test_hidden_url_hides_the_password():
    raw = "postgresql://user:" + FAKE_PASSWORD + "@db.example/verdikt"

    shown = hidden_url(raw)

    assert FAKE_PASSWORD not in shown
    assert shown == "postgresql://user:***@db.example/verdikt"


def test_hidden_url_of_garbage_shows_none_of_it():
    raw = "not a url user:" + FAKE_PASSWORD

    assert FAKE_PASSWORD not in hidden_url(raw)
    assert "not a url" not in hidden_url(raw)


def test_redact_hides_the_url_the_password_and_its_quoted_forms():
    password = FAKE_PASSWORD + "@/ +"
    quoted = quote(password, safe="")
    raw = "postgresql://user:" + quoted + "@db.example/verdikt"
    text = f"failed for {raw}; password {password}; quoted {quoted}; plus {quote_plus(password)}"

    redacted = redact(text, raw)

    assert FAKE_PASSWORD not in redacted
    assert quoted not in redacted
    assert raw not in redacted
    assert redacted.count(HIDDEN) == 4


def test_redact_finds_the_password_in_text_that_is_not_a_url():
    raw = "postgress//user:" + FAKE_PASSWORD + "@db.example/verdikt"  # make_url refuses it

    redacted = redact(f"bad: {FAKE_PASSWORD}", raw)

    assert FAKE_PASSWORD not in redacted


def test_sqlite_engine_options(tmp_path):
    url = engine_url(f"sqlite:///{tmp_path}/v.db")

    engine = make_engine(url)

    assert engine_options(url)["connect_args"] == {"check_same_thread": False, "timeout": TIMEOUT_S}
    assert engine.echo is False
    assert engine.pool._pre_ping is True
    assert engine.pool._timeout == TIMEOUT_S
    engine.dispose()


def test_postgres_engine_options_without_connecting():
    url = engine_url("postgresql://db.example/verdikt")

    engine = make_engine(url)  # creating an engine connects to nothing

    assert engine_options(url)["connect_args"] == {
        "connect_timeout": TIMEOUT_S,
        "options": f"-c statement_timeout={TIMEOUT_S * 1000}",
    }
    assert engine.dialect.driver == "psycopg"
    assert engine.echo is False
    assert engine.pool._pre_ping is True
    assert engine.pool._timeout == TIMEOUT_S
