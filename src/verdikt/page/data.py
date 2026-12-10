"""The page data: everything about the case that the hearing page shows, built on the server.

The template draws the cards from it, and the same dict goes into the page as one JSON block
for the scripts, so the two can never disagree. Nothing here comes from a hearing's events:
models, text, verdicts and usage reach the page only through the event stream.
"""

from dataclasses import asdict
from pathlib import Path
from typing import Any

from verdikt.answers import COUNT_LABEL
from verdikt.case import CASE, Case
from verdikt.config import Settings
from verdikt.labels import LABELS, Labels
from verdikt.outputs import ADVOCATE_FORMAT, JUDGE_FORMAT, OutputFormat
from verdikt.page.avatars import AVATARS_DIR, find_avatar, initials_for

JUDGE_SIDE = "judge"  # the side of a judge's card; an advocate's side is its seat
# The speaker filter (#73): Everyone first, then one filter per seat, then the judges.
FILTER_EVERYONE = "everyone"
FILTER_JUDGES = "judges"


def _headings(fmt: OutputFormat) -> list[dict[str, Any]]:
    return [
        {"key": section.key, "label": section.label, "is_list": section.is_list}
        for section in fmt.sections
    ]


def _speakers(case: Case, labels: Labels, avatars_dir: Path) -> list[dict[str, Any]]:
    """Every speaker in the case's order: the advocates grouped by seat, then the judges."""
    speakers = []
    for seat in case.seats:
        for rep in case.representatives_for(seat):
            speakers.append(
                {
                    "key": rep.key,
                    "name": rep.name,
                    "side": seat.value,
                    "role_line": rep.role_line,
                    "initials": initials_for(rep.name),
                    "avatar": find_avatar(rep.key, avatars_dir),
                }
            )
    for judge in case.judges:
        speakers.append(
            {
                "key": judge.key,
                "name": judge.label,
                "side": JUDGE_SIDE,
                "role_line": f"{labels.judge_subtitle} {judge.thinker}",
                "initials": initials_for(judge.label, judge=True),
                "avatar": find_avatar(judge.key, avatars_dir),
            }
        )
    return speakers


def build_page_data(
    hearing_id: str,
    settings: Settings,
    *,
    case: Case = CASE,
    labels: Labels = LABELS,
    avatars_dir: Path = AVATARS_DIR,
) -> dict[str, Any]:
    """The data of one hearing's page, as plain JSON-ready values."""
    return {
        "hearing_id": hearing_id,
        "events_url": f"/hearings/{hearing_id}/events",
        "export_url": f"/hearings/{hearing_id}/export.json",
        "demo": settings.demo_mode,
        "speakers": _speakers(case, labels, avatars_dir),
        "seats": [seat.value for seat in case.seats],
        "filters": [FILTER_EVERYONE, *(seat.value for seat in case.seats), FILTER_JUDGES],
        "headings": {"argument": _headings(ADVOCATE_FORMAT), "ruling": _headings(JUDGE_FORMAT)},
        "count_label": COUNT_LABEL,
        "words": asdict(labels),
    }


def build_message_data(title: str, body: str) -> dict[str, Any]:
    """The data of a page with only a message (message.html): a heading, why, the way home."""
    return {"title": title, "body": body, "home_url": "/"}


def not_found_text(*, saved: bool, labels: Labels = LABELS) -> str:
    """Why the id is unknown: saved is True when storage is on (every ended hearing is saved),
    False when it is off or error (hearings live in memory only). The events and export
    routes' 404 message is this same text, so the page and the API never differ."""
    return labels.not_found_body_saved if saved else labels.not_found_body


def build_not_found_data(*, saved: bool, labels: Labels = LABELS) -> dict[str, Any]:
    """The not-found page's data: its heading, the explanation for the storage state, and the
    way home."""
    return build_message_data(labels.not_found_title, not_found_text(saved=saved, labels=labels))
