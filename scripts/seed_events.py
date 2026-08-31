from __future__ import annotations

import asyncio
import os

from fintech_search.infrai_gateway import InfraiGateway


EVENTS = [
    {
        "id": "pay_1042",
        "summary": "Card payment followed by three rapid retries from a new device",
        "risk_level": "high",
        "amount_minor": 245000,
        "currency": "USD",
    },
    {
        "id": "pay_1043",
        "summary": "Recurring subscription payment from a recognized device",
        "risk_level": "low",
        "amount_minor": 2900,
        "currency": "USD",
    },
]


async def seed() -> None:
    api_key = os.environ.get("INFRAI_API_KEY")
    if not api_key:
        raise RuntimeError("Set INFRAI_API_KEY before seeding")
    gateway = InfraiGateway(api_key)
    try:
        embedded = [(event, await gateway.embed(event["summary"])) for event in EVENTS]
        dimension = len(embedded[0][1])
        await gateway.create_collection("payment-events", dimension)
        vectors = [
            {
                "id": event["id"],
                "embedding": embedding,
                "metadata": {
                    "summary": event["summary"],
                    "risk_level": event["risk_level"],
                    "amount_minor": event["amount_minor"],
                    "currency": event["currency"],
                },
            }
            for event, embedding in embedded
        ]
        await gateway.upsert("payment-events", vectors)
        print(f"Indexed {len(vectors)} payment events")
    finally:
        await gateway.close()


if __name__ == "__main__":
    asyncio.run(seed())
