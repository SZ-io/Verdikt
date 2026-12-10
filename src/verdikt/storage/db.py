"""The database URL and the engine: the only place that turns DATABASE_URL into a connection.

A postgres:// or postgresql:// URL is used with psycopg 3 (postgresql+psycopg); a SQLite file
URL is used as it is. Anything else is refused with a message that names only the scheme.

The URL can hold a password, so it is never logged as given: hidden_url gives the form that may
appear in a message, and redact takes the URL and its password out of any error text. A password
can sit in two places: after the user name, or in the query (?password=...), so the hidden form
never shows the query at all (B139).
"""

import re
from typing import Any
from urllib.parse import quote, quote_plus, unquote, unquote_plus

from sqlalchemy import Engine, create_engine
from sqlalchemy.engine import URL, make_url

# Every way a save can wait is bounded by about this many seconds: opening a connection,
# waiting for one from the pool, a statement on Postgres, a locked file on SQLite (design D6).
TIMEOUT_S = 5

POSTGRES_DRIVER = "postgresql+psycopg"
_POSTGRES_NAMES = {"postgres", "postgresql", POSTGRES_DRIVER}
_SQLITE_NAMES = {"sqlite", "sqlite+pysqlite"}

HIDDEN = "***"

# The value of a password in the URL's query, in any letter case: ?password=... or &password=...
# (libpq also reads sslpassword, the key file's password).
_QUERY_PASSWORD = re.compile(r"[?&](?:ssl)?password=([^&#]*)", re.IGNORECASE)
UNREADABLE_URL = "(a DATABASE_URL that could not be read)"


class UnsupportedDatabase(ValueError):
    """The URL names a database this app does not save to. The message holds no password."""


def engine_url(raw: str) -> URL:
    """The URL to connect with: Postgres with the psycopg driver, or a SQLite file.

    Raises sqlalchemy's ArgumentError for text that is not a URL, and UnsupportedDatabase for
    any other database, an explicit other Postgres driver, or an in-memory SQLite database
    (which would save nothing, and is a separate database in every thread).
    """
    if _ats_in_authority(raw) > 1:
        # make_url would end the password at its first "@" and take the rest for the host (B136).
        raise UnsupportedDatabase(
            'DATABASE_URL has an unencoded "@" in its user name or password; write it as %40.'
        )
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


def _authority(raw: str) -> tuple[str, str, str] | None:
    """(scheme with its ":", the authority, the rest from the next "/"): the authority is the
    part between "//" and the next "/", where the user, password, host and port are. An "@" in
    the path or the query is not in it (B140). None when the text has no "//"."""
    scheme, sep, rest = raw.partition("//")
    if not sep:
        return None
    authority, slash, path = rest.partition("/")
    return scheme, authority, slash + path


def _ats_in_authority(raw: str) -> int:
    parts = _authority(raw)
    return parts[1].count("@") if parts else 0


def _userinfo(raw: str) -> tuple[str, str, str | None, str] | None:
    """(scheme with its ":", user, password or None, the rest after the host's "@"), split at
    the authority's LAST "@": a password ends there, even when it holds an unencoded "@"
    itself (B136). Also reads text that is not quite a URL ("postgress//..."). None with no
    "//" or no "@" in the authority."""
    parts = _authority(raw)
    if not parts or "@" not in parts[1]:
        return None
    scheme, authority, path = parts
    userinfo, _, host = authority.rpartition("@")
    user, colon, password = userinfo.partition(":")
    return scheme, user, password if colon else None, host + path


def hidden_url(raw: str) -> str:
    """The URL with its password hidden and without its query: the only form of it that may
    appear in a message. The query is left out whole, because it can hold a password too."""
    if _ats_in_authority(raw) > 1:  # make_url would cut the password at its first "@" (B136)
        scheme, user, password, after = _userinfo(raw)
        shown = f":{HIDDEN}" if password is not None else ""
        after = re.split(r"[?#]", after, maxsplit=1)[0]
        return f"{scheme}//{user}{shown}@{after}"
    try:
        return make_url(raw).set(query={}).render_as_string(hide_password=True)
    except Exception:
        return UNREADABLE_URL


def _passwords(raw: str) -> set[str]:
    """Every reading of the URL's password: make_url's, the one up to the authority's last "@",
    and the value of a password key in the query, as written and decoded."""
    found = set()
    try:
        found.add(make_url(raw).password)
    except Exception:
        pass
    parts = _userinfo(raw)
    if parts:
        found.add(parts[2])
    for written in _QUERY_PASSWORD.findall(raw):
        found |= {written, unquote(written), unquote_plus(written)}
    return {password for password in found if password}


def redact(text: str, raw: str) -> str:
    """The text with the raw URL, its password and the password's URL-quoted forms hidden."""
    secrets = {raw}
    for password in _passwords(raw):
        secrets |= {password, quote(password, safe=""), quote_plus(password)}
    # Longest first, so the whole URL goes before the password inside it.
    for secret in sorted(secrets, key=len, reverse=True):
        text = text.replace(secret, HIDDEN)
    return text
