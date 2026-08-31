from fintech_search.risk_decision import SearchHit, decide_action


def test_high_confidence_risk_match_requires_manual_review() -> None:
    hits = [
        SearchHit(
            event_id="pay_1042",
            summary="Card payment followed by rapid retries",
            risk_level="high",
            score=0.91,
        )
    ]

    decision = decide_action(hits)

    assert decision.action == "manual_review"
    assert "pay_1042" in decision.reason


def test_weak_match_remains_allowed() -> None:
    hits = [
        SearchHit(
            event_id="pay_1043",
            summary="Recognized subscription payment",
            risk_level="high",
            score=0.41,
        )
    ]

    assert decide_action(hits).action == "allow"
