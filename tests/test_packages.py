"""The packages split by job (#61) keep every public name of the single-file modules they replaced,
so `from verdikt.llm import ...` and the others keep working."""

import importlib

import pytest

import verdikt.lineup
import verdikt.llm.catalog

# Every public name the modules llm.py, lineup.py and hearing.py defined before the split.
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
}


@pytest.mark.parametrize("package", OLD_PUBLIC_NAMES)
def test_every_old_public_name_still_imports_from_its_package(package):
    module = importlib.import_module(package)

    missing = [name for name in OLD_PUBLIC_NAMES[package] if not hasattr(module, name)]
    assert not missing, f"{package} no longer has {missing}"
    assert set(OLD_PUBLIC_NAMES[package]) <= set(module.__all__)


def test_the_lineup_package_hands_out_the_catalog_from_llm():
    assert verdikt.lineup.ModelCatalog is verdikt.llm.catalog.ModelCatalog
