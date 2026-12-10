import unittest
from typing import cast

import asyncpg
from backend.app.database import verify_database_schema, verify_database_target


class FakeConnection:
    def __init__(
        self, database_name: str = "Vault_db", schema_ready: bool = True
    ) -> None:
        self.database_name = database_name
        self.schema_ready = schema_ready

    async def fetchval(self, query: str) -> str | bool:
        if "current_database" in query:
            return self.database_name
        return self.schema_ready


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


class DatabaseTests(unittest.IsolatedAsyncioTestCase):
    async def test_database_target_accepts_required_name(self) -> None:
        pool = cast(asyncpg.Pool, FakePool(FakeConnection()))
        await verify_database_target(pool)

    async def test_database_target_rejects_wrong_name(self) -> None:
        with self.assertRaisesRegex(RuntimeError, "requires 'Vault_db'"):
            await verify_database_target(
                cast(asyncpg.Pool, FakePool(FakeConnection(database_name="vault_db")))
            )

    async def test_schema_verification_accepts_complete_schema(self) -> None:
        connection = cast(asyncpg.Connection, FakeConnection(schema_ready=True))
        await verify_database_schema(connection)

    async def test_schema_verification_explains_missing_migration(self) -> None:
        with self.assertRaisesRegex(RuntimeError, "alembic -c backend/alembic.ini upgrade head"):
            await verify_database_schema(
                cast(asyncpg.Connection, FakeConnection(schema_ready=False))
            )
