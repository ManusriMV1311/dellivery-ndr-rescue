import asyncio

import httpx
import pytest
from app.core.config import settings
from app.integrations.tms_client import TMSClient


async def no_wait(delay: float) -> None:
    return None


def test_get_sends_request_and_query_parameters(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(settings, "TMS_API_KEY", "test-token")

    def handler(request: httpx.Request) -> httpx.Response:
        assert request.method == "GET"
        assert request.url.path == "/v1/ndr"
        assert request.url.params["page"] == "2"
        assert request.headers["Authorization"] == "Bearer test-token"

        return httpx.Response(
            200,
            json={"items": [], "next_page": None},
        )

    async def run_test() -> None:
        client = TMSClient(transport=httpx.MockTransport(handler))

        try:
            response = await client.get(
                "/v1/ndr",
                params={"page": 2},
            )

            assert response.status_code == 200
            assert response.json()["next_page"] is None
        finally:
            await client.close()

    asyncio.run(run_test())


def test_post_sends_idempotency_key() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        assert request.method == "POST"
        assert request.headers["Idempotency-Key"] == "test-operation-001"
        assert request.read() == b'{"reason":"customer_requested"}'

        return httpx.Response(200, json={"status": "accepted"})

    async def run_test() -> None:
        client = TMSClient(transport=httpx.MockTransport(handler))

        try:
            response = await client.post(
                "/v1/test",
                json={"reason": "customer_requested"},
                idempotency_key="test-operation-001",
            )

            assert response.status_code == 200
            assert response.json()["status"] == "accepted"
        finally:
            await client.close()

    asyncio.run(run_test())


def test_get_raises_for_http_error() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            500,
            json={"detail": "Simulated server error"},
        )

    async def run_test() -> None:
        client = TMSClient(transport=httpx.MockTransport(handler))

        try:
            with pytest.raises(httpx.HTTPStatusError):
                await client.get("/v1/ndr")
        finally:
            await client.close()

    asyncio.run(run_test())


def test_get_retries_after_server_error() -> None:
    attempts = 0
    delays: list[float] = []

    async def record_sleep(delay: float) -> None:
        delays.append(delay)

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal attempts
        attempts += 1

        if attempts < 3:
            return httpx.Response(503)

        return httpx.Response(200, json={"status": "success"})

    async def run_test() -> None:
        client = TMSClient(
            transport=httpx.MockTransport(handler),
            sleep=record_sleep,
        )

        try:
            response = await client.get("/v1/ndr")

            assert response.status_code == 200
            assert attempts == 3
            assert delays == [0.5, 1.0]
        finally:
            await client.close()

    asyncio.run(run_test())


def test_post_without_idempotency_key_is_not_retried() -> None:
    attempts = 0

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal attempts
        attempts += 1
        return httpx.Response(503)

    async def run_test() -> None:
        client = TMSClient(transport=httpx.MockTransport(handler))

        try:
            with pytest.raises(httpx.HTTPStatusError):
                await client.post(
                    "/v1/test",
                    json={"reason": "test"},
                )

            assert attempts == 1
        finally:
            await client.close()

    asyncio.run(run_test())


def test_post_with_idempotency_key_can_retry() -> None:
    attempts = 0
    received_keys: list[str] = []

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal attempts
        attempts += 1

        received_keys.append(request.headers["Idempotency-Key"])

        if attempts == 1:
            return httpx.Response(503)

        return httpx.Response(200, json={"status": "accepted"})

    async def run_test() -> None:
        client = TMSClient(
            transport=httpx.MockTransport(handler),
            sleep=no_wait,
        )

        try:
            response = await client.post(
                "/v1/shipments/test/reattempt",
                json={"date": "2026-12-23", "slot": "morning"},
                idempotency_key="test-operation-001",
            )

            assert response.status_code == 200
            assert attempts == 2
            assert received_keys == [
                "test-operation-001",
                "test-operation-001",
            ]
        finally:
            await client.close()

    asyncio.run(run_test())


def test_get_respects_retry_after_header() -> None:
    attempts = 0
    recorded_delays: list[float] = []

    async def record_sleep(delay: float) -> None:
        recorded_delays.append(delay)

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal attempts
        attempts += 1

        if attempts == 1:
            return httpx.Response(
                429,
                headers={"Retry-After": "2"},
                json={"detail": "Rate limit exceeded"},
            )

        return httpx.Response(
            200,
            json={"status": "success"},
        )

    async def run_test() -> None:
        client = TMSClient(
            transport=httpx.MockTransport(handler),
            sleep=record_sleep,
        )

        try:
            response = await client.get("/v1/ndr")

            assert response.status_code == 200
            assert attempts == 2
            assert recorded_delays == [2.0]
        finally:
            await client.close()

    asyncio.run(run_test())


def test_get_stops_after_maximum_429_attempts() -> None:
    attempts = 0
    recorded_delays: list[float] = []

    async def record_sleep(delay: float) -> None:
        recorded_delays.append(delay)

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal attempts
        attempts += 1

        return httpx.Response(
            429,
            headers={"Retry-After": "1"},
            json={"detail": "Rate limit exceeded"},
        )

    async def run_test() -> None:
        client = TMSClient(
            transport=httpx.MockTransport(handler),
            sleep=record_sleep,
        )

        try:
            with pytest.raises(httpx.HTTPStatusError) as error:
                await client.get("/v1/ndr")

            assert error.value.response.status_code == 429
            assert attempts == 3
            assert recorded_delays == [1.0, 1.0]
        finally:
            await client.close()

    asyncio.run(run_test())


def test_get_respects_retry_after_above_backoff_limit() -> None:
    attempts = 0
    recorded_delays: list[float] = []

    async def record_sleep(delay: float) -> None:
        recorded_delays.append(delay)

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal attempts
        attempts += 1

        if attempts == 1:
            return httpx.Response(
                429,
                headers={"Retry-After": "20"},
                json={"detail": "Rate limit exceeded"},
            )

        return httpx.Response(
            200,
            json={"status": "success"},
        )

    async def run_test() -> None:
        client = TMSClient(
            transport=httpx.MockTransport(handler),
            sleep=record_sleep,
        )

        try:
            response = await client.get("/v1/ndr")

            assert response.status_code == 200
            assert attempts == 2
            assert recorded_delays == [20.0]
        finally:
            await client.close()

    asyncio.run(run_test())


def test_get_uses_backoff_for_invalid_retry_after() -> None:
    attempts = 0
    recorded_delays: list[float] = []

    async def record_sleep(delay: float) -> None:
        recorded_delays.append(delay)

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal attempts
        attempts += 1

        if attempts == 1:
            return httpx.Response(
                429,
                headers={"Retry-After": "abc"},
                json={"detail": "Rate limit exceeded"},
            )

        return httpx.Response(
            200,
            json={"status": "success"},
        )

    async def run_test() -> None:
        client = TMSClient(
            transport=httpx.MockTransport(handler),
            sleep=record_sleep,
        )

        try:
            response = await client.get("/v1/ndr")

            assert response.status_code == 200
            assert attempts == 2
            assert recorded_delays == [0.5]
        finally:
            await client.close()

    asyncio.run(run_test())


def test_client_uses_instance_api_key() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        assert request.headers["Authorization"] == "Bearer evaluation-token"
        return httpx.Response(200, json={"status": "success"})

    async def run_test() -> None:
        client = TMSClient(
            transport=httpx.MockTransport(handler),
            api_key="evaluation-token",
        )

        try:
            response = await client.get("/v1/ndr")
            assert response.status_code == 200
        finally:
            await client.close()

    asyncio.run(run_test())
