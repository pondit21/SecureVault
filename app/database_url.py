from sqlalchemy.engine import URL, make_url


def asyncpg_database_url(database_url: str) -> URL:
    url = make_url(database_url)
    query = dict(url.query)
    sslmode = query.pop("sslmode", None)
    if sslmode is not None:
        query.setdefault("ssl", sslmode)
    # SQLAlchemy forwards this libpq option as an unsupported asyncpg keyword.
    query.pop("channel_binding", None)
    return url.set(drivername="postgresql+asyncpg", query=query)
