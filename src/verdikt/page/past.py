"""The past hearings page's data (#85): the page check, each row's text, and the page data.

Built on the server only: the page has no script. The rows come from the store's summaries
(verdikt.storage.HearingSummary), taken here through the small SavedSummary protocol, so this
package never imports the storage package.

The count and the money are written exactly as the hearing page's view.js writes them; the
shared fixture tests/data/count-wording.json checks both languages against the same text.
"""

import re
from collections.abc import Iterable, Sequence
from datetime import UTC, datetime
from decimal import ROUND_HALF_UP, Decimal
from enum import StrEnum
from typing import Any, Protocol

from verdikt.answers import COUNT_LABEL
from verdikt.case import CASE
from verdikt.labels import LABELS, Labels

PAST_URL = "/hearings"
PAGE_SIZE = 20  # hearings on one page
# The highest page number checked against the store: 20,000 hearings, far more than this course
# site will have; it only keeps the offset small. A higher number is "no hearings on this page"
# without asking the store (design D2).
MAX_PAGE = 1000
# Digits only, no sign, no leading zero, at most 4 digits: int() never sees a long string.
_PAGE = re.compile(r"[1-9][0-9]{0,3}")


class PastKind(StrEnum):
    """What the past hearings page shows."""

    LIST = "list"  # a table of saved hearings
    EMPTY = "empty"  # storage on, nothing saved yet
    OUT_OF_RANGE = "out_of_range"  # a bad page number, or a page past the end
    UNAVAILABLE = "unavailable"  # storage off or error: one shared message (owner's decision)


class SavedSummary(Protocol):
    """What a row needs from a saved hearing's summary (verdikt.storage.HearingSummary)."""

    id: str
    created_at: datetime
    state: str  # an end state's value: finished, failed, crashed or stopped
    mode: str  # multi or single
    simulated: bool
    total_cost_usd: float | None
    cost_complete: bool | None
    counts: dict[str, int] | None
    not_given: int | None


def parse_page(raw: str | None) -> int | None:
    """The page number asked for: 1 when there is none, None when it isn't one this list can
    have (not 1 to MAX_PAGE, written with digits only and no leading zero). Checked before the
    store is asked (design D2)."""
    if raw is None:
        return 1
    if not _PAGE.fullmatch(raw):
        return None
    page = int(raw)
    return page if page <= MAX_PAGE else None


def page_url(page: int) -> str:
    """Page 1 is the list's own URL; every other page has ?page=N."""
    return PAST_URL if page == 1 else f"{PAST_URL}?page={page}"


def money(usd: float) -> str:
    """A cost as view.js's money() writes it: $ and 2 decimals, or 4 below one cent.

    JavaScript's toFixed rounds an exact half up, where Python's format rounds it to even
    (0.125 gives 0.13 in JavaScript, 0.12 in Python), so the exact value is rounded half up.
    """
    places = 4 if 0 < usd < 0.01 else 2
    rounded = Decimal(usd).quantize(Decimal(1).scaleb(-places), rounding=ROUND_HALF_UP)
    return f"${rounded}"


def count_text(
    counts: dict[str, int] | None,
    not_given: int | None,
    *,
    labels: Labels = LABELS,
    verdicts: Sequence[str] = CASE.charge_sheet.allowed_verdicts,
) -> str:
    """The count as the hearing page writes it ("2 justified, 1 not justified, 0 not given"),
    the verdicts in the case's order; "no count" when the hearing has none."""
    if counts is None:
        return labels.past_no_count
    parts = [f"{counts.get(verdict, 0)} {verdict.lower()}" for verdict in verdicts]
    parts.append(f"{not_given or 0} {labels.count_not_given}")
    return ", ".join(parts)


def kind_text(summary: SavedSummary, *, labels: Labels = LABELS) -> str:
    """ "Offline", or "Real" with the mode's name. From the row's own simulated flag, which is
    true for every offline hearing, also one saved before there were two kinds."""
    if summary.simulated:
        return labels.past_kind_offline
    return labels.past_kind_real.format(mode=getattr(labels, f"mode_{summary.mode}"))


def cost_text(summary: SavedSummary, *, labels: Labels = LABELS) -> str:
    """The row's own simulated flag first (never today's settings), then the total in the
    hearing page's money format, marked partial when a call's cost is unknown."""
    if summary.simulated:
        return labels.past_cost_offline
    if summary.total_cost_usd is None:
        return labels.past_cost_none
    cost = money(summary.total_cost_usd)
    if summary.cost_complete is False:
        return labels.past_cost_partial.format(cost=cost)
    return cost


def started_text(moment: datetime) -> tuple[str, str]:
    """The start time in UTC: what the row shows (with the year, 24-hour) and the time
    element's datetime value."""
    utc = moment.astimezone(UTC)
    return utc.strftime("%Y-%m-%d %H:%M"), utc.isoformat(timespec="seconds")


def _row(summary: SavedSummary, labels: Labels) -> dict[str, str]:
    started, iso = started_text(summary.created_at)
    return {
        "url": f"{PAST_URL}/{summary.id}",
        "started": started,
        "datetime": iso,
        "open_label": labels.past_open_label.format(started=started),
        "kind": kind_text(summary, labels=labels),
        "state": getattr(labels, f"run_state_{summary.state}"),
        "state_key": str(summary.state),
        "count": count_text(summary.counts, summary.not_given, labels=labels),
        "cost": cost_text(summary, labels=labels),
    }


def _message(kind: PastKind, labels: Labels) -> dict[str, str | None] | None:
    """The message shown instead of the table. Every state links back to the case at the top
    and the bottom of the page (the template); only "no hearings on this page" has a link of its
    own, to the first page."""
    link_url = link_label = None
    if kind is PastKind.EMPTY:
        title, body = labels.past_empty_title, labels.past_empty_body
    elif kind is PastKind.OUT_OF_RANGE:
        title, body = labels.past_out_of_range_title, labels.past_out_of_range_body
        link_url, link_label = PAST_URL, labels.past_first_page
    elif kind is PastKind.UNAVAILABLE:
        title, body = labels.past_unavailable_title, labels.past_unavailable_body
    else:
        return None
    return {"title": title, "body": body, "link_url": link_url, "link_label": link_label}


def build_past_data(
    kind: PastKind,
    *,
    rows: Iterable[SavedSummary] = (),
    page: int = 1,
    has_older: bool = False,
    labels: Labels = LABELS,
) -> dict[str, Any]:
    """The past hearings page's data: the rows as text, the paging links and the message.

    `rows` are the hearings to draw (at most PAGE_SIZE); `has_older` says whether an older
    hearing exists after them. Holds no seed, no model id and no database detail.
    """
    listed = kind is PastKind.LIST
    return {
        "kind": kind.value,
        "count_label": COUNT_LABEL,
        "rows": [_row(row, labels) for row in rows] if listed else [],
        "page": page,
        "newer_url": page_url(page - 1) if listed and page > 1 else None,
        "older_url": page_url(page + 1) if listed and has_older else None,
        "message": _message(kind, labels),
    }
