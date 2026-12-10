"""Save every hearing that ends to a database (step 9, issue #83).

Saving is optional: with no DATABASE_URL, storage is off and the app works exactly as without
it. The package is split by job:

- db.py: the URL (postgres:// mapped to psycopg), the engine, and hiding the password.

Only this package imports sqlmodel or sqlalchemy. Import from the package
(`from verdikt.storage import engine_url`).
"""

from verdikt.storage.db import (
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

__all__ = [
    "HIDDEN",
    "POSTGRES_DRIVER",
    "TIMEOUT_S",
    "UnsupportedDatabase",
    "engine_options",
    "engine_url",
    "hidden_url",
    "make_engine",
    "redact",
]
