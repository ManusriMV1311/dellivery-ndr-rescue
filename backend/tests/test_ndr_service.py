
import asyncio

import httpx
from app.integrations.tms_client import TMSClient
from app.services.ndr_service import NDRService


def make_record(awb: str) -> dict:
    return {
        "ndr_id": f"ndr-{awb}",
        "awb": awb,
        "brand": "test-brand",
        "reason_code": "CUSTOMER_NOT_REACHABLE",
        "courier_remark": "Customer unavailable",
        "attempt_no": 1,
        "attempted_at": "2026-12-22T10:30:00Z",
        "payment_mode": "COD",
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
        "items": [
            {
                "sku": "SKU-001",
                "name": "Test Product",
                "qty": 1,
            }
        ],
    }


def test_fetch_all_follows_pagination() -> None:
    requested_pages: list[int] = []

    def handler(request: httpx.Request) -> httpx.Response:
        page_number = int(request.url.params["page"])
        requested_pages.append(page_number)

        if page_number == 1:
            return httpx.Response(
                200,
                json={
                    "data": [make_record("awb-001")],
                    "page": 1,
                    "per_page": 1,
                    "total": 2,
                    "next_page": 2,
                },
            )

        return httpx.Response(
            200,
            json={
                "data": [make_record("awb-002")],
                "page": 2,
                "per_page": 1,
                "total": 2,
                "next_page": None,
            },
        )

    async def run_test() -> None:
        client = TMSClient(transport=httpx.MockTransport(handler))

        try:
            service = NDRService(client, per_page=1)
            records = await service.fetch_all()

            assert len(records) == 2
            assert [record.awb for record in records] == [
                "awb-001",
                "awb-002",
            ]
            assert requested_pages == [1, 2]
        finally:
            await client.close()

    asyncio.run(run_test())


def test_fetch_all_handles_empty_dataset() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            json={
                "data": [],
                "page": 1,
                "per_page": 50,
                "total": 0,
                "next_page": None,
            },
        )

    async def run_test() -> None:
        client = TMSClient(transport=httpx.MockTransport(handler))

        try:
            service = NDRService(client)
            records = await service.fetch_all()

            assert records == []
        finally:
            await client.close()

    asyncio.run(run_test())
