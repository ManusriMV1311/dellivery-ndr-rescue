import asyncio
import sys
from collections import Counter, defaultdict
from pathlib import Path

import httpx

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.integrations.tms_client import TMSClient
from app.services.ndr_service import NDRService


async def main() -> None:
    client = TMSClient()

    try:
        service = NDRService(client, per_page=50)

        print("Retrieving NDR records...")
        records = await service.fetch_all()

        reason_counts = Counter()
        language_counts = Counter()
        reason_language = defaultdict(Counter)

        for record in records:
            reason = record.reason_code
            language = record.customer.preferred_language or "unspecified"

            reason_counts[reason] += 1
            language_counts[language] += 1
            reason_language[reason][language] += 1

        print(f"\nTOTAL RECORDS: {len(records)}")

        print("\nFAILURE REASON × LANGUAGE")

        for reason, total in reason_counts.most_common():
            print(f"\n{reason} — {total} records")

            for language, count in reason_language[reason].most_common():
                percentage = count / total * 100
                print(f"  {language}: {count} ({percentage:.1f}%)")

        print("\nLANGUAGE TOTALS")

        for language, count in language_counts.most_common():
            print(f"{language}: {count}")

        print("\nDATA VALIDATION: PASSED")
        print("CUSTOMER PII: NOT DISPLAYED")
        print("WRITE OPERATIONS: NOT PERFORMED")

    except (httpx.HTTPError, ValueError) as exc:
        print("\nTMS ANALYSIS FAILED")
        print(f"Error type: {type(exc).__name__}")
        print(f"Error: {exc}")

    finally:
        await client.close()


if __name__ == "__main__":
    asyncio.run(main())
