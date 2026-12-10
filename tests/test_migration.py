import importlib.util
import unittest
from pathlib import Path
from types import SimpleNamespace
from typing import Any
from unittest.mock import Mock

from sqlalchemy.dialects.postgresql.asyncpg import PGDialect_asyncpg

from backend.app.database_url import asyncpg_database_url

MIGRATION_PATH = (
    Path(__file__).resolve().parents[1]
    / "backend"
    / "migrations"
    / "versions"
    / "0001_initial_schema.py"
)
SPEC = importlib.util.spec_from_file_location("securevault_initial_migration", MIGRATION_PATH)
if SPEC is None or SPEC.loader is None:
    raise RuntimeError("Unable to load the initial database migration")
MIGRATION: Any = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(MIGRATION)


class MigrationTests(unittest.TestCase):
    def test_asyncpg_url_maps_neon_sslmode_to_ssl(self) -> None:
        url = asyncpg_database_url(
            "postgresql://user:pass@db.example/neondb"
            "?sslmode=require&channel_binding=require"
        )
        _, connect_args = PGDialect_asyncpg().create_connect_args(url)

        self.assertEqual(connect_args["ssl"], "require")
        self.assertNotIn("sslmode", connect_args)
        self.assertNotIn("channel_binding", connect_args)

    def test_initial_migration_creates_schema_and_all_tables(self) -> None:
        execute = Mock()
        MIGRATION.op = SimpleNamespace(execute=execute)

        MIGRATION.upgrade()

        statements = [call.args[0] for call in execute.call_args_list]
        self.assertIn("CREATE SCHEMA IF NOT EXISTS securevault", statements[0])
        for table in ("users", "sessions", "login_attempts", "vault_items"):
            self.assertTrue(
                any(f"CREATE TABLE IF NOT EXISTS securevault.{table}" in sql for sql in statements)
            )

    def test_initial_migration_refuses_destructive_downgrade(self) -> None:
        with self.assertRaisesRegex(RuntimeError, "forward-only"):
            MIGRATION.downgrade()
