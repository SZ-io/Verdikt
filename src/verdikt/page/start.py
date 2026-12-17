"""The home page's start data (#76, #109): what the two start forms show and their script needs.

The template draws the forms from it, and the same dict goes into the page as one JSON block for
the script, as on the hearing page. Visitors choose the mode only, never a model, so no model id
is in it. Nothing about the key's credit is either: the script asks STATE_URL, which answers with
a state and no amount.
"""

from dataclasses import asdict
from typing import Any

from verdikt.config import HearingMode, Settings
from verdikt.labels import LABELS, Labels

START_URL = "/hearings"
STATE_URL = "/real-hearings"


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
    """The start forms' data: the modes, the default mode (HEARING_MODE), the two URLs, whether
    real hearings are already known to be not open (no key), and the page words."""
    return {
        "modes": _modes(labels),
        "default_mode": settings.hearing_mode.value,
        "start_url": START_URL,
        "state_url": STATE_URL,
        "real_not_open": not settings.has_key,
        "words": asdict(labels),
    }
