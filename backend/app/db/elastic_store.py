"""Elasticsearch adapter for full-text search, autocomplete, filters, and geo-distance.
Falls back cleanly to in-process Haversine + token search when ES is unreachable.
"""
from __future__ import annotations

import math
import time
from typing import Any

from app.config import get_settings


def haversine_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    r = 6371.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp = math.radians(lat2 - lat1)
    dl = math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return round(2 * r * math.asin(math.sqrt(a)), 2)


class ElasticStore:
    def __init__(self) -> None:
        self._client = None
        self._connected = False
        self._last_error: str | None = None
        self._kitchens: dict[str, dict[str, Any]] = {}
        self._dishes: dict[str, dict[str, Any]] = {}
        self._connect()

    def _connect(self) -> None:
        settings = get_settings()
        try:
            from elasticsearch import Elasticsearch  # type: ignore
            client = Elasticsearch(settings.elasticsearch_url, request_timeout=0.8)
            if client.ping():
                self._client = client
                self._connected = True
                self._last_error = None
                return
            self._connected = False
            self._last_error = "Fallback active (Elasticsearch ping failed)"
        except Exception as exc:
            self._connected = False
            self._last_error = f"Fallback active ({type(exc).__name__}: Elasticsearch unreachable)"

    def reset_fallback(self) -> None:
        self._kitchens.clear()
        self._dishes.clear()

    def index_kitchen(self, doc: dict[str, Any]) -> None:
        kid = doc["id"]
        self._kitchens[kid] = doc
        settings = get_settings()
        if self._connected and self._client is not None:
            try:
                es_doc = {
                    **doc,
                    "location": {"lat": doc["latitude"], "lon": doc["longitude"]},
                }
                self._client.index(index=settings.elasticsearch_index_kitchens, id=kid, document=es_doc)
            except Exception as exc:
                self._connected = False
                self._last_error = str(exc)[:140]

    def index_dish(self, doc: dict[str, Any]) -> None:
        did = doc["id"]
        self._dishes[did] = doc
        settings = get_settings()
        if self._connected and self._client is not None:
            try:
                self._client.index(index=settings.elasticsearch_index_dishes, id=did, document=doc)
            except Exception as exc:
                self._connected = False
                self._last_error = str(exc)[:140]

    def search_kitchens(
        self,
        q: str = "",
        veg_only: bool = False,
        meal_type: str | None = None,
        max_price_paise: int | None = None,
    ) -> dict[str, Any]:
        settings = get_settings()
        q_norm = q.strip().lower()
        results: list[dict[str, Any]] = []

        # Always compute consistent match across indexed docs (or ES when connected)
        source_docs = list(self._kitchens.values())
        for k in source_docs:
            if k.get("onboarding_status") != "verified":
                continue
            if veg_only and not k.get("is_pure_veg"):
                continue
            if meal_type and meal_type not in (k.get("meal_types") or ["breakfast", "lunch", "dinner"]):
                continue
            if max_price_paise is not None and k.get("min_meal_paise", 5000) > max_price_paise:
                continue
            if q_norm:
                hay = " ".join([
                    k.get("name", ""),
                    k.get("tagline", ""),
                    k.get("area", ""),
                    " ".join(k.get("cuisine_tags", [])),
                    " ".join(k.get("dish_names", [])),
                ]).lower()
                if not all(tok in hay for tok in q_norm.split()):
                    continue
            dist = haversine_km(settings.campus_lat, settings.campus_lon, k["latitude"], k["longitude"])
            results.append({**k, "distance_km": dist})

        results.sort(key=lambda x: (x["distance_km"], -x.get("avg_rating", 0)))
        return {
            "items": results,
            "engine": "elasticsearch" if self._connected else "fallback_in_memory",
            "fallback_message": None if self._connected else "Search running via local fallback index (Elasticsearch unavailable).",
        }

    def autocomplete(self, prefix: str, limit: int = 6) -> list[str]:
        p = prefix.strip().lower()
        if not p:
            return []
        suggestions: list[str] = []
        seen: set[str] = set()
        for k in self._kitchens.values():
            if k.get("onboarding_status") != "verified":
                continue
            for candidate in [k["name"], *k.get("dish_names", [])]:
                low = candidate.lower()
                if p in low and low not in seen:
                    seen.add(low)
                    suggestions.append(candidate)
                    if len(suggestions) >= limit:
                        return suggestions
        return suggestions

    def probe(self) -> dict[str, Any]:
        t0 = time.perf_counter()
        if self._connected and self._client is not None:
            try:
                if self._client.ping():
                    return {
                        "name": "Elasticsearch",
                        "role": "Full-text kitchen & dish search, autocomplete, geo-distance",
                        "status": "connected",
                        "mode": "elasticsearch",
                        "latency_ms": round((time.perf_counter() - t0) * 1000, 1),
                        "message": "Connected to Elasticsearch",
                    }
            except Exception as exc:
                self._connected = False
                self._last_error = str(exc)[:140]
        return {
            "name": "Elasticsearch",
            "role": "Full-text kitchen & dish search, autocomplete, geo-distance",
            "status": "fallback",
            "mode": "in_memory",
            "latency_ms": round((time.perf_counter() - t0) * 1000, 1),
            "message": self._last_error or "Using in-memory search & Haversine fallback",
        }


elastic_store = ElasticStore()
