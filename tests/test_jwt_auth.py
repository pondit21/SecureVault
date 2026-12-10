import unittest
from datetime import datetime
from types import SimpleNamespace
from typing import cast

import asyncpg
import jwt
from fastapi import HTTPException
from fastapi.security import HTTPAuthorizationCredentials
from starlette.requests import Request
from starlette.types import Scope

from backend.app.security import (
    JWT_ALGORITHM,
    JWT_ISSUER,
    create_session,
    get_current_user_id,
)

TEST_SECRET = "unit-test-only-secret-" + "x" * 40


class FakeConnection:
    def __init__(self) -> None:
        self.sessions: dict[str, tuple[int, datetime]] = {}

    async def execute(
        self, query: str, token_hash: str, user_id: int, expires_at: datetime
    ) -> None:
        self.sessions[token_hash] = (user_id, expires_at)

    async def fetchrow(
        self, query: str, token_hash: str, now: datetime
    ) -> dict[str, int] | None:
        session = self.sessions.get(token_hash)
        if session is None or session[1] <= now:
            return None
        return {"user_id": session[0]}


class FakeAcquire:
    def __init__(self, connection: FakeConnection) -> None:
        self.connection = connection

    async def __aenter__(self) -> FakeConnection:
        return self.connection

    async def __aexit__(self, exc_type: object, exc: object, traceback: object) -> bool:
        return False


class FakePool:
    def __init__(self, connection: FakeConnection) -> None:
        self.connection = connection

    def acquire(self) -> FakeAcquire:
        return FakeAcquire(self.connection)


class JwtAuthTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self) -> None:
        self.connection = FakeConnection()
        self.pool = FakePool(self.connection)
        app = SimpleNamespace(
            state=SimpleNamespace(db_pool=self.pool, jwt_secret_key=TEST_SECRET)
        )
        scope: Scope = {
            "type": "http",
            "asgi": {"version": "3.0", "spec_version": "2.3"},
            "http_version": "1.1",
            "method": "GET",
            "scheme": "http",
            "path": "/",
            "raw_path": b"/",
            "query_string": b"",
            "root_path": "",
            "headers": [],
            "client": ("testclient", 12345),
            "server": ("testserver", 80),
            "app": app,
        }
        self.request: Request = Request(scope)
        session = await create_session(
            cast(asyncpg.Connection, self.connection), 7, TEST_SECRET
        )
        self.token = session["access_token"]
        self.credentials = HTTPAuthorizationCredentials(
            scheme="Bearer", credentials=self.token
        )

    async def test_jwt_is_valid_and_resolves_user(self) -> None:
        claims = jwt.decode(
            self.token,
            TEST_SECRET,
            algorithms=[JWT_ALGORITHM],
            issuer=JWT_ISSUER,
        )
        self.assertEqual(claims["sub"], "7")
        self.assertEqual(await get_current_user_id(self.request, self.credentials), 7)

    async def test_tampered_jwt_is_rejected(self) -> None:
        token = self.token.rsplit(".", 1)[0] + ".invalid"
        credentials = HTTPAuthorizationCredentials(
            scheme="Bearer", credentials=token
        )
        with self.assertRaises(HTTPException):
            await get_current_user_id(self.request, credentials)

    async def test_revoked_jwt_is_rejected(self) -> None:
        self.connection.sessions.clear()
        with self.assertRaises(HTTPException):
            await get_current_user_id(self.request, self.credentials)
