import json
from datetime import date

import httpx
import pytest
from app.integrations import gemini_extractor
from app.integrations.gemini_extractor import (
    ALLOWED_FIELDS,
    GeminiExtractor,
)
from app.models.conversation import (
    ConversationState,
    NDRReasonCode,
)
from app.schemas.conversation import ConversationSchema


def make_conversation(
    reason_code: NDRReasonCode = NDRReasonCode.CUSTOMER_NOT_REACHABLE,
) -> ConversationSchema:
    return ConversationSchema(
        awb="TEST-AWB-001",
        reason_code=reason_code,
        state=ConversationState.COLLECTING_DETAILS,
    )


def make_response(details: dict | None = None) -> dict:
    return {
        "candidates": [
            {
                "content": {
                    "parts": [
                        {
                            "text": json.dumps(
                                {"details": details or {}}
                            )
                        }
                    ]
                }
            }
        ]
    }


class MockGeminiClient:
    def __init__(
        self,
        response_body: dict | None = None,
        error: Exception | None = None,
    ) -> None:
        self.response_body = response_body or make_response()
        self.error = error
        self.request_payload = None

    async def __aenter__(self):
        return self

    async def __aexit__(self, exc_type, exc, traceback):
        return None

    async def post(self, url, headers=None, json=None):
        self.request_payload = json

        if self.error:
            raise self.error

        return httpx.Response(
            200,
            json=self.response_body,
            request=httpx.Request("POST", url),
        )


def configure_mock(
    monkeypatch,
    response_body: dict | None = None,
    error: Exception | None = None,
) -> MockGeminiClient:
    mock_client = MockGeminiClient(
        response_body=response_body,
        error=error,
    )

    monkeypatch.setattr(
        gemini_extractor.settings,
        "GEMINI_API_KEY",
        "test-gemini-key",
    )

    monkeypatch.setattr(
        gemini_extractor.httpx,
        "AsyncClient",
        lambda **kwargs: mock_client,
    )

    return mock_client


@pytest.mark.anyio
async def test_extracts_valid_customer_not_reachable_details(
    monkeypatch,
) -> None:
    configure_mock(
        monkeypatch,
        make_response(
            {
                "availability": "unavailable",
                "delivery_date": "2026-12-28",
                "delivery_slot": "afternoon",
            }
        ),
    )

    extractor = GeminiExtractor()

    result = await extractor.extract(
        make_conversation(),
        "I am not home today. Deliver on 2026-12-28 afternoon.",
        today=date(2026, 12, 27),
    )

    assert result == {
        "availability": "unavailable",
        "delivery_date": "2026-12-28",
        "delivery_slot": "afternoon",
    }


@pytest.mark.anyio
async def test_rejects_fields_not_allowed_for_reason_code(
    monkeypatch,
) -> None:
    configure_mock(
        monkeypatch,
        make_response(
            {
                "availability": "available",
                "delivery_slot": "evening",
                "pincode": "600001",
                "payment_readiness": "prefers_prepaid",
                "unknown_field": "unexpected",
            }
        ),
    )

    result = await GeminiExtractor().extract(
        make_conversation(),
        "I am available in the evening.",
    )

    assert result == {
        "availability": "available",
        "delivery_slot": "evening",
    }


@pytest.mark.anyio
@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("availability", "maybe"),
        ("delivery_slot", "midnight"),
        ("delivery_intent", "uncertain"),
        ("payment_readiness", "cash"),
    ],
)
async def test_rejects_invalid_enum_values(
    monkeypatch,
    field: str,
    value: str,
) -> None:
    configure_mock(
        monkeypatch,
        make_response({field: value}),
    )

    reason_code = (
        NDRReasonCode.CUSTOMER_REFUSED
        if field == "delivery_intent"
        else NDRReasonCode.COD_NOT_READY
        if field == "payment_readiness"
        else NDRReasonCode.CUSTOMER_NOT_REACHABLE
    )

    result = await GeminiExtractor().extract(
        make_conversation(reason_code),
        "Synthetic customer message.",
    )

    assert field not in result


@pytest.mark.anyio
@pytest.mark.parametrize(
    "value",
    [
        "28-12-2026",
        "2026-02-30",
        "2026-12-28T10:00:00",
        "not-a-date",
    ],
)
async def test_rejects_invalid_delivery_dates(
    monkeypatch,
    value: str,
) -> None:
    configure_mock(
        monkeypatch,
        make_response({"delivery_date": value}),
    )

    result = await GeminiExtractor().extract(
        make_conversation(),
        "Please deliver later.",
    )

    assert "delivery_date" not in result


@pytest.mark.anyio
@pytest.mark.parametrize(
    "value",
    [
        "12345",
        "1234567",
        "ABCDEF",
        "60000A",
    ],
)
async def test_rejects_invalid_pincodes(
    monkeypatch,
    value: str,
) -> None:
    configure_mock(
        monkeypatch,
        make_response({"pincode": value}),
    )

    result = await GeminiExtractor().extract(
        make_conversation(NDRReasonCode.ADDRESS_ISSUE),
        "My pincode is invalid.",
    )

    assert "pincode" not in result


@pytest.mark.anyio
async def test_rejects_non_string_and_empty_values(
    monkeypatch,
) -> None:
    configure_mock(
        monkeypatch,
        make_response(
            {
                "availability": "   ",
                "delivery_slot": 123,
                "delivery_date": None,
            }
        ),
    )

    result = await GeminiExtractor().extract(
        make_conversation(),
        "Synthetic customer message.",
    )

    assert result == {}


@pytest.mark.anyio
async def test_rejects_values_longer_than_300_characters(
    monkeypatch,
) -> None:
    configure_mock(
        monkeypatch,
        make_response({"landmark": "A" * 301}),
    )

    result = await GeminiExtractor().extract(
        make_conversation(NDRReasonCode.ADDRESS_ISSUE),
        "My landmark is available.",
    )

    assert result == {}


@pytest.mark.anyio
async def test_returns_empty_dict_when_api_key_is_missing(
    monkeypatch,
) -> None:
    monkeypatch.setattr(
        gemini_extractor.settings,
        "GEMINI_API_KEY",
        "",
    )

    result = await GeminiExtractor().extract(
        make_conversation(),
        "I am available.",
    )

    assert result == {}


@pytest.mark.anyio
async def test_returns_empty_dict_for_malformed_json(
    monkeypatch,
) -> None:
    configure_mock(
        monkeypatch,
        {
            "candidates": [
                {
                    "content": {
                        "parts": [
                            {"text": "not valid JSON"}
                        ]
                    }
                }
            ]
        },
    )

    result = await GeminiExtractor().extract(
        make_conversation(),
        "I am available.",
    )

    assert result == {}


@pytest.mark.anyio
async def test_returns_empty_dict_when_response_candidates_are_missing(
    monkeypatch,
) -> None:
    configure_mock(
        monkeypatch,
        {"candidates": []},
    )

    result = await GeminiExtractor().extract(
        make_conversation(),
        "I am available.",
    )

    assert result == {}


@pytest.mark.anyio
async def test_returns_empty_dict_on_http_error(
    monkeypatch,
) -> None:
    configure_mock(
        monkeypatch,
        error=httpx.HTTPStatusError(
            "Simulated API failure",
            request=httpx.Request(
                "POST",
                "https://example.test/gemini",
            ),
            response=httpx.Response(
                500,
                request=httpx.Request(
                    "POST",
                    "https://example.test/gemini",
                ),
            ),
        ),
    )

    result = await GeminiExtractor().extract(
        make_conversation(),
        "I am available.",
    )

    assert result == {}


def test_customer_not_reachable_allows_delivery_date() -> None:
    assert ALLOWED_FIELDS[
        NDRReasonCode.CUSTOMER_NOT_REACHABLE
    ] == {
        "availability",
        "delivery_date",
        "delivery_slot",
    }


@pytest.mark.anyio
async def test_prompt_contains_customer_message_and_today(
    monkeypatch,
) -> None:
    mock_client = configure_mock(
        monkeypatch,
        make_response({"availability": "unavailable"}),
    )

    await GeminiExtractor().extract(
        make_conversation(),
        "Aaj ghar par nahi hoon.",
        today=date(2026, 12, 27),
    )

    prompt_text = mock_client.request_payload[
        "contents"
    ][0]["parts"][0]["text"]

    prompt = json.loads(prompt_text)

    assert prompt["customer_message"] == "Aaj ghar par nahi hoon."
    assert prompt["today"] == "2026-12-27"
    assert "availability" in prompt["allowed_fields"]
