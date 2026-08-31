from __future__ import annotations

import asyncio
from typing import Any

import httpx
from openai import AsyncOpenAI


class InfraiError(Exception):
    def __init__(self, code: str, detail: dict[str, Any], status_code: int) -> None:
        super().__init__(detail.get("message", code))
        self.code = code
        self.detail = detail
        self.status_code = status_code


class InfraiGateway:
    def __init__(self, api_key: str, client: httpx.AsyncClient | None = None) -> None:
        self._api_key = api_key
        self._http = client or httpx.AsyncClient(base_url="https://api.infrai.cc")
        self._owns_http = client is None
        self._openai = AsyncOpenAI(api_key=api_key, base_url="https://api.infrai.cc/v1")

    async def close(self) -> None:
        if self._owns_http:
            await self._http.aclose()
        await self._openai.close()

    async def embed(self, text: str) -> list[float]:
        response = await self._openai.embeddings.create(
            model="text-embedding-3-small",
            input=text,
        )
        return response.data[0].embedding

    async def create_collection(self, collection: str, dimension: int) -> dict[str, Any]:
        return await self._post(
            "/v1/vector/collection/create",
            {"collection": collection, "dimension": dimension, "metric": "cosine", "metadata": {}},
            idempotency_key=f"collection:{collection}:{dimension}",
        )

    async def upsert(self, collection: str, vectors: list[dict[str, Any]]) -> dict[str, Any]:
        stable_ids = ",".join(str(vector["id"]) for vector in vectors)
        return await self._post(
            "/v1/vector/upsert",
            {"collection": collection, "vectors": vectors},
            idempotency_key=f"upsert:{collection}:{stable_ids}",
        )

    async def query(
        self, collection: str, embedding: list[float], top_k: int
    ) -> dict[str, Any]:
        return await self._post(
            "/v1/vector/query",
            {
                "collection": collection,
                "embedding": embedding,
                "top_k": top_k,
                "filter": {},
                "include_metadata": True,
            },
        )

    async def rerank(self, query: str, candidates: list[str], top_k: int) -> dict[str, Any]:
        return await self._post(
            "/v1/ai/rerank",
            {"query": query, "candidates": candidates, "top_k": top_k, "model": "auto", "vendor": "auto"},
        )

    async def _post(
        self,
        path: str,
        body: dict[str, Any],
        idempotency_key: str | None = None,
    ) -> dict[str, Any]:
        headers = {"Authorization": f"Bearer {self._api_key}"}
        if idempotency_key:
            headers["Idempotency-Key"] = idempotency_key

        for attempt in range(4):
            response = await self._http.request(method="POST", url=path, json=body, headers=headers)
            try:
                envelope = response.json()
            except ValueError:
                response.raise_for_status()
                raise RuntimeError("Infrai returned a non-JSON response")

            if not envelope.get("ok"):
                if response.status_code == 429 and attempt < 3:
                    retry_after = response.headers.get("Retry-After")
                    delay = float(retry_after) if retry_after else 0.5 * (2**attempt)
                    await asyncio.sleep(delay)
                    continue
                error = envelope.get("error") or {}
                raise InfraiError(error.get("code", "INFRAI_REJECTED"), error, response.status_code)

            if response.status_code >= 500:
                response.raise_for_status()
            return envelope.get("data") or {}

        raise RuntimeError("Retry budget exhausted")
