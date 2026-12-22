
import asyncio

import pytest
from app.integrations.rate_limiter import AsyncRateLimiter


def test_rate_limiter_allows_requests_within_limit() -> None:
    current_time = 0.0
    delays: list[float] = []

    def clock() -> float:
        return current_time

    async def sleep(delay: float) -> None:
        nonlocal current_time
        delays.append(delay)
        current_time += delay

    async def run_test() -> None:
        limiter = AsyncRateLimiter(
            max_requests=2,
            window_seconds=10,
            clock=clock,
            sleep=sleep,
        )

        await limiter.acquire()
        await limiter.acquire()

        assert delays == []

    asyncio.run(run_test())


def test_rate_limiter_waits_when_limit_is_reached() -> None:
    current_time = 0.0
    delays: list[float] = []

    def clock() -> float:
        return current_time

    async def sleep(delay: float) -> None:
        nonlocal current_time
        delays.append(delay)
        current_time += delay

    async def run_test() -> None:
        limiter = AsyncRateLimiter(
            max_requests=2,
            window_seconds=10,
            clock=clock,
            sleep=sleep,
        )

        await limiter.acquire()
        await limiter.acquire()
        await limiter.acquire()

        assert delays == [10.0]
        assert current_time == 10.0

    asyncio.run(run_test())


def test_rate_limiter_rejects_invalid_configuration() -> None:
    with pytest.raises(ValueError):
        AsyncRateLimiter(max_requests=0)

    with pytest.raises(ValueError):
        AsyncRateLimiter(window_seconds=0)
