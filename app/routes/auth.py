import base64
import hashlib
import hmac
import secrets
from datetime import timedelta
from typing import Annotated

import asyncpg
from fastapi import APIRouter, Depends, HTTPException, Request, status
from fastapi.concurrency import run_in_threadpool
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from ..database import utc_now
from ..schemas import LoginRequest, RegisterRequest
from ..security import CurrentUser, create_session, hash_password, verify_password

router = APIRouter(prefix="/auth", tags=["auth"])
bearer_scheme = HTTPBearer(auto_error=False, bearerFormat="JWT")
LOGIN_ATTEMPT_LIMIT = 10
LOGIN_ATTEMPT_WINDOW = timedelta(minutes=15)
REGISTER_ATTEMPT_LIMIT = 5
REGISTER_ATTEMPT_WINDOW = timedelta(hours=1)


async def check_rate_limit(
    pool: asyncpg.Pool,
    client_host: str,
    secret_key: str,
    scope: str,
    attempt_limit: int,
    window: timedelta,
) -> None:
    key_material = f"{scope}:{client_host}".encode("utf-8")
    client_key = hmac.new(
        secret_key.encode("utf-8"), key_material, hashlib.sha256
    ).hexdigest()
    now = utc_now()
    async with pool.acquire() as connection:
        await connection.execute(
            "DELETE FROM securevault.login_attempts "
            "WHERE window_started_at < $1 - INTERVAL '1 day'",
            now,
        )
        attempt = await connection.fetchrow(
            """
            INSERT INTO securevault.login_attempts AS rate_limit
                (client_key, window_started_at, attempts)
            VALUES ($1, $2, 1)
            ON CONFLICT (client_key) DO UPDATE SET
                window_started_at = CASE
                    WHEN rate_limit.window_started_at <= $2 - $3
                    THEN $2
                    ELSE rate_limit.window_started_at
                END,
                attempts = CASE
                    WHEN rate_limit.window_started_at <= $2 - $3
                    THEN 1
                    ELSE rate_limit.attempts + 1
                END
            RETURNING attempts, window_started_at
            """,
            client_key,
            now,
            window,
        )
    if attempt is None:
        raise RuntimeError("Failed to record authentication rate-limit attempt")
    if int(attempt["attempts"]) > attempt_limit:
        retry_after = max(
            1,
            int(
                (
                    attempt["window_started_at"]
                    + window
                    - now
                ).total_seconds()
            ),
        )
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Too many login attempts. Try again later.",
            headers={"Retry-After": str(retry_after)},
        )


@router.post("/register", status_code=status.HTTP_201_CREATED)
async def register(request: RegisterRequest, http_request: Request) -> dict[str, str]:
    pool: asyncpg.Pool = http_request.app.state.db_pool
    client_host = http_request.client.host if http_request.client else "unknown"
    await check_rate_limit(
        pool,
        client_host,
        http_request.app.state.jwt_secret_key,
        "register",
        REGISTER_ATTEMPT_LIMIT,
        REGISTER_ATTEMPT_WINDOW,
    )
    username = request.username.lower()
    password_hash = await run_in_threadpool(hash_password, request.password)
    vault_salt_b64 = base64.b64encode(secrets.token_bytes(16)).decode("ascii")
    try:
        async with pool.acquire() as connection:
            async with connection.transaction():
                user_id = await connection.fetchval(
                    """
                    INSERT INTO securevault.users
                        (username, password_hash, vault_salt_b64, created_at)
                    VALUES ($1, $2, $3, $4)
                    RETURNING id
                    """,
                    username,
                    password_hash,
                    vault_salt_b64,
                    utc_now(),
                )
                if user_id is None:
                    raise RuntimeError("Account creation did not return a user id")
                session = await create_session(
                    connection,
                    int(user_id),
                    http_request.app.state.jwt_secret_key,
                )
    except asyncpg.UniqueViolationError as error:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Username is already registered",
        ) from error
    return {
        "username": username,
        "token_type": "bearer",
        "vault_salt_b64": vault_salt_b64,
        **session,
    }


@router.post("/login")
async def login(request: LoginRequest, http_request: Request) -> dict[str, str]:
    pool: asyncpg.Pool = http_request.app.state.db_pool
    client_host = http_request.client.host if http_request.client else "unknown"
    await check_rate_limit(
        pool,
        client_host,
        http_request.app.state.jwt_secret_key,
        "login",
        LOGIN_ATTEMPT_LIMIT,
        LOGIN_ATTEMPT_WINDOW,
    )
    async with pool.acquire() as connection:
        user = await connection.fetchrow(
            "SELECT id, username, password_hash, vault_salt_b64 "
            "FROM securevault.users WHERE username = $1",
            request.username.lower(),
        )
        if user is None:
            password_is_valid = False
        else:
            password_is_valid = await run_in_threadpool(
                verify_password, request.password, str(user["password_hash"])
            )
        if user is None or not password_is_valid:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid username or password",
                headers={"WWW-Authenticate": "Bearer"},
            )
        session = await create_session(
            connection,
            int(user["id"]),
            http_request.app.state.jwt_secret_key,
        )
    return {
        "username": str(user["username"]),
        "token_type": "bearer",
        "vault_salt_b64": str(user["vault_salt_b64"]),
        **session,
    }


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
async def logout(
    current_user_id: CurrentUser,
    credentials: Annotated[HTTPAuthorizationCredentials, Depends(bearer_scheme)],
    request: Request,
) -> None:
    token_hash = hashlib.sha256(credentials.credentials.encode("ascii")).hexdigest()
    pool: asyncpg.Pool = request.app.state.db_pool
    async with pool.acquire() as connection:
        await connection.execute(
            "DELETE FROM securevault.sessions WHERE token_hash = $1 AND user_id = $2",
            token_hash,
            current_user_id,
        )
