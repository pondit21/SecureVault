from sqlalchemy.engine import URL, make_url


def asyncpg_connection_dsn(database_url: str) -> str:
    """Return a DSN asyncpg can use directly, including with Neon URLs."""
    url = make_url(database_url)
    query = dict(url.query)
    # asyncpg does not implement libpq's channel_binding connection option.
    query.pop("channel_binding", None)
    return url.set(query=query).render_as_string(hide_password=False)


def asyncpg_database_url(database_url: str) -> URL:
    url = make_url(database_url)
    query = dict(url.query)
    sslmode = query.pop("sslmode", None)
    if sslmode is not None:
        query.setdefault("ssl", sslmode)
    # SQLAlchemy forwards this libpq option as an unsupported asyncpg keyword.
    query.pop("channel_binding", None)
    return url.set(drivername="postgresql+asyncpg", query=query)
