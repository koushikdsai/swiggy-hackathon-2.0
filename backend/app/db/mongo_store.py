"""MongoDB adapter for kitchen_profiles, weekly_menus, and reviews.
Falls back seamlessly to in-memory dicts when MongoDB is unreachable.
"""
from __future__ import annotations

import time
from datetime import datetime, timezone
from typing import Any

from app.config import get_settings


class MongoStore:
    def __init__(self) -> None:
        self._client = None
        self._db = None
        self._connected = False
        self._last_error: str | None = None
        # Fallback in-memory collections
        self._profiles: dict[str, dict[str, Any]] = {}
        self._menus: dict[str, dict[str, Any]] = {}
        self._reviews: dict[str, list[dict[str, Any]]] = {}
        self._connect()

    def _connect(self) -> None:
        settings = get_settings()
        try:
            from pymongo import MongoClient  # type: ignore
            client = MongoClient(settings.mongo_url, serverSelectionTimeoutMS=800)
            client.admin.command("ping")
            self._client = client
            self._db = client[settings.mongo_db]
            self._connected = True
            self._last_error = None
        except Exception as exc:
            self._connected = False
            self._last_error = f"Fallback active ({type(exc).__name__}: MongoDB unreachable)"

    def reset_fallback(self) -> None:
        self._profiles.clear()
        self._menus.clear()
        self._reviews.clear()
        if self._connected and self._db is not None:
            try:
                self._db.kitchen_profiles.delete_many({})
                self._db.weekly_menus.delete_many({})
                self._db.reviews.delete_many({})
            except Exception:
                self._connected = False

    def upsert_profile(self, kitchen_id: str, profile: dict[str, Any]) -> None:
        doc = {**profile, "kitchen_id": kitchen_id}
        self._profiles[kitchen_id] = doc
        if self._connected and self._db is not None:
            try:
                self._db.kitchen_profiles.update_one(
                    {"kitchen_id": kitchen_id}, {"$set": doc}, upsert=True
                )
            except Exception as exc:
                self._connected = False
                self._last_error = str(exc)[:140]

    def get_profile(self, kitchen_id: str) -> dict[str, Any]:
        if self._connected and self._db is not None:
            try:
                doc = self._db.kitchen_profiles.find_one({"kitchen_id": kitchen_id}, {"_id": 0})
                if doc:
                    return doc
            except Exception:
                self._connected = False
        return self._profiles.get(kitchen_id, {
            "kitchen_id": kitchen_id,
            "photos": [],
            "hygiene_notes": "Routine FSSAI checks complete",
            "cuisine_tags": ["Homestyle"],
            "documents": [],
        })

    def upsert_weekly_menu(self, kitchen_id: str, days: list[dict[str, Any]]) -> None:
        doc = {
            "kitchen_id": kitchen_id,
            "days": days,
            "updated_at": datetime.now(timezone.utc).isoformat(),
        }
        self._menus[kitchen_id] = doc
        if self._connected and self._db is not None:
            try:
                self._db.weekly_menus.update_one(
                    {"kitchen_id": kitchen_id}, {"$set": doc}, upsert=True
                )
            except Exception as exc:
                self._connected = False
                self._last_error = str(exc)[:140]

    def get_weekly_menu(self, kitchen_id: str) -> dict[str, Any]:
        if self._connected and self._db is not None:
            try:
                doc = self._db.weekly_menus.find_one({"kitchen_id": kitchen_id}, {"_id": 0})
                if doc:
                    return doc
            except Exception:
                self._connected = False
        return self._menus.get(kitchen_id, {"kitchen_id": kitchen_id, "days": []})

    def add_review(self, kitchen_id: str, review: dict[str, Any]) -> None:
        doc = {
            **review,
            "kitchen_id": kitchen_id,
            "created_at": review.get("created_at") or datetime.now(timezone.utc).isoformat(),
        }
        self._reviews.setdefault(kitchen_id, []).insert(0, doc)
        if self._connected and self._db is not None:
            try:
                self._db.reviews.insert_one({**doc})
            except Exception as exc:
                self._connected = False
                self._last_error = str(exc)[:140]

    def get_reviews(self, kitchen_id: str, limit: int = 20) -> list[dict[str, Any]]:
        if self._connected and self._db is not None:
            try:
                docs = list(
                    self._db.reviews.find({"kitchen_id": kitchen_id}, {"_id": 0})
                    .sort("created_at", -1)
                    .limit(limit)
                )
                return docs
            except Exception:
                self._connected = False
        return self._reviews.get(kitchen_id, [])[:limit]

    def probe(self) -> dict[str, Any]:
        t0 = time.perf_counter()
        if self._connected and self._db is not None:
            try:
                self._db.command("ping")
                return {
                    "name": "MongoDB",
                    "role": "kitchen_profiles, weekly_menus, reviews",
                    "status": "connected",
                    "mode": "mongodb",
                    "latency_ms": round((time.perf_counter() - t0) * 1000, 1),
                    "message": "Connected to MongoDB",
                }
            except Exception as exc:
                self._connected = False
                self._last_error = str(exc)[:140]
        return {
            "name": "MongoDB",
            "role": "kitchen_profiles, weekly_menus, reviews",
            "status": "fallback",
            "mode": "in_memory",
            "latency_ms": round((time.perf_counter() - t0) * 1000, 1),
            "message": self._last_error or "Using in-memory document fallback (core flow unaffected)",
        }


mongo_store = MongoStore()
