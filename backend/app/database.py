from datetime import datetime, timezone

import asyncpg
from asyncpg.pool import PoolConnectionProxy

from .config import EXPECTED_DATABASE_NAME


async def verify_database_target(
    pool: asyncpg.Pool,
    expected_database_name: str = EXPECTED_DATABASE_NAME,
) -> None:
    async with pool.acquire() as connection:
        database_name = await connection.fetchval("SELECT current_database()")
    if database_name != expected_database_name:
        raise RuntimeError(
            f"Connected to PostgreSQL database {database_name!r}; "
            f"SecureVault requires {expected_database_name!r}. "
            "Update EXPECTED_DATABASE_NAME or DATABASE_URL."
        )


async def verify_database_schema(
    connection: asyncpg.Connection | PoolConnectionProxy,
) -> None:
    migration_table_exists = await connection.fetchval(
        "SELECT to_regclass('securevault.alembic_version') IS NOT NULL"
    )
    if not migration_table_exists:
        raise RuntimeError(
            "SecureVault database migrations have not been applied. "
            "Run `alembic -c backend/alembic.ini upgrade head` before starting the API."
        )
    migration_applied = await connection.fetchval(
        "SELECT EXISTS (SELECT 1 FROM securevault.alembic_version)"
    )
    if not migration_applied:
        raise RuntimeError(
            "SecureVault database migrations have not been applied. "
            "Run `alembic -c backend/alembic.ini upgrade head` before starting the API."
        )
    schema_ready = await connection.fetchval(
        """
        SELECT
            to_regclass('securevault.users') IS NOT NULL
            AND to_regclass('securevault.sessions') IS NOT NULL
            AND to_regclass('securevault.login_attempts') IS NOT NULL
            AND to_regclass('securevault.vault_items') IS NOT NULL
            AND (
                SELECT COUNT(*) = 17
                FROM information_schema.columns
                WHERE table_schema = 'securevault'
                  AND (table_name, column_name) IN (
                    ('users', 'id'), ('users', 'username'),
                    ('users', 'password_hash'), ('users', 'vault_salt_b64'),
                    ('users', 'created_at'), ('sessions', 'token_hash'),
                    ('sessions', 'user_id'), ('sessions', 'expires_at'),
                    ('login_attempts', 'client_key'),
                    ('login_attempts', 'window_started_at'),
                    ('login_attempts', 'attempts'), ('vault_items', 'id'),
                    ('vault_items', 'user_id'),
                    ('vault_items', 'ciphertext_b64'),
                    ('vault_items', 'nonce_b64'),
                    ('vault_items', 'created_at'),
                    ('vault_items', 'updated_at')
                  )
            )
        """
    )
    if not schema_ready:
        raise RuntimeError(
            "SecureVault database schema is missing or incomplete. "
            "Run `alembic -c backend/alembic.ini upgrade head` before starting the API."
        )


def utc_now() -> datetime:
    return datetime.now(timezone.utc)
