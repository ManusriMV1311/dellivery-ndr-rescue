import json

import httpx
import pytest
from app.integrations.tms_client import TMSClient
from app.main import app
from fastapi.testclient import TestClient


def make_ndr_record(
    awb: str = "AWB-001",
    reason_code: str = "CUSTOMER_NOT_REACHABLE",
    preferred_language: str = "en",
) -> dict:
    return {
        "ndr_id": "ndr-001",
        "awb": awb,
        "brand": "test-brand",
        "reason_code": reason_code,
        "courier_remark": "Customer unavailable",
        "attempt_no": 1,
        "attempted_at": "2026-12-24T10:00:00Z",
        "payment_mode": "COD",
        "preferred_language": preferred_language,
        "cod_amount": 1499,
        "customer": {
            "name": "Test Customer",
            "phone": "9000000000",
            "preferred_language": preferred_language,
        },
        "address": {
            "line1": "Test Street",
            "city": "Chennai",
            "pincode": "600001",
        },
        "items": [],
    }


def make_tms_client_factory(
    records: list[dict],
    captured_api_keys: list[str],
):
    """Create TMS clients backed by a deterministic mock transport."""

    def factory(
        transport: httpx.AsyncBaseTransport | None = None,
        **kwargs,
    ) -> TMSClient:
        api_key = kwargs.get("api_key", "")
        captured_api_keys.append(api_key)

        def handler(request: httpx.Request) -> httpx.Response:
            assert request.headers["Authorization"] == (f"Bearer {api_key}")

            if request.url.path == "/v1/ndr":
                return httpx.Response(
                    200,
                    json={
                        "data": records,
                        "page": 1,
                        "per_page": 50,
                        "total": len(records),
                        "next_page": None,
                    },
                )

            return httpx.Response(404, json={"detail": "Not found"})

        return TMSClient(
            transport=httpx.MockTransport(handler),
            api_key=api_key,
        )

    return factory


def test_start_conversation_success(
    monkeypatch,
) -> None:
    """Starting a conversation returns its ID and initial message."""

    captured_api_keys: list[str] = []

    monkeypatch.setattr(
        "app.api.eval.TMSClient",
        make_tms_client_factory(
            [make_ndr_record()],
            captured_api_keys,
        ),
    )

    with TestClient(app) as client:
        response = client.post(
            "/api/eval/conversations",
            json={
                "awb": "AWB-001",
                "tms_api_key": "test-secret-key",
            },
        )

        assert response.status_code == 201

        body = response.json()

        assert body["conversation_id"]
        assert len(body["messages"]) == 1
        assert "could not reach you" in body["messages"][0]["text"]

        assert "test-secret-key" not in response.text
        assert captured_api_keys == ["test-secret-key"]

        conversation = app.state.conversation_repository.get(body["conversation_id"])

        assert conversation.awb == "AWB-001"
        assert (
            app.state.conversation_api_keys[body["conversation_id"]]
            == "test-secret-key"
        )


def test_start_conversation_returns_404_for_unknown_awb(
    monkeypatch,
) -> None:
    """An AWB absent from the TMS NDR pages returns HTTP 404."""

    captured_api_keys: list[str] = []

    monkeypatch.setattr(
        "app.api.eval.TMSClient",
        make_tms_client_factory([], captured_api_keys),
    )

    with TestClient(app) as client:
        response = client.post(
            "/api/eval/conversations",
            json={
                "awb": "UNKNOWN-AWB",
                "tms_api_key": "test-secret-key",
            },
        )

        assert response.status_code == 404
        assert "No NDR record found" in response.json()["detail"]


def test_start_conversation_rejects_unsupported_reason(
    monkeypatch,
) -> None:
    """Unsupported NDR reasons cannot start a workflow."""

    captured_api_keys: list[str] = []

    monkeypatch.setattr(
        "app.api.eval.TMSClient",
        make_tms_client_factory(
            [make_ndr_record(reason_code="UNSUPPORTED_REASON")],
            captured_api_keys,
        ),
    )

    with TestClient(app) as client:
        response = client.post(
            "/api/eval/conversations",
            json={
                "awb": "AWB-001",
                "tms_api_key": "test-secret-key",
            },
        )

        assert response.status_code == 422
        assert "Unsupported NDR reason code" in response.json()["detail"]


def test_customer_message_collects_missing_details(
    monkeypatch,
) -> None:
    """A customer reply is processed and requests remaining details."""

    captured_api_keys: list[str] = []

    monkeypatch.setattr(
        "app.api.eval.TMSClient",
        make_tms_client_factory(
            [make_ndr_record()],
            captured_api_keys,
        ),
    )

    with TestClient(app) as client:
        start_response = client.post(
            "/api/eval/conversations",
            json={
                "awb": "AWB-001",
                "tms_api_key": "test-secret-key",
            },
        )

        assert start_response.status_code == 201

        conversation_id = start_response.json()["conversation_id"]

        message_response = client.post(
            f"/api/eval/conversations/{conversation_id}/messages",
            json={"text": "I am available"},
        )

        assert message_response.status_code == 200

        messages = message_response.json()["messages"]

        assert len(messages) == 1
        assert "delivery_slot" in messages[0]["text"]

        conversation = app.state.conversation_repository.get(conversation_id)

        assert conversation.collected_details["availability"] == "available"


def make_writeback_tms_client_factory(
    records: list[dict],
    captured_api_keys: list[str],
    write_statuses: list[int],
    captured_writes: list[dict],
):
    """Create TMS clients that capture and simulate shipment writes."""

    def factory(
        transport: httpx.AsyncBaseTransport | None = None,
        **kwargs,
    ) -> TMSClient:
        api_key = kwargs.get("api_key", "")
        captured_api_keys.append(api_key)

        def handler(request: httpx.Request) -> httpx.Response:
            assert request.headers["Authorization"] == (f"Bearer {api_key}")

            if request.url.path == "/v1/ndr":
                return httpx.Response(
                    200,
                    json={
                        "data": records,
                        "page": 1,
                        "per_page": 50,
                        "total": len(records),
                        "next_page": None,
                    },
                )

            if (
                request.method == "POST"
                and request.url.path == "/v1/shipments/AWB-001/reattempt"
            ):
                captured_writes.append(
                    {
                        "method": request.method,
                        "path": request.url.path,
                        "body": json.loads(request.content),
                        "idempotency_key": request.headers.get("Idempotency-Key"),
                    }
                )

                status_code = write_statuses.pop(0) if write_statuses else 200

                if status_code >= 400:
                    return httpx.Response(
                        status_code,
                        json={"detail": "Simulated TMS failure"},
                    )

                return httpx.Response(
                    status_code,
                    json={"status": "success"},
                )

            return httpx.Response(
                404,
                json={"detail": "Not found"},
            )

        return TMSClient(
            transport=httpx.MockTransport(handler),
            api_key=api_key,
        )

    return factory


def start_test_conversation(client) -> str:
    """Start a conversation and collect delivery details."""

    start_response = client.post(
        "/api/eval/conversations",
        json={
            "awb": "AWB-001",
            "tms_api_key": "test-secret-key",
        },
    )

    assert start_response.status_code == 201

    conversation_id = start_response.json()["conversation_id"]

    details_response = client.post(
        f"/api/eval/conversations/{conversation_id}/messages",
        json={"text": "I am available, afternoon"},
    )

    assert details_response.status_code == 200

    conversation = app.state.conversation_repository.get(conversation_id)

    assert conversation.state.value == "AWAITING_CONFIRMATION"

    return conversation_id


def test_confirmed_yes_executes_tms_reattempt(
    monkeypatch,
) -> None:
    """A confirmed customer request triggers a TMS reattempt."""

    captured_api_keys: list[str] = []
    captured_writes: list[dict] = []

    monkeypatch.setattr(
        "app.api.eval.TMSClient",
        make_writeback_tms_client_factory(
            [make_ndr_record()],
            captured_api_keys,
            [200],
            captured_writes,
        ),
    )

    with TestClient(app) as client:
        conversation_id = start_test_conversation(client)

        response = client.post(
            f"/api/eval/conversations/{conversation_id}/messages",
            json={"text": "YES"},
        )

        assert response.status_code == 200
        assert "successfully processed" in (response.json()["messages"][0]["text"])

        conversation = app.state.conversation_repository.get(conversation_id)

        assert conversation.state.value == "RESOLVED"
        assert conversation.customer_confirmed is True

        assert len(captured_writes) == 1

        write = captured_writes[0]

        assert write["method"] == "POST"
        assert write["path"] == ("/v1/shipments/AWB-001/reattempt")
        assert write["body"]["slot"] == "afternoon"
        assert write["idempotency_key"] == (f"ndr-rescue:{conversation_id}:reattempt")


def test_failed_tms_write_can_be_retried_with_same_key(
    monkeypatch,
) -> None:
    """A failed write remains pending and retries idempotently."""

    captured_api_keys: list[str] = []
    captured_writes: list[dict] = []

    monkeypatch.setattr(
        "app.api.eval.TMSClient",
        make_writeback_tms_client_factory(
            [make_ndr_record()],
            captured_api_keys,
            [400, 200],
            captured_writes,
        ),
    )

    with TestClient(app) as client:
        conversation_id = start_test_conversation(client)

        first_response = client.post(
            f"/api/eval/conversations/{conversation_id}/messages",
            json={"text": "YES"},
        )

        assert first_response.status_code == 502

        conversation = app.state.conversation_repository.get(conversation_id)

        assert conversation.state.value == "ACTION_PENDING"
        assert conversation.customer_confirmed is True

        retry_response = client.post(
            f"/api/eval/conversations/{conversation_id}/messages",
            json={"text": "YES"},
        )

        assert retry_response.status_code == 200

        conversation = app.state.conversation_repository.get(conversation_id)

        assert conversation.state.value == "RESOLVED"

        assert len(captured_writes) == 2

        first_key = captured_writes[0]["idempotency_key"]
        retry_key = captured_writes[1]["idempotency_key"]

        assert first_key is not None
        assert first_key == retry_key


def test_stop_prevents_retry_of_pending_tms_action(
    monkeypatch,
) -> None:
    """STOP opts out without executing a pending TMS action."""

    captured_api_keys: list[str] = []
    captured_writes: list[dict] = []

    monkeypatch.setattr(
        "app.api.eval.TMSClient",
        make_writeback_tms_client_factory(
            [make_ndr_record()],
            captured_api_keys,
            [400],
            captured_writes,
        ),
    )

    with TestClient(app) as client:
        conversation_id = start_test_conversation(client)

        failed_response = client.post(
            f"/api/eval/conversations/{conversation_id}/messages",
            json={"text": "YES"},
        )

        assert failed_response.status_code == 502
        assert len(captured_writes) == 1

        stop_response = client.post(
            f"/api/eval/conversations/{conversation_id}/messages",
            json={"text": "STOP"},
        )

        assert stop_response.status_code == 200
        assert "opted out" in (stop_response.json()["messages"][0]["text"])

        conversation = app.state.conversation_repository.get(conversation_id)

        assert conversation.customer_opted_out is True
        assert conversation.state.value == "ACTION_PENDING"

        # STOP must not cause another TMS write.
        assert len(captured_writes) == 1


@pytest.mark.parametrize(
    ("preferred_language", "expected_language"),
    [
        ("hi", "hi"),
        ("hinglish", "hinglish"),
        ("ta", "ta"),
    ],
)
def test_start_conversation_uses_preferred_language(
    monkeypatch,
    preferred_language: str,
    expected_language: str,
) -> None:
    """Initial customer messages use the TMS preferred language."""

    captured_api_keys: list[str] = []

    record = make_ndr_record(
        preferred_language=preferred_language,
    )

    monkeypatch.setattr(
        "app.api.eval.TMSClient",
        make_tms_client_factory(
            [record],
            captured_api_keys,
        ),
    )

    with TestClient(app) as client:
        response = client.post(
            "/api/eval/conversations",
            json={
                "awb": "AWB-001",
                "tms_api_key": "test-secret-key",
            },
        )

        assert response.status_code == 201

        body = response.json()
        conversation = app.state.conversation_repository.get(body["conversation_id"])

        assert conversation.language.value == expected_language

        initial_message = body["messages"][0]["text"]

        # The localized message must not be the English template.
        assert "could not reach you" not in initial_message.lower()


def test_unknown_language_falls_back_to_english(
    monkeypatch,
) -> None:
    """Unsupported language preferences use the English fallback."""

    captured_api_keys: list[str] = []

    record = make_ndr_record(
        preferred_language="unknown-language",
    )

    monkeypatch.setattr(
        "app.api.eval.TMSClient",
        make_tms_client_factory(
            [record],
            captured_api_keys,
        ),
    )

    with TestClient(app) as client:
        response = client.post(
            "/api/eval/conversations",
            json={
                "awb": "AWB-001",
                "tms_api_key": "test-secret-key",
            },
        )

        assert response.status_code == 201

        body = response.json()

        assert "could not reach you" in (body["messages"][0]["text"].lower())

        conversation = app.state.conversation_repository.get(body["conversation_id"])

        assert conversation.language.value == "unknown"


def test_tamil_success_response_after_tms_writeback(
    monkeypatch,
) -> None:
    """Successful TMS write-back returns a localized Tamil response."""

    captured_api_keys: list[str] = []
    captured_writes: list[dict] = []

    record = make_ndr_record(
        preferred_language="ta",
    )

    monkeypatch.setattr(
        "app.api.eval.TMSClient",
        make_writeback_tms_client_factory(
            [record],
            captured_api_keys,
            [200],
            captured_writes,
        ),
    )

    with TestClient(app) as client:
        conversation_id = start_test_conversation(client)

        response = client.post(
            f"/api/eval/conversations/{conversation_id}/messages",
            json={"text": "YES"},
        )

        assert response.status_code == 200

        success_message = response.json()["messages"][0]["text"]

        assert success_message
        assert "successfully processed" not in (success_message.lower())

        conversation = app.state.conversation_repository.get(conversation_id)

        assert conversation.language.value == "ta"
        assert conversation.state.value == "RESOLVED"
        assert len(captured_writes) == 1
