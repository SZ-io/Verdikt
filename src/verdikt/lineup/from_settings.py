"""Drawing a lineup from settings, with the pools checked against the live catalog if enabled."""

import logging

from verdikt.case import Case
from verdikt.config import HearingMode, Settings
from verdikt.lineup.draw import draw_lineup, draw_single_lineup
from verdikt.lineup.types import Lineup, LineupError
from verdikt.llm import ModelCatalog

log = logging.getLogger(__name__)


async def lineup_from_settings(
    case: Case,
    settings: Settings,
    *,
    mode: HearingMode | str | None = None,
    model: str | None = None,
    seed: int | None = None,
    catalog: ModelCatalog | None = None,
) -> Lineup:
    """Draw a lineup from settings, checked against the live catalog if enabled.

    The mode is the one passed in (the enum or its text, such as "single"), or else
    settings.hearing_mode; unknown text raises LineupError. A model may be passed only in
    single-model mode; it must be in SINGLE_MODELS and, when the catalog is checked, listed
    there. Only the lists the mode uses are checked against the catalog. Raises LineupError,
    with the reason. With the catalog check on, the caller must pass its catalog: there is no
    shared default, so a missing one raises ValueError.
    """
    if settings.check_catalog and catalog is None:
        raise ValueError("The catalog check is on, but no catalog was passed.")
    mode = _as_mode(mode) if mode is not None else settings.hearing_mode
    if mode == HearingMode.SINGLE:
        return await _single_lineup_from_settings(case, settings, model, seed, catalog)
    if model is not None:
        raise LineupError(
            f"A model ({model}) can only be chosen in single-model mode, not in multi-model mode."
        )

    judge_pool = settings.judge_models
    representative_pool = settings.representative_models

    if settings.check_catalog:
        listed = await catalog.model_ids()
        if listed is None:
            log.warning("Model catalog unavailable; using the configured pools as they are")
        else:
            judge_pool = _only_listed("judge pool", judge_pool, listed)
            representative_pool = _only_listed("representative pool", representative_pool, listed)

    return draw_lineup(
        case,
        judge_pool,
        representative_pool,
        seed=seed,
        require_distinct_families=settings.require_distinct_families,
    )


async def _single_lineup_from_settings(
    case: Case,
    settings: Settings,
    model: str | None,
    seed: int | None,
    catalog: ModelCatalog | None,
) -> Lineup:
    single_models = settings.single_models
    if model is not None and model not in single_models:
        raise LineupError(f"{model} is not in SINGLE_MODELS, so it cannot be chosen.")

    if settings.check_catalog:
        listed = await catalog.model_ids()
        if listed is None:
            log.warning("Model catalog unavailable; using SINGLE_MODELS as it is")
        else:
            single_models = _only_listed("SINGLE_MODELS", single_models, listed)
            if model is not None and model not in single_models:
                raise LineupError(
                    f"{model} cannot be chosen: the model catalog does not list it any more."
                )

    # The size of the (checked) list is checked by the draw itself.
    return draw_single_lineup(case, single_models, model=model, seed=seed)


def _as_mode(mode: HearingMode | str) -> HearingMode:
    """The mode as the enum; plain text such as "single" is accepted (B70)."""
    try:
        return HearingMode(mode)
    except ValueError:
        allowed = ", ".join(m.value for m in HearingMode)
        raise LineupError(f"Unknown hearing mode {mode!r}; allowed: {allowed}.") from None


def _only_listed(name: str, models: list[str], listed: set[str]) -> list[str]:
    missing = [model for model in models if model not in listed]
    if missing:
        log.warning("Dropping %s models not in the catalog: %s", name, ", ".join(missing))
    return [model for model in models if model in listed]
