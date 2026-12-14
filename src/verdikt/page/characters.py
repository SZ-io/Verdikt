"""The Characters page's data (#93): the seven speakers in three groups, each with the words of
its heading, drawn from the one speaker list (page/speakers.py) plus each speaker's public
description from the case.

The groups follow the case's order: one per seat (its heading is the seat's filter word, such as
"Defense"), then the judges ("Judges"). The page has no script and never asks the store.
"""

from dataclasses import asdict
from pathlib import Path
from typing import Any

from verdikt.case import CASE, Case
from verdikt.labels import LABELS, Labels
from verdikt.page.avatars import AVATARS_DIR
from verdikt.page.speakers import JUDGE_SIDE, build_speakers


def build_characters_data(
    *, case: Case = CASE, labels: Labels = LABELS, avatars_dir: Path = AVATARS_DIR
) -> dict[str, Any]:
    """The groups, in order, each with its heading's words key and text and its speakers, every
    speaker carrying its description."""
    descriptions = {rep.key: rep.description for rep in case.representatives}
    descriptions |= {judge.key: judge.description for judge in case.judges}
    words = asdict(labels)
    speakers = build_speakers(case, labels, avatars_dir)

    groups = []
    for side in [*(seat.value for seat in case.seats), JUDGE_SIDE]:
        words_key = f"filter_{side}" if side != JUDGE_SIDE else "filter_judges"
        groups.append(
            {
                "side": side,
                "words_key": words_key,
                "heading": words[words_key],
                "speakers": [
                    {**speaker, "description": descriptions[speaker["key"]]}
                    for speaker in speakers
                    if speaker["side"] == side
                ],
            }
        )
    return {"title": labels.characters_title, "groups": groups}
