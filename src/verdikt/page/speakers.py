"""The one speaker list (#93): the hearing page's cards, the home page's portrait row and the
Characters page all draw their speakers from build_speakers, so the three can never disagree.

Each speaker is a plain dict with six fields: key, name, side, role line, initials and avatar.
The Characters page adds each speaker's description on top (page/characters.py); the hearing
page's data keeps these six fields only.
"""

from pathlib import Path
from typing import Any

from verdikt.case import CASE, Case
from verdikt.labels import LABELS, Labels
from verdikt.page.avatars import AVATARS_DIR, find_avatar, initials_for

JUDGE_SIDE = "judge"  # the side of a judge's card; an advocate's side is its seat


def build_speakers(
    case: Case = CASE, labels: Labels = LABELS, avatars_dir: Path = AVATARS_DIR
) -> list[dict[str, Any]]:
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
