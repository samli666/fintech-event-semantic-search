from __future__ import annotations

import os
from contextlib import asynccontextmanager
from datetime import UTC, datetime
from uuid import uuid4

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field

from .infrai_gateway import InfraiError, InfraiGateway
from .risk_decision import SearchHit, decide_action, matches_to_hits

COLLECTION = "payment-events"


class PaymentSearchRequest(BaseModel):
    query: str = Field(min_length=3, max_length=500)
    top_k: int = Field(default=5, ge=1, le=20)


class AuditNotification(BaseModel):
    notification_id: str
    recorded_at: datetime
    action: str
    reason: str
    matched_event_ids: list[str]


class PaymentSearchResponse(BaseModel):
    hits: list[SearchHit]
    notification: AuditNotification


def gateway_from_environment() -> InfraiGateway:
    api_key = os.environ.get("INFRAI_API_KEY")
    if not api_key:
        raise RuntimeError("Set INFRAI_API_KEY before starting the service")
    return InfraiGateway(api_key)


@asynccontextmanager
async def lifespan(app: FastAPI):
    gateway = gateway_from_environment()
    app.state.infrai = gateway
    yield
    await gateway.close()


service = FastAPI(title="Payment Event Search", lifespan=lifespan)


@service.post("/search", response_model=PaymentSearchResponse)
async def search_payments(request: PaymentSearchRequest) -> PaymentSearchResponse:
    gateway: InfraiGateway = service.state.infrai
    try:
        embedding = await gateway.embed(request.query)
        query_data = await gateway.query(COLLECTION, embedding, request.top_k * 2)
        candidates = [
            str((match.get("metadata") or {}).get("summary", ""))
            for match in query_data.get("items", [])
        ]
        rerank_data = await gateway.rerank(request.query, candidates, request.top_k)
    except InfraiError as exc:
        client_status = exc.status_code if 400 <= exc.status_code < 500 else 502
        raise HTTPException(status_code=client_status, detail={"code": exc.code, "message": str(exc)}) from exc

    hits = matches_to_hits(query_data, rerank_data)[: request.top_k]
    decision = decide_action(hits)
    notification = AuditNotification(
        notification_id=str(uuid4()),
        recorded_at=datetime.now(UTC),
        action=decision.action,
        reason=decision.reason,
        matched_event_ids=[hit.event_id for hit in hits],
    )
    return PaymentSearchResponse(hits=hits, notification=notification)
