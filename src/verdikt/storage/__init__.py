"""Save every hearing that ends to a database (step 9, issue #83).

Saving is optional: with no DATABASE_URL, storage is off and the app works exactly as without
it. The package is split by job:

- db.py: the URL (postgres:// mapped to psycopg), the engine, and hiding the password.
- models.py: HearingRow, the one table (hearings), and STORAGE_VERSION.
- store.py: HearingStore (save, load, find, summaries, close), the row built from an ended
  hearing, what load gives back (SavedHearing), a listed hearing's summary (HearingSummary),
  the errors of find and summaries (UnreadableHearing, StorageUnavailable), and open_store,
  which decides the storage state at startup.

The runner hands each ended hearing over as an EndedHearing and never imports this package;
the app's lifespan (main.py) opens the store and gives it to the runner.

Only this package imports sqlmodel or sqlalchemy. Import from the package
(`from verdikt.storage import open_store`).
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
from verdikt.storage.models import STORAGE_VERSION, HearingRow
from verdikt.storage.store import (
    EventLog,
    HearingStore,
    HearingSummary,
    SavedHearing,
    StorageState,
    StorageUnavailable,
    UnreadableHearing,
    open_store,
    row_from,
)

__all__ = [
    "HIDDEN",
    "POSTGRES_DRIVER",
    "STORAGE_VERSION",
    "TIMEOUT_S",
    "EventLog",
    "HearingRow",
    "HearingStore",
    "HearingSummary",
    "SavedHearing",
    "StorageState",
    "StorageUnavailable",
    "UnreadableHearing",
    "UnsupportedDatabase",
    "engine_options",
    "engine_url",
    "hidden_url",
    "make_engine",
    "open_store",
    "redact",
    "row_from",
]
