"""Redis adapter for OTP (5m TTL), sessions, rate limits, idempotency keys,
locks, forecast counters, and pub/sub notifications.
Falls back cleanly to thread-safe in-memory TTL dicts when Redis is unreachable.
"""
from __future__ import annotations

import json
import threading
import time
from typing import Any

from app.config import get_settings


class RedisStore:
    def __init__(self) -> None:
        self._client = None
        self._connected = False
        self._last_error: str | None = None
        self._lock = threading.Lock()
        self._kv: dict[str, tuple[str, float | None]] = {}
        self._connect()

    def _connect(self) -> None:
        settings = get_settings()
        try:
            import redis  # type: ignore
            client = redis.Redis.from_url(
                settings.redis_url,
                decode_responses=True,
                socket_connect_timeout=0.7,
                socket_timeout=0.7,
            )
            client.ping()
            self._client = client
            self._connected = True
            self._last_error = None
        except Exception as exc:
            self._connected = False
            self._last_error = f"Fallback active ({type(exc).__name__}: Redis unreachable)"

    def reset_fallback(self) -> None:
        with self._lock:
            self._kv.clear()
        if self._connected and self._client is not None:
            try:
                self._client.flushdb()
            except Exception:
                self._connected = False

    def set_ex(self, key: str, value: str, ttl_seconds: int) -> None:
        if self._connected and self._client is not None:
            try:
                self._client.setex(key, ttl_seconds, value)
                return
            except Exception:
                self._connected = False
        with self._lock:
            self._kv[key] = (value, time.time() + ttl_seconds)

    def set_nx_ex(self, key: str, value: str, ttl_seconds: int) -> bool:
        if self._connected and self._client is not None:
            try:
                return bool(self._client.set(key, value, nx=True, ex=ttl_seconds))
            except Exception:
                self._connected = False
        with self._lock:
            existing = self._get_mem_locked(key)
            if existing is not None:
                return False
            self._kv[key] = (value, time.time() + ttl_seconds)
            return True

    def _get_mem_locked(self, key: str) -> str | None:
        item = self._kv.get(key)
        if not item:
            return None
        value, exp = item
        if exp is not None and time.time() > exp:
            del self._kv[key]
            return None
        return value

    def get(self, key: str) -> str | None:
        if self._connected and self._client is not None:
            try:
                return self._client.get(key)
            except Exception:
                self._connected = False
        with self._lock:
            return self._get_mem_locked(key)

    def delete(self, key: str) -> None:
        if self._connected and self._client is not None:
            try:
                self._client.delete(key)
                return
            except Exception:
                self._connected = False
        with self._lock:
            self._kv.pop(key, None)

    def incr_with_ttl(self, key: str, ttl_seconds: int) -> int:
        if self._connected and self._client is not None:
            try:
                count = int(self._client.incr(key))
                if count == 1:
                    self._client.expire(key, ttl_seconds)
                return count
            except Exception:
                self._connected = False
        with self._lock:
            cur = self._get_mem_locked(key)
            next_val = int(cur) + 1 if cur is not None else 1
            exp = self._kv[key][1] if (cur is not None and key in self._kv) else time.time() + ttl_seconds
            self._kv[key] = (str(next_val), exp)
            return next_val

    def set_forecast_cache(self, kitchen_id: str, target_date: str, payload: dict[str, Any]) -> None:
        self.set_ex(f"forecast:{kitchen_id}:{target_date}", json.dumps(payload), 86400)

    def get_forecast_cache(self, kitchen_id: str, target_date: str) -> dict[str, Any] | None:
        raw = self.get(f"forecast:{kitchen_id}:{target_date}")
        if not raw:
            return None
        try:
            return json.loads(raw)
        except Exception:
            return None

    def publish(self, channel: str, message: dict[str, Any]) -> None:
        if self._connected and self._client is not None:
            try:
                self._client.publish(channel, json.dumps(message))
            except Exception:
                self._connected = False

    def probe(self) -> dict[str, Any]:
        t0 = time.perf_counter()
        if self._connected and self._client is not None:
            try:
                self._client.ping()
                return {
                    "name": "Redis",
                    "role": "OTP (5m TTL), sessions, locks, idempotency, live forecast cache, pub/sub",
                    "status": "connected",
                    "mode": "redis",
                    "latency_ms": round((time.perf_counter() - t0) * 1000, 1),
                    "message": "Connected to Redis",
                }
            except Exception as exc:
                self._connected = False
                self._last_error = str(exc)[:140]
        return {
            "name": "Redis",
            "role": "OTP (5m TTL), sessions, locks, idempotency, live forecast cache, pub/sub",
            "status": "fallback",
            "mode": "in_memory",
            "latency_ms": round((time.perf_counter() - t0) * 1000, 1),
            "message": self._last_error or "Using in-memory TTL store (rebuildable from PostgreSQL)",
        }


redis_store = RedisStore()
