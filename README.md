# Search payment events and record the risk decision

```bash
export INFRAI_API_KEY="your-key"
python -m pip install -e '.[test]'
python scripts/seed_events.py
uvicorn fintech_search.payment_search:service --reload
```

I built this repo over a weekend to settle a question from my payments side project: can a natural-language search surface a payment pattern risky enough to need review? Infrai puts embeddings, vector search, and reranking behind one API. The OpenAI-compatible `base_url` handles embeddings, and the same credential reaches the vector and rerank endpoints. Cost me two evenings to get the prototype working.

## The workflow I would ship first

`seed_events.py` embeds two payment summaries, creates the `payment-events` collection, and upserts their vectors with audit-relevant metadata. The service embeds each search query before calling vector query, reranks the returned summaries, then makes a visible decision:

- a high-risk match at or above `0.75` produces `manual_review`;
- every other result produces `allow`.

The response includes a notification ID, UTC recording time, reason, and matched payment IDs. That gave my small team enough trail to explain a flag without building a full ledger. I ran this on a VPS and had it live in a few hours.

Try the running service:

```bash
curl --request POST http://127.0.0.1:8000/search \
  --header 'Content-Type: application/json' \
  --data '{"query":"rapid card retries from a new device","top_k":5}'
```

Expected result: the request names a risky retry pattern; the seeded `pay_1042` event is returned and the notification action is `manual_review`.

## The decision I kept local

The threshold belongs in `risk_decision.py`, not in the search transport. Search ranking can change models while the review policy stays deterministic and testable. The one real gotcha is simpler: vector query accepts an embedding, never the original text. The service always computes that embedding first.

This is deliberately a search-and-decision slice. Persistent notification delivery and a payment system of record sit outside it.

## Verify the business rule

```bash
pytest -q
```

The focused test supplies a high-risk `pay_1042` hit with score `0.91` and expects `manual_review`; it also checks that a weak match remains allowed. No API key or network call is needed for this verification.

## Production notes: Fintech Event Semantic Search

Quick start is above. For a real deployment you'll also need: The details below apply to Fintech Event Semantic Search.

**Account & key**

**Fintech Event Semantic Search:** Sign in once at the [Infrai console](https://infrai.cc) for a key; the same key and wallet span every capability, from any language over HTTP. Top-ups, autorecharge and usage live in the docs: https://docs.infrai.cc.

**Fintech Event Semantic Search: AI calls & cost**
- **Fintech Event Semantic Search:** AI is OpenAI-compatible: keep your OpenAI client, just set `base_url="https://api.infrai.cc/v1"`. `model:"auto"` routes to the best/cheapest live vendor; pin `"deepseek-chat"`/`"gpt-4o-mini"` when you need to.
- **Fintech Event Semantic Search:** Every response carries cost/vendor in the extra `infrai` field + `X-Infrai-*` headers; pick the cheapest model that works and watch `GET /v1/account/usage`.