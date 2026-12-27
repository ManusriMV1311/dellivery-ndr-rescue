import httpx
from app.integrations.tms_client import TMSClient
from app.main import app
from fastapi.testclient import TestClient


def make_ndr_record() -> dict:
    return {
        "ndr_id": "ndr-ops-001",
        "awb": "AWB-OPS-001",
        "brand": "test-brand",
        "reason_code": "CUSTOMER_NOT_REACHABLE",
        "courier_remark": "Customer unavailable",
        "attempt_no": 1,
        "attempted_at": "2026-12-24T10:00:00Z",
        "payment_mode": "COD",
        "preferred_language": "en",
        "cod_amount": 1499,
        "customer": {
            "name": "Test Customer",
            "phone": "9000000000",
            "preferred_language": "en",
        },
        "address": {
            "line1": "Test Street",
            "city": "Chennai",
            "pincode": "600001",
        },
        "items": [],
    }


def make_tms_client_factory():
    record = make_ndr_record()

    def factory(
        transport: httpx.AsyncBaseTransport | None = None,
        **kwargs,
    ) -> TMSClient:
        api_key = kwargs.get("api_key", "")

        def handler(request: httpx.Request) -> httpx.Response:
            assert request.headers["Authorization"] == f"Bearer {api_key}"

            if request.url.path == "/v1/ndr":
                return httpx.Response(
                    200,
                    json={
                        "data": [record],
                        "page": 1,
                        "per_page": 50,
                        "total": 1,
                        "next_page": None,
                    },
                )

            return httpx.Response(404, json={"detail": "Not found"})

        return TMSClient(
            transport=httpx.MockTransport(handler),
            api_key=api_key,
        )

    return factory


def test_ops_start_conversation_persists_initial_greeting(monkeypatch):
    monkeypatch.setattr(
        "app.api.ops.settings.TMS_API_KEY",
        "test-server-key",
    )
    monkeypatch.setattr(
        "app.api.ops.TMSClient",
        make_tms_client_factory(),
    )

    with TestClient(app) as client:
        response = client.post(
            "/api/ops/conversations",
            json={"awb": "AWB-OPS-001"},
        )

        assert response.status_code == 201

        body = response.json()
        conversation_id = body["conversation_id"]

        assert conversation_id
        assert len(body["messages"]) == 1

        repository = app.state.conversation_repository
        conversation = repository.get(conversation_id)

        assert conversation.awb == "AWB-OPS-001"
        assert len(conversation.messages) == 1
        assert conversation.messages[0].role.value == "assistant"
        assert conversation.messages[0].text == body["messages"][0]["text"]

        assert (
            app.state.conversation_api_keys[conversation_id]
            == "test-server-key"
        )

        detail_response = client.get(
            f"/api/ops/conversations/{conversation_id}"
        )

        assert detail_response.status_code == 200

        detail = detail_response.json()

        assert detail["conversation_id"] == conversation_id
        assert detail["awb"] == "AWB-OPS-001"
        assert len(detail["messages"]) == 1
        assert detail["messages"][0]["role"] == "assistant"
        assert detail["messages"][0]["text"] == body["messages"][0]["text"]
        assert detail["messages"][0]["timestamp"]


def test_ops_get_unknown_conversation_returns_404():
    with TestClient(app) as client:
        response = client.get(
            "/api/ops/conversations/nonexistent-conversation"
        )

        assert response.status_code == 404
        assert response.json()["detail"] == "Conversation not found"
