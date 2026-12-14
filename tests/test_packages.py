"""The packages split by job (#61, #62) keep every public name of the single-file modules they
replaced, so `from verdikt.llm import ...` and the others keep working."""

import importlib

import pytest

import verdikt.lineup
import verdikt.llm.catalog

# Every public name the modules llm.py, lineup.py, hearing.py, prompts.py and answers.py defined
# before the split.
OLD_PUBLIC_NAMES = {
    "verdikt.llm": [
        "Answer",
        "Fail",
        "FailureKind",
        "FakeClient",
        "Hold",
        "LLMClient",
        "LLMError",
        "Message",
        "OPENROUTER_MODELS_URL",
        "OPENROUTER_URL",
        "OpenRouterClient",
        "Reply",
        "SIMULATED_MARKER",
        "Step",
        "Usage",
        "fetch_model_ids",
        "get_client",
    ],
    "verdikt.lineup": [
        "Assignment",
        "Lineup",
        "LineupError",
        "MIN_SINGLE_MODELS",
        "MIN_SPARES",
        "ModelCatalog",
        "Pool",
        "Substitution",
        "draw_lineup",
        "draw_single_lineup",
        "family",
        "lineup_from_settings",
    ],
    "verdikt.hearing": [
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
    ],
    "verdikt.prompts": [
        "ARGUMENTS_WARNING",
        "Argument",
        "EVIDENCE_RULE",
        "FORMATS",
        "FORMAT_EXTRA_TOKENS",
        "LIMITS",
        "NEUTRAL_LT",
        "PROFILE_LABELS",
        "PROMPT_VERSION",
        "SAFETY_MARGIN",
        "SIDE_RULE",
        "TOKENS_PER_WORD",
        "Turn",
        "TurnLimits",
        "advocate_messages",
        "advocate_system_prompt",
        "argument_from",
        "arguments_block",
        "format_instructions",
        "judge_messages",
        "judge_system_prompt",
        "repair_messages",
    ],
    "verdikt.answers": [
        "ARGUMENT_MODEL",
        "COUNT_LABEL",
        "ERROR_CODES",
        "ErrorCode",
        "FORMATS",
        "ParseResult",
        "Problem",
        "RULING_MODEL",
        "VerdictCount",
        "WARNING_CODES",
        "WarningCode",
        "clean_verdict",
        "count_verdicts",
        "model_for",
        "parse",
        "sentence_count",
        "word_count",
    ],
}


# Packages added after the split: every public name each one hands out.
NEW_PUBLIC_NAMES = {
    "verdikt.storage": [
        "EventLog",
        "HIDDEN",
        "HearingRow",
        "HearingStore",
        "HearingSummary",
        "POSTGRES_DRIVER",
        "STORAGE_VERSION",
        "SavedHearing",
        "StorageState",
        "StorageUnavailable",
        "TIMEOUT_S",
        "UnreadableHearing",
        "UnsupportedDatabase",
        "engine_options",
        "engine_url",
        "hidden_url",
        "make_engine",
        "open_store",
        "redact",
        "row_from",
    ],
}


@pytest.mark.parametrize("package", NEW_PUBLIC_NAMES)
def test_every_public_name_of_a_new_package_imports_from_it(package):
    module = importlib.import_module(package)

    assert sorted(module.__all__) == sorted(NEW_PUBLIC_NAMES[package])
    assert all(hasattr(module, name) for name in module.__all__)


@pytest.mark.parametrize("package", OLD_PUBLIC_NAMES)
def test_every_old_public_name_still_imports_from_its_package(package):
    module = importlib.import_module(package)

    missing = [name for name in OLD_PUBLIC_NAMES[package] if not hasattr(module, name)]
    assert not missing, f"{package} no longer has {missing}"
    assert set(OLD_PUBLIC_NAMES[package]) <= set(module.__all__)


def test_the_lineup_package_hands_out_the_catalog_from_llm():
    assert verdikt.lineup.ModelCatalog is verdikt.llm.catalog.ModelCatalog
