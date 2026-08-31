from __future__ import annotations

from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True)
class SearchHit:
    event_id: str
    summary: str
    risk_level: str
    score: float


@dataclass(frozen=True)
class RiskDecision:
    action: str
    reason: str


def decide_action(hits: list[SearchHit]) -> RiskDecision:
    risky = next((hit for hit in hits if hit.risk_level == "high" and hit.score >= 0.75), None)
    if risky:
        return RiskDecision(
            action="manual_review",
            reason=f"High-risk payment pattern matched event {risky.event_id}",
        )
    return RiskDecision(action="allow", reason="No high-confidence risk pattern matched")


def matches_to_hits(query_data: dict[str, Any], rerank_data: dict[str, Any]) -> list[SearchHit]:
    matches = query_data.get("items", [])
    reranked = rerank_data.get("results", [])
    rerank_scores = {
        int(item.get("index", position)): float(item.get("score", 0.0))
        for position, item in enumerate(reranked)
    }
    hits: list[SearchHit] = []
    for index, match in enumerate(matches):
        metadata = match.get("metadata") or {}
        hits.append(
            SearchHit(
                event_id=str(match.get("id", "unknown")),
                summary=str(metadata.get("summary", "")),
                risk_level=str(metadata.get("risk_level", "low")),
                score=rerank_scores.get(index, float(match.get("score", 0.0))),
            )
        )
    return sorted(hits, key=lambda hit: hit.score, reverse=True)
