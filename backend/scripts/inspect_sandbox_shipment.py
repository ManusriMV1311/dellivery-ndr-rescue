import asyncio
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.integrations.tms_client import TMSClient
from app.services.shipment_service import ShipmentService

AWB = "DLVS41149B6E"


async def main() -> None:
    client = TMSClient()

    try:
        service = ShipmentService(client)

        print(f"Fetching shipment through ShipmentService: {AWB}")

        shipment = await service.get_shipment(AWB)

        print("\nVALIDATED SHIPMENT:")
        print(f"AWB: {shipment.awb}")
        print(f"Brand: {shipment.brand}")
        print(f"Status: {shipment.status}")
        print(f"Payment mode: {shipment.payment_mode}")
        print(f"COD amount: {shipment.cod_amount}")
        print(f"Opted out: {shipment.opted_out}")
        print(f"Timeline events: {len(shipment.timeline)}")

    finally:
        await client.close()


if __name__ == "__main__":
    asyncio.run(main())
