"""The database URL and the engine: the only place that turns DATABASE_URL into a connection.

A postgres:// or postgresql:// URL is used with psycopg 3 (postgresql+psycopg); a SQLite file
URL is used as it is. Anything else is refused with a message that names only the scheme.

The URL can hold a password, so it is never logged as given: hidden_url gives the form that may
appear in a message, and redact takes the URL and its password out of any error text.
"""

import re
from typing import Any
from urllib.parse import quote, quote_plus

from sqlalchemy import Engine, create_engine
from sqlalchemy.engine import URL, make_url

# Every way a save can wait is bounded by about this many seconds: opening a connection,
# waiting for one from the pool, a statement on Postgres, a locked file on SQLite (design D6).
TIMEOUT_S = 5

POSTGRES_DRIVER = "postgresql+psycopg"
_POSTGRES_NAMES = {"postgres", "postgresql", POSTGRES_DRIVER}
_SQLITE_NAMES = {"sqlite", "sqlite+pysqlite"}

HIDDEN = "***"
UNREADABLE_URL = "(a DATABASE_URL that could not be read)"

# The password in anything shaped like scheme://user:password@host, for text make_url refuses.
_PASSWORD_IN_TEXT = re.compile(r"//[^/:@\s]*:([^@\s]+)@")


class UnsupportedDatabase(ValueError):
    """The URL names a database this app does not save to. The message holds no password."""


def engine_url(raw: str) -> URL:
    """The URL to connect with: Postgres with the psycopg driver, or a SQLite file.

    Raises sqlalchemy's ArgumentError for text that is not a URL, and UnsupportedDatabase for
    any other database, an explicit other Postgres driver, or an in-memory SQLite database
    (which would save nothing, and is a separate database in every thread).
    """
    url = make_url(raw)
    if url.drivername in ("postgres", "postgresql"):
        # URL.set keeps the user, the password, host, port, database and query exactly.
        return url.set(drivername=POSTGRES_DRIVER)
    if url.drivername == POSTGRES_DRIVER:
        return url
    if url.drivername in _SQLITE_NAMES:
        if not url.database or url.database == ":memory:":
            raise UnsupportedDatabase(
                "DATABASE_URL names an in-memory SQLite database, which saves nothing; "
                "use a file, e.g. sqlite:///verdikt.db."
            )
        return url
    raise UnsupportedDatabase(
        f"DATABASE_URL uses {url.drivername!r}; only Postgres (postgres://, postgresql://) "
        "and SQLite files (sqlite:///path) are supported."
    )


def engine_options(url: URL) -> dict[str, Any]:
    """The create_engine arguments for this URL (design D6): no SQL in the logs, a check that a
    pooled connection is still alive, and every wait bounded by TIMEOUT_S."""
    options: dict[str, Any] = {"echo": False, "pool_pre_ping": True, "pool_timeout": TIMEOUT_S}
    if url.get_backend_name() == "sqlite":
        # The engine is used from worker threads (asyncio.to_thread); "timeout" is how long
        # to wait for a locked file.
        options["connect_args"] = {"check_same_thread": False, "timeout": TIMEOUT_S}
    else:
        options["connect_args"] = {
            "connect_timeout": TIMEOUT_S,
            "options": f"-c statement_timeout={TIMEOUT_S * 1000}",
        }
    return options


def make_engine(url: URL) -> Engine:
    """An engine for the URL from engine_url. Connects to nothing until it is used."""
    return create_engine(url, **engine_options(url))


def hidden_url(raw: str) -> str:
    """The URL with its password hidden: the only form of it that may appear in a message."""
    try:
        return make_url(raw).render_as_string(hide_password=True)
    except Exception:
        return UNREADABLE_URL


def _password(raw: str) -> str | None:
    try:
        return make_url(raw).password
    except Exception:
        match = _PASSWORD_IN_TEXT.search(raw)
        return match.group(1) if match else None


def redact(text: str, raw: str) -> str:
    """The text with the raw URL, its password and the password's URL-quoted forms hidden."""
    secrets = {raw}
    password = _password(raw)
    if password:
        secrets |= {password, quote(password, safe=""), quote_plus(password)}
    # Longest first, so the whole URL goes before the password inside it.
    for secret in sorted(secrets, key=len, reverse=True):
        text = text.replace(secret, HIDDEN)
    return text
