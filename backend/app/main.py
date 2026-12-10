import asyncio
from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager
from pathlib import Path

import asyncpg
from fastapi import FastAPI, HTTPException, Request, status
from fastapi.staticfiles import StaticFiles
from starlette.middleware.base import RequestResponseEndpoint
from starlette.responses import RedirectResponse, Response

from .config import load_settings
from .database import verify_database_schema, verify_database_target
from .database_url import asyncpg_connection_dsn
from .routes.auth import router as auth_router
from .routes.vault import router as vault_router

STATIC_PATH = Path(__file__).resolve().parent / "static"


@asynccontextmanager
async def lifespan(application: FastAPI) -> AsyncGenerator[None, None]:
    settings = load_settings()
    pool = await asyncpg.create_pool(
        dsn=asyncpg_connection_dsn(settings.database_url),
        min_size=1,
        max_size=10,
        command_timeout=15,
    )
    try:
        await verify_database_target(pool, settings.expected_database_name)
        async with pool.acquire() as connection:
            await verify_database_schema(connection)
        application.state.db_pool = pool
        application.state.jwt_secret_key = settings.jwt_secret_key.get_secret_value()
        yield
    finally:
        await pool.close()


app = FastAPI(
    title="SecureVault API",
    description="JWT-authenticated API. Encrypt vault data on the client.",
    version="1.0.0",
    lifespan=lifespan,
)
app.mount("/ui", StaticFiles(directory=STATIC_PATH, html=True), name="ui")
app.include_router(auth_router)
app.include_router(vault_router)


@app.middleware("http")
async def add_security_headers(
    request: Request, call_next: RequestResponseEndpoint
) -> Response:
    response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
    response.headers["Permissions-Policy"] = (
        "camera=(), microphone=(), geolocation=()"
    )
    if request.url.path.startswith(("/auth/", "/vault/")):
        response.headers["Cache-Control"] = "no-store"
        response.headers["Pragma"] = "no-cache"
    if request.url.path == "/ui" or request.url.path.startswith("/ui/"):
        response.headers["Content-Security-Policy"] = (
            "default-src 'self'; script-src 'self'; style-src 'self'; "
            "img-src 'self' data:; connect-src 'self'; object-src 'none'; "
            "base-uri 'self'; frame-ancestors 'none'; form-action 'self'"
        )
    return response


@app.get("/")
def root() -> RedirectResponse:
    return RedirectResponse(
        url="/ui/",
        status_code=status.HTTP_307_TEMPORARY_REDIRECT,
    )


@app.get("/health/live")
def liveness_check() -> dict[str, str]:
    return {"status": "healthy", "application": "SecureVault"}


@app.get("/favicon.ico", include_in_schema=False)
def favicon() -> RedirectResponse:
    return RedirectResponse(
        url="/ui/favicon.svg",
        status_code=status.HTTP_307_TEMPORARY_REDIRECT,
    )


@app.get("/health")
async def health_check(request: Request) -> dict[str, str]:
    pool: asyncpg.Pool = request.app.state.db_pool
    try:
        async with asyncio.timeout(2):
            async with pool.acquire() as connection:
                await connection.execute("SELECT 1")
    except (TimeoutError, asyncpg.PostgresError) as error:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Database is unavailable",
        ) from error
    return {"status": "healthy", "application": "SecureVault"}
