"""OpenRouter's live list of model ids: fetching it, and remembering it for a while.

The list is only used to drop configured models that no longer exist. It never adds models.
"""

import asyncio
import logging
import time
from collections.abc import Awaitable, Callable

import httpx

from verdikt.llm.types import FailureKind, LLMError, _kind_for

log = logging.getLogger(__name__)

OPENROUTER_MODELS_URL = "https://openrouter.ai/api/v1/models"


async def fetch_model_ids(
    *, timeout_s: float = 10.0, transport: httpx.AsyncBaseTransport | None = None
) -> set[str]:
    """The ids of every model OpenRouter lists right now.

    Reading the list needs no API key and costs nothing. Raises LLMError when the list cannot
    be read, so the caller can fall back to the models it already knows. It makes one try: an
    HTTP status maps to a kind through the same table as model calls, a network error is
    transient, and a list that cannot be read is a provider failure.
    """
    prefix = "Could not read the model catalog"
    try:
        async with httpx.AsyncClient(timeout=timeout_s, transport=transport) as http:
            resp = await http.get(OPENROUTER_MODELS_URL)
    except httpx.DecodingError:
        raise LLMError(f"{prefix} (DecodingError)", kind=FailureKind.PROVIDER) from None
    except httpx.HTTPError as exc:
        raise LLMError(f"{prefix} ({type(exc).__name__})", kind=FailureKind.TRANSIENT) from None
    if resp.status_code != 200:
        raise LLMError(
            f"{prefix} (HTTP {resp.status_code})",
            kind=_kind_for(resp.status_code),
            status=resp.status_code,
        )
    try:
        return {model["id"] for model in resp.json()["data"]}
    except (ValueError, KeyError, TypeError) as exc:
        raise LLMError(f"{prefix} ({type(exc).__name__})", kind=FailureKind.PROVIDER) from None


class ModelCatalog:
    """Remembers OpenRouter's list of model ids for a while, so it is not fetched every hearing.

    The app creates one when it starts (main.py) and passes it to every lineup; there is no
    catalog shared at module level (B11).
    """

    def __init__(
        self,
        fetch: Callable[[], Awaitable[set[str]]] = fetch_model_ids,
        ttl_s: float = 3600.0,
        clock: Callable[[], float] = time.monotonic,  # tests pass a fake clock
    ):
        self._fetch = fetch
        self._ttl_s = ttl_s
        self._clock = clock
        self._ids: set[str] | None = None
        self._fetched_at = 0.0
        # Hearings that start together share one refresh: one caller fetches, the others wait
        # on the lock and then use what that fetch gave, even if it failed.
        self._lock = asyncio.Lock()
        self._fetches = 0  # how many fetches have ended

    async def model_ids(self) -> set[str] | None:
        """The listed model ids, or None if the list has never been read successfully.

        A fresh copy is fetched at most once per ttl_s, and only once for callers asking
        together. If a refresh fails, the last good copy is kept, and a later call tries again.
        """
        if self._fresh():
            return self._ids
        fetches_before = self._fetches
        async with self._lock:
            if self._fetches != fetches_before or self._fresh():
                return self._ids  # another caller fetched while this one waited
            try:
                self._ids = await self._fetch()
                self._fetched_at = self._clock()
            except LLMError as exc:
                log.warning("%s; using the last known list or the configured pools", exc)
            finally:
                # Counted when the fetch ends, so every caller that was waiting sees it.
                self._fetches += 1
        return self._ids

    def _fresh(self) -> bool:
        return self._ids is not None and self._clock() - self._fetched_at < self._ttl_s
