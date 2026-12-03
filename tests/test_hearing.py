"""The hearing engine (hearing.py): order, isolation, repairs, spares, stops, record, events.

Every model failure is scripted with the fake client; nothing here reaches the network.
"""

from pydantic import TypeAdapter

from verdikt.answers import count_verdicts, parse
from verdikt.case import CASE
from verdikt.config import HearingMode
from verdikt.hearing import (
    MAX_MODELS_PER_SPEAKER,
    AttemptRecord,
    HearingEvent,
    HearingResult,
    HearingStatus,
    Outcome,
    Purpose,
    Role,
    SpeakerRecord,
    SpeakerStatus,
    SwitchRecord,
    TextPiece,
)
from verdikt.llm import FailureKind
from verdikt.outputs import JUDGE_FORMAT

RULING = """Verdict: NOT JUSTIFIED
Main principle: No private person may execute another.
Reasons:
1. There was no trial.
2. She was not attacking.
Strongest objection: The danger was great. It was not immediate.
Doubt: Whether any lawful authority was left."""

# --- Records and events --------------------------------------------------------------------


def test_the_cap_is_two_models():
    assert MAX_MODELS_PER_SPEAKER == 2


def sample_result() -> HearingResult:
    ruling = parse(JUDGE_FORMAT, RULING)
    judge = CASE.judges[0].key
    return HearingResult(
        status=HearingStatus.FINISHED,
        case_id=CASE.charge_sheet.case_id,
        mode=HearingMode.SINGLE,
        seed=7,
        prompt_version="v6",
        switches=(SwitchRecord(speaker_key=judge, old_model="a/1", new_model="b/2", reason="x"),),
        single_model_with_substitution=True,
        speakers=(
            SpeakerRecord(
                key=judge,
                role=Role.JUDGE,
                starting_model="a/1",
                final_model="b/2",
                status=SpeakerStatus.GIVEN,
                attempts=(
                    AttemptRecord(
                        number=1,
                        model="a/1",
                        purpose=Purpose.FIRST,
                        outcome=Outcome.CALL_FAILED,
                        failure_kind=FailureKind.PROVIDER,
                        error="a/1: failed",
                        usage=None,
                        latency_s=0.5,
                    ),
                    AttemptRecord(
                        number=2,
                        model="b/2",
                        purpose=Purpose.FIRST,
                        outcome=Outcome.OK,
                        text=RULING,
                        latency_s=0.5,
                    ),
                ),
                raw_text=RULING,
                result=ruling,
                argument_order=tuple(rep.key for rep in CASE.representatives),
                cost_complete=False,
            ),
        ),
        count=count_verdicts([ruling, None]),
        total_input_tokens=0,
        total_output_tokens=0,
        total_cost_usd=0.0,
        cost_complete=False,
    )


def test_a_record_round_trips_through_plain_data():
    result = sample_result()

    assert HearingResult.model_validate(result.model_dump()) == result
    assert HearingResult.model_validate_json(result.model_dump_json()) == result


def test_an_event_is_read_back_by_its_type():
    adapter = TypeAdapter(HearingEvent)
    event = TextPiece(speaker_key="x", attempt=2, text="Hello")

    assert adapter.validate_python(event.model_dump()) == event
