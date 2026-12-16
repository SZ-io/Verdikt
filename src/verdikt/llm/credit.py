"""The credit left on the OpenRouter key: reading it, and remembering it for a minute.

It knows nothing about hearings: verdikt.real decides what the number means. The number never
leaves the server, and neither it, the key nor the reply is ever logged.
"""

import asyncio
import logging
import time
from collections.abc import Awaitable, Callable

import httpx
from pydantic import BaseModel, Field, SecretStr, ValidationError

log = logging.getLogger(__name__)

OPENROUTER_KEY_URL = "https://openrouter.ai/api/v1/key"


class CreditUnknown(Exception):
    """The key's remaining credit could not be read. The message names only what went wrong."""


class _KeyData(BaseModel):
    # A key with no limit has null here, which is refused like any other value that is not a
    # real number. Below 0 is possible: a call may cost more than what was left.
    limit_remaining: float = Field(strict=True, allow_inf_nan=False)


class _KeyReply(BaseModel):
    data: _KeyData


async def fetch_credit(
    key: SecretStr, *, timeout_s: float = 5.0, transport: httpx.AsyncBaseTransport | None = None
) -> float:
    """The US dollars left on the key's own limit, in one try of at most timeout_s.

    Reading it costs nothing. Raises CreditUnknown, and nothing else, when there is no number to
    give. The errors' own texts are left out: they could hold the key or the reply.
    """
    try:
        headers = {"Authorization": f"Bearer {key.get_secret_value()}"}
        async with asyncio.timeout(timeout_s), httpx.AsyncClient(transport=transport) as http:
            resp = await http.get(OPENROUTER_KEY_URL, headers=headers)
        if resp.status_code != 200:
            raise CreditUnknown(f"HTTP {resp.status_code}")
        return _KeyReply.model_validate_json(resp.content).data.limit_remaining
    except ValidationError:
        raise CreditUnknown("no remaining limit in the reply; the key needs a limit") from None
    except (httpx.HTTPError, TimeoutError, ValueError) as exc:  # ValueError: an unusable key
        raise CreditUnknown(type(exc).__name__) from None


class CreditCheck:
    """Remembers the last answer for a while, so visitors don't cause one request each.

    A failure is remembered too. It works like ModelCatalog: callers asking together share one
    request. The app creates one when it starts, if a key is set.
    """

    def __init__(
        self,
        fetch: Callable[[], Awaitable[float]],
        ttl_s: float = 60.0,
        clock: Callable[[], float] = time.monotonic,  # tests pass a fake clock
    ):
        self._fetch = fetch
        self._ttl_s = ttl_s
        self._clock = clock
        self._left: float | None = None
        self._fetched_at: float | None = None  # None until the first answer
        self._lock = asyncio.Lock()

    async def remaining(self, *, fresh: bool = False) -> float | None:
        """The US dollars left, or None when that is unknown.

        fresh=True always asks OpenRouter, and replaces the remembered answer.
        """
        if not fresh and self._is_recent():
            return self._left
        async with self._lock:
            # Another caller may have asked while this one waited for the lock.
            if fresh or not self._is_recent():
                try:
                    self._left = await self._fetch()
                except CreditUnknown as exc:
                    self._left = None
                    log.warning("The OpenRouter key's remaining credit is unknown (%s).", exc)
                self._fetched_at = self._clock()
            return self._left

    def _is_recent(self) -> bool:
        return self._fetched_at is not None and self._clock() - self._fetched_at < self._ttl_s
