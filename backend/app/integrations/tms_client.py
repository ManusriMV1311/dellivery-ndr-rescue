import asyncio
import logging
from collections.abc import Awaitable, Callable
from typing import ClassVar

import httpx

from app.core.config import settings
from app.integrations.rate_limiter import AsyncRateLimiter

logger = logging.getLogger(__name__)


class TMSClient:
    """Reliable asynchronous HTTP client for the Dellivery TMS API."""

    RETRYABLE_STATUS_CODES: ClassVar[set[int]] = {
        429,
        500,
        502,
        503,
        504,
    }

    MAX_ATTEMPTS = 3
    BASE_BACKOFF_SECONDS = 0.5
    MAX_BACKOFF_SECONDS = 8.0

    def __init__(
        self,
        transport: httpx.AsyncBaseTransport | None = None,
        sleep: Callable[[float], Awaitable[None]] = asyncio.sleep,
        rate_limiter: AsyncRateLimiter | None = None,
        api_key: str | None = None,
    ) -> None:
        headers = {"Accept": "application/json"}

        effective_api_key = settings.TMS_API_KEY if api_key is None else api_key

        if effective_api_key:
            headers["Authorization"] = f"Bearer {effective_api_key}"

        self._client = httpx.AsyncClient(
            base_url=settings.TMS_BASE_URL,
            headers=headers,
            timeout=httpx.Timeout(10.0),
            transport=transport,
        )

        self._sleep = sleep
        self._rate_limiter = rate_limiter or AsyncRateLimiter(
            max_requests=25,
            window_seconds=60.0,
            sleep=sleep,
        )

    async def _request(
        self,
        method: str,
        path: str,
        *,
        params: dict[str, str | int] | None = None,
        json: dict[str, object] | None = None,
        idempotency_key: str | None = None,
    ) -> httpx.Response:
        headers: dict[str, str] = {}

        if idempotency_key is not None:
            headers["Idempotency-Key"] = idempotency_key

        retry_allowed = method == "GET" or idempotency_key is not None

        for attempt in range(1, self.MAX_ATTEMPTS + 1):
            await self._rate_limiter.acquire()

            try:
                response = await self._client.request(
                    method,
                    path,
                    params=params,
                    json=json,
                    headers=headers,
                )

            except (httpx.TimeoutException, httpx.NetworkError):
                if not retry_allowed or attempt == self.MAX_ATTEMPTS:
                    raise

                delay = min(
                    self.BASE_BACKOFF_SECONDS * (2 ** (attempt - 1)),
                    self.MAX_BACKOFF_SECONDS,
                )

                logger.warning(
                    "TMS network failure. Retrying attempt %s/%s in %.1f seconds",
                    attempt + 1,
                    self.MAX_ATTEMPTS,
                    delay,
                )

                await self._sleep(delay)
                continue

            if response.status_code not in self.RETRYABLE_STATUS_CODES:
                response.raise_for_status()
                return response

            if not retry_allowed or attempt == self.MAX_ATTEMPTS:
                response.raise_for_status()

            retry_after = response.headers.get("Retry-After")

            if response.status_code == 429 and retry_after:
                try:
                    delay = float(retry_after)

                    if not 0 <= delay < float("inf"):
                        raise ValueError("Invalid Retry-After value")

                except ValueError:
                    delay = min(
                        self.BASE_BACKOFF_SECONDS * (2 ** (attempt - 1)),
                        self.MAX_BACKOFF_SECONDS,
                    )
            else:
                delay = min(
                    self.BASE_BACKOFF_SECONDS * (2 ** (attempt - 1)),
                    self.MAX_BACKOFF_SECONDS,
                )

            logger.warning(
                "TMS returned HTTP %s. Retrying attempt %s/%s in %.1f seconds",
                response.status_code,
                attempt + 1,
                self.MAX_ATTEMPTS,
                delay,
            )

            await self._sleep(delay)

        raise RuntimeError("TMS request exhausted retry attempts")

    async def get(
        self,
        path: str,
        *,
        params: dict[str, str | int] | None = None,
    ) -> httpx.Response:
        return await self._request(
            "GET",
            path,
            params=params,
        )

    async def post(
        self,
        path: str,
        *,
        json: dict[str, object],
        idempotency_key: str | None = None,
    ) -> httpx.Response:
        return await self._request(
            "POST",
            path,
            json=json,
            idempotency_key=idempotency_key,
        )

    async def close(self) -> None:
        await self._client.aclose()
