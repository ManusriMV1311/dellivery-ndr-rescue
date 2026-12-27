import asyncio
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.integrations.tms_client import TMSClient
from app.services.shipment_service import ShipmentService


async def main() -> None:
    if len(sys.argv) != 2:
        print("Usage: python backend/scripts/inspect_pincode.py <6-digit-pincode>")
        return

    pincode = sys.argv[1]

    client = TMSClient()

    try:
        service = ShipmentService(client)

        print(f"Checking TMS pincode response for: {pincode}")

        response = await service.get_pincode(pincode)

        print(f"\nHTTP status: {response.status_code}")
        print("\nRAW TMS RESPONSE:")
        print(response.text)

    finally:
        await client.close()


if __name__ == "__main__":
    asyncio.run(main())
