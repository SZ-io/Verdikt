"""The home page's start data (#76): what the start form shows and its script needs.

The template draws the form from it, and the same dict goes into the page as one JSON block for
the script, as on the hearing page. Visitors choose the mode only, never a model, so no model id
is in it.
"""

from dataclasses import asdict
from typing import Any

from verdikt.config import HearingMode, Settings
from verdikt.labels import LABELS, Labels

START_URL = "/hearings"


def _modes(labels: Labels) -> list[dict[str, str]]:
    """Each mode with its name and one-line hint, in HearingMode's order."""
    return [
        {
            "value": mode.value,
            "label": getattr(labels, f"mode_{mode.value}"),
            "hint": getattr(labels, f"mode_{mode.value}_hint"),
        }
        for mode in HearingMode
    ]


def build_start_data(settings: Settings, *, labels: Labels = LABELS) -> dict[str, Any]:
    """The start form's data: the modes, the default mode (HEARING_MODE), the start URL and the
    page words."""
    return {
        "modes": _modes(labels),
        "default_mode": settings.hearing_mode.value,
        "start_url": START_URL,
        "words": asdict(labels),
    }
