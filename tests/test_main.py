import asyncio
import unittest
from types import SimpleNamespace
from typing import cast

import asyncpg
from fastapi import HTTPException
from starlette.requests import Request
from starlette.responses import Response

from backend.app.main import add_security_headers, health_check


class FakeConnection:
    def __init__(self, failure: Exception | None = None) -> None:
        self.failure = failure

    async def execute(self, query: str) -> str:
        if self.failure:
            raise self.failure
        return "SELECT 1"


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


def make_request(path: str = "/ui/", pool: asyncpg.Pool | None = None) -> Request:
    app = SimpleNamespace(state=SimpleNamespace(db_pool=pool))
    return Request(
        {
            "type": "http",
            "asgi": {"version": "3.0", "spec_version": "2.3"},
            "http_version": "1.1",
            "method": "GET",
            "scheme": "http",
            "path": path,
            "raw_path": path.encode(),
            "query_string": b"",
            "root_path": "",
            "headers": [],
            "client": ("127.0.0.1", 12345),
            "server": ("testserver", 80),
            "app": app,
        }
    )


class MainTests(unittest.TestCase):
    def test_health_check_requires_database(self) -> None:
        request = make_request(
            "/health",
            cast(asyncpg.Pool, FakePool(FakeConnection())),
        )
        result = asyncio.run(health_check(request))
        self.assertEqual(result["status"], "healthy")

    def test_health_check_reports_database_timeout(self) -> None:
        request = make_request(
            "/health",
            cast(
                asyncpg.Pool,
                FakePool(FakeConnection(TimeoutError("timeout"))),
            ),
        )
        with self.assertRaises(HTTPException) as raised:
            asyncio.run(health_check(request))
        self.assertEqual(raised.exception.status_code, 503)

    def test_ui_gets_security_headers(self) -> None:
        async def call_next(request: Request) -> Response:
            return Response()

        response = asyncio.run(add_security_headers(make_request(), call_next))
        self.assertEqual(response.headers["X-Content-Type-Options"], "nosniff")
        self.assertEqual(response.headers["X-Frame-Options"], "DENY")
        self.assertIn("default-src 'self'", response.headers["Content-Security-Policy"])

    def test_api_docs_are_not_blocked_by_ui_content_policy(self) -> None:
        async def call_next(request: Request) -> Response:
            return Response()

        response = asyncio.run(add_security_headers(make_request("/docs"), call_next))
        self.assertNotIn("Content-Security-Policy", response.headers)

    def test_auth_and_vault_responses_are_not_cached(self) -> None:
        async def call_next(request: Request) -> Response:
            return Response()

        response = asyncio.run(
            add_security_headers(make_request("/vault/items"), call_next)
        )
        self.assertEqual(response.headers["Cache-Control"], "no-store")
        self.assertEqual(response.headers["Pragma"], "no-cache")
