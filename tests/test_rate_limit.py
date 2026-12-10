import unittest
from datetime import datetime, timedelta
from typing import cast

import asyncpg
from fastapi import HTTPException

from backend.app.routes.auth import check_rate_limit


class FakeConnection:
    def __init__(self) -> None:
        self.buckets: dict[str, tuple[datetime, int]] = {}

    async def execute(self, query: str, now: datetime) -> str:
        cutoff = now - timedelta(days=1)
        self.buckets = {
            key: value for key, value in self.buckets.items() if value[0] >= cutoff
        }
        return "DELETE 0"

    async def fetchrow(
        self, query: str, client_key: str, now: datetime, cutoff: datetime
    ) -> dict[str, datetime | int]:
        current = self.buckets.get(client_key)
        if current is None or current[0] <= cutoff:
            current = (now, 1)
        else:
            current = (current[0], current[1] + 1)
        self.buckets[client_key] = current
        return {"attempts": current[1], "window_started_at": current[0]}


class FakeAcquire:
    def __init__(self, connection: FakeConnection):
        self.connection = connection

    async def __aenter__(self) -> FakeConnection:
        return self.connection

    async def __aexit__(self, exc_type: object, exc: object, traceback: object) -> bool:
        return False


class FakePool:
    def __init__(self, connection: FakeConnection):
        self.connection = connection

    def acquire(self) -> FakeAcquire:
        return FakeAcquire(self.connection)


class RateLimitTests(unittest.IsolatedAsyncioTestCase):
    async def test_limit_returns_429_and_retry_after(self) -> None:
        pool = cast(asyncpg.Pool, FakePool(FakeConnection()))
        arguments = (pool, "192.0.2.20", "x" * 48, "login", 2, timedelta(minutes=15))
        await check_rate_limit(*arguments)
        await check_rate_limit(*arguments)

        with self.assertRaises(HTTPException) as raised:
            await check_rate_limit(*arguments)

        self.assertEqual(raised.exception.status_code, 429)
        self.assertIn("Retry-After", raised.exception.headers or {})

    async def test_rate_limit_keys_are_scoped_and_hashed(self) -> None:
        connection = FakeConnection()
        pool = cast(asyncpg.Pool, FakePool(connection))
        for scope in ("login", "register"):
            await check_rate_limit(
                pool, "192.0.2.20", "x" * 48, scope, 5, timedelta(minutes=15)
            )

        self.assertEqual(len(connection.buckets), 2)
        self.assertTrue(all(len(key) == 64 for key in connection.buckets))
        self.assertNotIn("192.0.2.20", connection.buckets)
