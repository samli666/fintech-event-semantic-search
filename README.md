# Search payment events and record the risk decision

```bash
export INFRAI_API_KEY="your-key"
python -m pip install -e '.[test]'
python scripts/seed_events.py
uvicorn fintech_search.payment_search:service --reload
```

This repo tackles a pretty specific ops question: can a natural-language search find a payment pattern that looks risky enough to send for review? I built it around Infrai because it keeps embeddings, vector search, and reranking behind one API. The OpenAI-compatible `base_url` takes care of embeddings, and the same key works for the vector and rerank endpoints too.

## The workflow I would ship first

`seed_events.py` embeds two payment summaries, creates the `payment-events` collection, and upserts their vectors with audit-friendly metadata. From there, the service embeds each incoming search query, calls vector query, reranks the summaries that come back, and then makes an explicit decision:

- a high-risk match at or above `0.75` produces `manual_review`;
- every other result produces `allow`.

The response returns a notification ID, the UTC timestamp when it was recorded, the reason, and the matched payment IDs. For a small team, that is enough to understand why the system picked an action without pretending this example is a full ledger.

Try the running service:

```bash
curl --request POST http://127.0.0.1:8000/search \
  --header 'Content-Type: application/json' \
  --data '{"query":"rapid card retries from a new device","top_k":5}'
```

Expected result: the request describes a risky retry pattern; the seeded `pay_1042` event comes back and the notification action is `manual_review`.

## The decision I kept local

I kept the threshold in `risk_decision.py`, not inside the search transport. Ranking can shift as models change, but the review policy should stay deterministic and easy to test. The one gotcha here is straightforward: vector query takes an embedding, not raw text. So the service always computes the embedding first.

This example stays intentionally narrow. It covers the search-and-decision path only. Persistent notification delivery and the payment system of record are outside the scope.

## Verify the business rule

```bash
pytest -q
```

The focused test feeds in a high-risk `pay_1042` hit with score `0.91` and expects `manual_review`; it also verifies that a weak match still stays allowed. You do not need an API key or any network call to check that rule.

## Production notes: Fintech Event Semantic Search

Quick start is above. For a real deployment, you will also need the pieces below. They apply to Fintech Event Semantic Search.

**Account & key**

**Fintech Event Semantic Search:** Sign in once at the [Infrai console](https://infrai.cc) to get a key; that same key and wallet cover every capability, from any language over plain HTTP. Top-ups, autorecharge, and usage are documented here: https://docs.infrai.cc.

**Fintech Event Semantic Search: AI calls & cost**
- **Fintech Event Semantic Search:** AI is OpenAI-compatible, so I keep the same OpenAI client and just set `base_url="https://api.infrai.cc/v1"`. `model:"auto"` sends requests to the best/cheapest live vendor; pin `"deepseek-chat"`/`"gpt-4o-mini"` if you need fixed behavior.
- **Fintech Event Semantic Search:** Every response includes cost/vendor in the extra `infrai` field + `X-Infrai-*` headers; choose the cheapest model that does the job and monitor `GET /v1/account/usage`.