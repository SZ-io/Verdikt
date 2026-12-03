"""The hearing engine: run one hearing of the case, from a drawn lineup to the count.

The package is split by job:

- records.py: the record of a hearing (HearingResult, SpeakerRecord, AttemptRecord, ...).
- events.py: the events reported while it runs (HearingEvent and its kinds).
- engine.py: run_hearing, which runs the case pack's sequence and builds the record.

Import from the package (`from verdikt.hearing import run_hearing`); the files are details.
"""

from verdikt.hearing.engine import (
    MAX_MODELS_PER_SPEAKER,
    UNREADABLE_AFTER_REPAIR,
    judge_argument_order,
    run_hearing,
)
from verdikt.hearing.events import (
    ArgumentDone,
    AttemptFailed,
    AttemptFinished,
    AttemptStarted,
    CountReady,
    HearingEvent,
    HearingFailed,
    HearingFinished,
    HearingStarted,
    RepairRequested,
    RulingDone,
    Switched,
    TextPiece,
)
from verdikt.hearing.records import (
    AttemptRecord,
    FailureReason,
    HearingFailure,
    HearingResult,
    HearingStatus,
    Outcome,
    Purpose,
    Role,
    SpeakerRecord,
    SpeakerStatus,
    SwitchRecord,
    UsageRecord,
)

__all__ = [
    "ArgumentDone",
    "AttemptFailed",
    "AttemptFinished",
    "AttemptRecord",
    "AttemptStarted",
    "CountReady",
    "FailureReason",
    "HearingEvent",
    "HearingFailed",
    "HearingFailure",
    "HearingFinished",
    "HearingResult",
    "HearingStarted",
    "HearingStatus",
    "MAX_MODELS_PER_SPEAKER",
    "Outcome",
    "Purpose",
    "RepairRequested",
    "Role",
    "RulingDone",
    "SpeakerRecord",
    "SpeakerStatus",
    "SwitchRecord",
    "Switched",
    "TextPiece",
    "UNREADABLE_AFTER_REPAIR",
    "UsageRecord",
    "judge_argument_order",
    "run_hearing",
]
