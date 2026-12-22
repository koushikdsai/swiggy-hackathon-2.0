"""Qdrant + FastEmbed (BAAI/bge-small-en-v1.5) semantic dish recommendation adapter.
Uses real Qdrant & FastEmbed when installed/reachable; falls back cleanly to a
deterministic local cosine-similarity scorer over dish attributes & tags.
"""
from __future__ import annotations

import math
import re
import time
from collections import Counter
from typing import Any

from app.config import get_settings

SYNONYMS = {
    "light": ["steamed", "idli", "poha", "upma", "dosa", "salad", "curd", "khichdi", "appam", "rasam", "pongal"],
    "south": ["south", "indian", "idli", "dosa", "sambar", "rasam", "appam", "upma", "pongal", "kerala", "avial", "puttu", "uthappam", "chettinad"],
    "comfort": ["dal", "khichdi", "rajma", "chawal", "curd", "homestyle", "paratha", "roti", "rice", "tadka"],
    "spicy": ["chettinad", "pepper", "masala", "biryani", "curry", "chole", "tikka", "kadai", "sambhar"],
    "protein": ["paneer", "chicken", "egg", "rajma", "chole", "dal", "biryani", "tikka", "sprouts"],
    "breakfast": ["idli", "dosa", "poha", "upma", "paratha", "appam", "puttu", "pongal", "egg"],
}


def _tokenize(text: str) -> Counter[str]:
    words = re.findall(r"[a-z0-9]+", text.lower())
    counts: Counter[str] = Counter()
    for w in words:
        counts[w] += 1
        for root, syns in SYNONYMS.items():
            if w == root or w in syns:
                counts[f"syn:{root}"] += 0.65
    return counts


def _cosine_counts(a: Counter[str], b: Counter[str]) -> float:
    dot = sum(val * b.get(k, 0.0) for k, val in a.items())
    na = math.sqrt(sum(v * v for v in a.values()))
    nb = math.sqrt(sum(v * v for v in b.values()))
    if na == 0 or nb == 0:
        return 0.0
    return dot / (na * nb)


class QdrantStore:
    def __init__(self) -> None:
        self._client = None
        self._embedder = None
        self._connected = False
        self._last_error: str | None = None
        self._docs: dict[str, dict[str, Any]] = {}
        self._connect()

    def _connect(self) -> None:
        settings = get_settings()
        try:
            from qdrant_client import QdrantClient  # type: ignore
            client = QdrantClient(url=settings.qdrant_url, timeout=0.8)
            client.get_collections()
            self._client = client
            if settings.enable_fastembed:
                from fastembed import TextEmbedding  # type: ignore
                self._embedder = TextEmbedding(model_name=settings.fastembed_model)
            self._connected = True
            self._last_error = None
        except Exception as exc:
            self._connected = False
            self._last_error = f"Fallback active ({type(exc).__name__}: Qdrant/FastEmbed unreachable)"

    def reset_fallback(self) -> None:
        self._docs.clear()

    def upsert_dish(self, dish: dict[str, Any]) -> None:
        did = dish["id"]
        text = " ".join([
            dish.get("name", ""),
            dish.get("description", ""),
            dish.get("cuisine", ""),
            dish.get("meal_type", ""),
            " ".join(dish.get("tags", [])),
            dish.get("kitchen_name", ""),
        ])
        self._docs[did] = {**dish, "_text": text, "_tokens": _tokenize(text)}
        if self._connected and self._client is not None and self._embedder is not None:
            try:
                settings = get_settings()
                from qdrant_client.models import Distance, PointStruct, VectorParams  # type: ignore
                vec = list(self._embedder.embed([text]))[0].tolist()
                try:
                    self._client.get_collection(settings.qdrant_collection)
                except Exception:
                    self._client.create_collection(
                        collection_name=settings.qdrant_collection,
                        vectors_config=VectorParams(size=len(vec), distance=Distance.COSINE),
                    )
                self._client.upsert(
                    collection_name=settings.qdrant_collection,
                    points=[PointStruct(id=abs(hash(did)) % (10**12), vector=vec, payload=dish)],
                )
            except Exception as exc:
                self._connected = False
                self._last_error = str(exc)[:140]

    def recommend(
        self,
        query: str,
        veg_only: bool = False,
        verified_kitchen_ids: set[str] | None = None,
        limit: int = 6,
    ) -> dict[str, Any]:
        settings = get_settings()
        if self._connected and self._client is not None and self._embedder is not None:
            try:
                vec = list(self._embedder.embed([query]))[0].tolist()
                hits = self._client.search(
                    collection_name=settings.qdrant_collection,
                    query_vector=vec,
                    limit=limit * 3,
                )
                out = []
                for h in hits:
                    p = h.payload or {}
                    if veg_only and p.get("is_nonveg"):
                        continue
                    if verified_kitchen_ids is not None and p.get("kitchen_id") not in verified_kitchen_ids:
                        continue
                    out.append({**p, "score": round(float(h.score), 3)})
                    if len(out) >= limit:
                        break
                return {
                    "items": out,
                    "engine": f"qdrant + {settings.fastembed_model}",
                    "fallback_message": None,
                }
            except Exception:
                self._connected = False

        q_tokens = _tokenize(query)
        scored: list[dict[str, Any]] = []
        for doc in self._docs.values():
            if veg_only and doc.get("is_nonveg"):
                continue
            if verified_kitchen_ids is not None and doc.get("kitchen_id") not in verified_kitchen_ids:
                continue
            score = _cosine_counts(q_tokens, doc["_tokens"])
            if score > 0:
                clean = {k: v for k, v in doc.items() if not k.startswith("_")}
                scored.append({**clean, "score": round(score, 3)})
        scored.sort(key=lambda x: x["score"], reverse=True)
        return {
            "items": scored[:limit],
            "engine": "local_cosine_fallback",
            "fallback_message": "Semantic recommendations running via local cosine fallback (Qdrant/FastEmbed offline).",
        }

    def probe(self) -> dict[str, Any]:
        t0 = time.perf_counter()
        settings = get_settings()
        if self._connected and self._client is not None:
            try:
                self._client.get_collections()
                return {
                    "name": "Qdrant",
                    "role": f"Vector dish search & recs ({settings.fastembed_model})",
                    "status": "connected",
                    "mode": "qdrant",
                    "latency_ms": round((time.perf_counter() - t0) * 1000, 1),
                    "message": "Connected to Qdrant vector database",
                }
            except Exception as exc:
                self._connected = False
                self._last_error = str(exc)[:140]
        return {
            "name": "Qdrant",
            "role": f"Vector dish search & recs ({settings.fastembed_model})",
            "status": "fallback",
            "mode": "local_cosine",
            "latency_ms": round((time.perf_counter() - t0) * 1000, 1),
            "message": self._last_error or "Using local cosine fallback over indexed dishes",
        }


qdrant_store = QdrantStore()
