"""Choose which model speaks for which entity in one hearing (the "lineup").

A hearing runs in one of two modes.

Multi-model: every entity in the case (each representative and each judge) gets its own model,
and no model is used twice. Judges are drawn from the judge pool, representatives from the
representative pool. Models left over in each pool are spares: if a model fails during a
hearing, a spare from the same pool takes over, and the swap is recorded. The draw is a shuffle
driven by a seed (a number). The same seed and pools always give the same lineup, so a hearing
can be reproduced.

Single-model: every entity gets the same model, chosen from the SINGLE_MODELS list. The rest of
the list, in order, are the spares: if the model fails for one entity, that entity alone moves
to the next model in the list, and the swap is recorded. A seed is still made and recorded.

This package never names a model or an entity: model ids come from settings and entities come
from the case.

Optionally, the pools are first checked against OpenRouter's live list of models, so a model
that has been retired is not drawn. If the list cannot be read, the pools are used as they are.

The package is split by job:

- types.py: Lineup, its assignments, spares and swaps, and LineupError.
- draw.py: draw_lineup (multi-model) and draw_single_lineup (single-model).
- from_settings.py: lineup_from_settings, which draws from settings and the live catalog.

ModelCatalog lives in verdikt.llm (catalog.py) and is re-exported here, so existing imports keep
working. Import from the package (`from verdikt.lineup import draw_lineup`).
"""

from verdikt.config import MIN_SINGLE_MODELS
from verdikt.lineup.draw import draw_lineup, draw_single_lineup
from verdikt.lineup.from_settings import lineup_from_settings
from verdikt.lineup.types import (
    MIN_SPARES,
    Assignment,
    Lineup,
    LineupError,
    Pool,
    Substitution,
    family,
)
from verdikt.llm import ModelCatalog

__all__ = [
    "MIN_SINGLE_MODELS",
    "MIN_SPARES",
    "Assignment",
    "Lineup",
    "LineupError",
    "ModelCatalog",
    "Pool",
    "Substitution",
    "draw_lineup",
    "draw_single_lineup",
    "family",
    "lineup_from_settings",
]
