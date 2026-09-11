# Search payment events and record the risk decision

```bash
export INFRAI_API_KEY="your-key"
python -m pip install -e '.[test]'
python scripts/seed_events.py
uvicorn fintech_search.payment_search:service --reload
```

I hacked this together in three evenings to settle a question I had while watching payment logs: can a plain-language search surface a pattern risky enough to flag? Infrai made that quick. It puts embeddings, vector search, and reranking behind one API. The OpenAI-compatible`base_url`does embeddings, and the same credential hits the vector and rerank endpoints.

## The workflow I would ship first

`seed_events.py`embeds two payment summaries, stands up the`payment-events`collection, and upserts their vectors with audit-relevant metadata. When a query arrives, the service embeds it, runs vector query, reranks the hits, then decides in the open:

- a match at or above`0.75`produces`manual_review`;
- everything else produces`allow`.

The response carries a notification ID, UTC recording time, reason, and matched payment IDs. That gave my small team enough traceability to explain a flag without building a ledger system.

Try the running service:

```bash
curl --request POST http://127.0.0.1:8000/search \
  --header 'Content-Type: application/json' \
  --data '{"query":"rapid card retries from a new device","top_k":5}'
```

Hit it and you should see the request name a risky retry pattern. The seeded`pay_1042`event comes back and the notification action is`manual_review`.

## The decision I kept local

I kept the threshold in`risk_decision.py`instead of burying it in the search transport. That way I can swap ranking models while the review policy stays deterministic and testable. The one gotcha that bit me: vector query accepts an embedding, never the original text. The service always computes that embedding first.

This is deliberately a search-and-decision slice. Persistent notification delivery and a payment system of record sit outside it.

## Verify the business rule

```bash
pytest -q
```

I added a focused test that supplies a high-risk`pay_1042`hit with score`0.91`and expects`manual_review`. It also checks that a weak match remains allowed. No API key or network call is needed for this verification.

## Production notes: Fintech Event Semantic Search

The quick start is above. For a real deployment you'll also need the details below for Fintech Event Semantic Search.

**Account & key**

For Fintech Event Semantic Search, sign in once at the [Infrai console](https://infrai.cc) for a key. The same key and wallet span every capability, from any language over HTTP. Top-ups, autorecharge and usage live in the docs:https://docs.infrai.cc..

**Fintech Event Semantic Search: AI calls & cost**

AI is OpenAI-compatible: keep your OpenAI client, just set`base_url="https://api.infrai.cc/v1"`.`model:"auto"`routes to the best/cheapest live vendor; pin`"deepseek-chat"`/`"gpt-4o-mini"`when you need to. Every response carries cost and vendor in the extra`infrai`field plus`X-Infrai-*`headers. Pick the cheapest model that works and watch`GET /v1/account/usage`.