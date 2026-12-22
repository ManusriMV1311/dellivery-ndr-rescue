
from datetime import datetime

from app.schemas.ndr import NDRPageSchema, NDRRecordSchema


def sample_ndr() -> dict:
    return {
        "ndr_id": "ndr-test-001",
        "awb": "awb-test-001",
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
            "preferred_language": None,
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
                "qty": 2,
            }
        ],
    }


def test_ndr_record_validation() -> None:
    record = NDRRecordSchema.model_validate(sample_ndr())

    assert record.ndr_id == "ndr-test-001"
    assert record.reason_code == "CUSTOMER_NOT_REACHABLE"
    assert record.customer.preferred_language is None
    assert isinstance(record.attempted_at, datetime)
    assert len(record.items) == 1


def test_ndr_page_validation() -> None:
    page = NDRPageSchema.model_validate(
        {
            "data": [sample_ndr()],
            "page": 1,
            "per_page": 50,
            "total": 2000,
            "next_page": 2,
        }
    )

    assert len(page.data) == 1
    assert page.page == 1
    assert page.next_page == 2


def test_ndr_page_accepts_last_page() -> None:
    page = NDRPageSchema.model_validate(
        {
            "data": [],
            "page": 40,
            "per_page": 50,
            "total": 2000,
            "next_page": None,
        }
    )

    assert page.next_page is None
