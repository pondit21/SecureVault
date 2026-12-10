import asyncio
from logging.config import fileConfig

from alembic import context
from sqlalchemy import pool, text
from sqlalchemy.engine import Connection
from sqlalchemy.ext.asyncio import create_async_engine

from backend.app.config import load_settings
from backend.app.database_url import asyncpg_database_url

config = context.config
if config.config_file_name is not None:
    fileConfig(config.config_file_name)

target_metadata = None
settings = load_settings()
database_url = asyncpg_database_url(settings.database_url)


def run_migrations_offline() -> None:
    context.configure(
        url=database_url.render_as_string(hide_password=True),
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
        transaction_per_migration=True,
        version_table_schema="securevault",
    )
    context.execute("CREATE SCHEMA IF NOT EXISTS securevault")
    with context.begin_transaction():
        context.run_migrations()


def run_migrations(connection: Connection) -> None:
    context.configure(
        connection=connection,
        target_metadata=target_metadata,
        transaction_per_migration=True,
        version_table_schema="securevault",
    )
    with context.begin_transaction():
        context.run_migrations()


async def run_migrations_online() -> None:
    engine = create_async_engine(database_url, poolclass=pool.NullPool)
    try:
        async with engine.connect() as connection:
            database_name = await connection.scalar(text("SELECT current_database()"))
            if database_name != settings.expected_database_name:
                raise RuntimeError(
                    f"Connected to PostgreSQL database {database_name!r}; "
                    f"SecureVault requires {settings.expected_database_name!r}."
                )
            await connection.commit()
            await connection.execute(text("CREATE SCHEMA IF NOT EXISTS securevault"))
            await connection.commit()
            await connection.run_sync(run_migrations)
    finally:
        await engine.dispose()


if context.is_offline_mode():
    run_migrations_offline()
else:
    asyncio.run(run_migrations_online())
