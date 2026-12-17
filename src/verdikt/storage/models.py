"""The one table: hearings, one row per ended hearing (design D2 of the save-hearings change).

The column names are fixed: #84 and #85 read them. Each column's SQL type is written out, so
the table is the same on SQLite (local runs and tests) and Postgres (production).

events and result are JSON stored as text, exactly as Pydantic wrote them, so loading is
model_validate_json on the same bytes the live stream sent (design D3). ruling_counts is a
small JSON object for the past hearings page: verdict names are its keys, never column names.

The table is created with create_all at startup, which never alters an existing table. A later
column is added by hand, as docs/adr/0011-saving-hearings.md describes, and STORAGE_VERSION
goes up when the meaning of a column changes.
"""

from datetime import datetime

from sqlalchemy import JSON, BigInteger, Boolean, Column, DateTime, Float, Integer, String, Text
from sqlmodel import Field, SQLModel

STORAGE_VERSION = 1


class HearingRow(SQLModel, table=True):
    __tablename__ = "hearings"

    # uuid4().hex, the runner's id.
    id: str = Field(sa_column=Column(String(32), primary_key=True))
    # UTC. SQLite keeps no time zone, so the store reads these back as UTC.
    created_at: datetime = Field(sa_column=Column(DateTime(timezone=True), nullable=False))
    ended_at: datetime = Field(sa_column=Column(DateTime(timezone=True), nullable=False))
    # finished, failed, crashed or stopped.
    state: str = Field(sa_column=Column(String(16), nullable=False))
    # multi or single.
    mode: str = Field(sa_column=Column(String(16), nullable=False))
    # BIGINT: seeds go up to 2**32 - 1, more than a Postgres INTEGER holds.
    seed: int = Field(sa_column=Column(BigInteger, nullable=False))
    prompt_version: str = Field(sa_column=Column(String, nullable=False))
    case_id: str = Field(sa_column=Column(String, nullable=False))
    # True exactly when the hearing is offline: the fake client gave every answer (ADR 0012).
    simulated: bool = Field(sa_column=Column(Boolean, nullable=False))
    # From the result; empty for a crashed or stopped hearing, which has none.
    total_input_tokens: int | None = Field(default=None, sa_column=Column(Integer))
    total_output_tokens: int | None = Field(default=None, sa_column=Column(Integer))
    total_cost_usd: float | None = Field(default=None, sa_column=Column(Float))
    cost_complete: bool | None = Field(default=None, sa_column=Column(Boolean))
    # {"JUSTIFIED": 2, "NOT JUSTIFIED": 1, "not given": 0}, from the result's count; empty
    # when there is no count (a failed, crashed or stopped hearing). none_as_null: without it,
    # SQLAlchemy saves None as the JSON text 'null', not SQL NULL.
    ruling_counts: dict[str, int] | None = Field(
        default=None, sa_column=Column(JSON(none_as_null=True))
    )
    event_count: int = Field(sa_column=Column(Integer, nullable=False))
    # A JSON array of every event, each exactly as the live stream sent it.
    events: str = Field(sa_column=Column(Text, nullable=False))
    # The HearingResult's JSON; empty for a crashed or stopped hearing.
    result: str | None = Field(default=None, sa_column=Column(Text))
    storage_version: int = Field(default=STORAGE_VERSION, sa_column=Column(Integer, nullable=False))
