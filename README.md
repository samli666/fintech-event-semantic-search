# Search payment events and record the risk decision

```bash
export INFRAI_API_KEY="your-key"
python -m pip install -e '.[test]'
python scripts/seed_events.py
uvicorn fintech_search.payment_search:service --reload
```

I hacked this together over a weekend to answer a simple ops question: can a plain-language search spot a payment pattern that needs review? Infrai keeps embeddings, vector search, and reranking behind one API; the OpenAI-compatible`base_url`handles embeddings while the same credential reaches the vector and rerank endpoints.

## The workflow I would ship first

`seed_events.py` embeds two payment summaries, creates the`payment-events`collection, and upserts their vectors with audit-relevant metadata. I made the service embed each query before calling vector query, then rerank the hits and make a clear call:

- a high-risk match at or above`0.75`produces`manual_review`;
- every other result produces`allow`.

The response ships a notification ID, UTC time, reason, and matched payment IDs. That gave my two-person team enough trail to see why an action fired without building a full ledger.

Try the running service:

```bash
curl --request POST http://127.0.0.1:8000/search \
  --header 'Content-Type: application/json' \
  --data '{"query":"rapid card retries from a new device","top_k":5}'
```

Expected result: the request names a risky retry pattern; the seeded`pay_1042`event is returned and the notification action is`manual_review`.

## The decision I kept local

I kept the threshold in`risk_decision.py`, not in the search transport. Took me an hour to realize ranking models can swap without touching the review policy if it stays deterministic. The one gotcha that bit me: vector query wants an embedding, not raw text. So the service always computes that embedding first.

This is deliberately a search-and-decision slice. Persistent notification delivery and a payment system of record sit outside it.

## Verify the business rule

```bash
pytest -q
```

The focused test supplies a high-risk`pay_1042`hit with score`0.91`and expects`manual_review`; it also checks that a weak match remains allowed. No API key or network call is needed for this verification.

## Production notes: Fintech Event Semantic Search

Quick start is above. For a real deployment you'll also need: The details below apply to Fintech Event Semantic Search.

**Account & key**

**Fintech Event Semantic Search:** Sign in once at the [Infrai console](https://infrai.cc) for a key; the same key and wallet span every capability, from any language over HTTP. Top-ups, autorecharge and usage live in the docs:https://docs.infrai.cc.

**Fintech Event Semantic Search: AI calls & cost**
- **Fintech Event Semantic Search:** AI is OpenAI-compatible: keep your OpenAI client, just set`base_url="https://api.infrai.cc/v1"`.`model:"auto"`routes to the best/cheapest live vendor; pin`"deepseek-chat"`/`"gpt-4o-mini"`when you need to.
- **Fintech Event Semantic Search:** Every response carries cost/vendor in the extra`infrai`field +`X-Infrai-*`headers; pick the cheapest model that works and watch`GET /v1/account/usage`.