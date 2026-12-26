import logging

from app.integrations.tms_client import TMSClient
from app.schemas.ndr import NDRPageSchema, NDRRecordSchema

logger = logging.getLogger(__name__)


class NDRService:
    """Retrieves and validates paginated NDR records from the TMS."""

    def __init__(
        self,
        tms_client: TMSClient,
        per_page: int = 50,
    ) -> None:
        if per_page < 1:
            raise ValueError("per_page must be greater than zero")

        self.tms_client = tms_client
        self.per_page = per_page

    async def fetch_page(self, page: int) -> NDRPageSchema:
        """Fetch and validate one page of NDR records."""

        response = await self.tms_client.get(
            "/v1/ndr",
            params={
                "page": page,
                "per_page": self.per_page,
            },
        )

        return NDRPageSchema.model_validate(response.json())

    async def find_by_awb(
        self,
        awb: str,
    ) -> NDRRecordSchema | None:
        """Find one NDR record by AWB using pagination."""

        normalized_awb = awb.strip()

        if not normalized_awb:
            raise ValueError("AWB cannot be empty")

        page_number: int | None = 1

        while page_number is not None:
            page = await self.fetch_page(page_number)

            for record in page.data:
                if record.awb == normalized_awb:
                    return record

            page_number = page.next_page

        return None

    async def fetch_all(self) -> list[NDRRecordSchema]:
        """Retrieve all available NDR records using pagination."""

        records: list[NDRRecordSchema] = []
        page_number = 1

        while page_number is not None:
            logger.info("Fetching NDR page %s", page_number)

            page = await self.fetch_page(page_number)

            records.extend(page.data)

            logger.info(
                "Fetched %s records from page %s",
                len(page.data),
                page.page,
            )

            page_number = page.next_page

        logger.info("Completed NDR retrieval. Total records: %s", len(records))

        return records
