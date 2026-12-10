import base64
import binascii
import hashlib
import secrets
from datetime import timedelta
from typing import Annotated

import asyncpg
import jwt
from asyncpg.pool import PoolConnectionProxy
from fastapi import Depends, HTTPException, Request, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from .database import utc_now

TOKEN_TTL = timedelta(hours=1)
JWT_ALGORITHM = "HS256"
JWT_ISSUER = "securevault"
SCRYPT_N = 2**15
SCRYPT_R = 8
SCRYPT_P = 1

bearer_scheme = HTTPBearer(auto_error=False, bearerFormat="JWT")


def hash_password(password: str) -> str:
    salt = secrets.token_bytes(16)
    password_hash = hashlib.scrypt(
        password.encode("utf-8"),
        salt=salt,
        n=SCRYPT_N,
        r=SCRYPT_R,
        p=SCRYPT_P,
        dklen=32,
        maxmem=64 * 1024 * 1024,
    )
    return "$".join(
        (
            "scrypt",
            str(SCRYPT_N),
            str(SCRYPT_R),
            str(SCRYPT_P),
            base64.b64encode(salt).decode("ascii"),
            base64.b64encode(password_hash).decode("ascii"),
        )
    )


def verify_password(password: str, stored_hash: str) -> bool:
    try:
        algorithm, n, r, p, salt_b64, expected_b64 = stored_hash.split("$")
        if algorithm != "scrypt":
            return False
        if (
            int(n) != SCRYPT_N
            or int(r) != SCRYPT_R
            or int(p) != SCRYPT_P
        ):
            return False
        salt = base64.b64decode(salt_b64, validate=True)
        expected = base64.b64decode(expected_b64, validate=True)
        if len(salt) != 16 or len(expected) != 32:
            return False
        actual = hashlib.scrypt(
            password.encode("utf-8"),
            salt=salt,
            n=int(n),
            r=int(r),
            p=int(p),
            dklen=len(expected),
            maxmem=64 * 1024 * 1024,
        )
    except (ValueError, TypeError, OverflowError, binascii.Error):
        return False
    return secrets.compare_digest(actual, expected)


async def create_session(
    connection: asyncpg.Connection | PoolConnectionProxy,
    user_id: int,
    jwt_secret_key: str,
) -> dict[str, str]:
    issued_at = utc_now()
    expires_at = issued_at + TOKEN_TTL
    token = jwt.encode(
        {
            "sub": str(user_id),
            "iss": JWT_ISSUER,
            "iat": issued_at,
            "exp": expires_at,
        },
        jwt_secret_key,
        algorithm=JWT_ALGORITHM,
    )
    token_hash = hashlib.sha256(token.encode("ascii")).hexdigest()
    await connection.execute(
        "INSERT INTO securevault.sessions (token_hash, user_id, expires_at) "
        "VALUES ($1, $2, $3)",
        token_hash,
        user_id,
        expires_at,
    )
    return {"access_token": token, "expires_at": expires_at.isoformat()}


async def get_current_user_id(
    request: Request,
    credentials: Annotated[
        HTTPAuthorizationCredentials | None, Depends(bearer_scheme)
    ],
) -> int:
    if credentials is None or credentials.scheme.lower() != "bearer":
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired credentials",
            headers={"WWW-Authenticate": "Bearer"},
        )
    token = credentials.credentials
    try:
        claims = jwt.decode(
            token,
            request.app.state.jwt_secret_key,
            algorithms=[JWT_ALGORITHM],
            issuer=JWT_ISSUER,
            options={"require": ["exp", "iat", "iss", "sub"]},
        )
        user_id = int(claims["sub"])
        if user_id < 1:
            raise ValueError("JWT subject must be a positive user id")
    except (jwt.InvalidTokenError, KeyError, TypeError, ValueError) as error:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired credentials",
            headers={"WWW-Authenticate": "Bearer"},
        ) from error

    token_hash = hashlib.sha256(token.encode("ascii")).hexdigest()
    pool: asyncpg.Pool = request.app.state.db_pool
    async with pool.acquire() as connection:
        row = await connection.fetchrow(
            "SELECT user_id FROM securevault.sessions "
            "WHERE token_hash = $1 AND expires_at > $2",
            token_hash,
            utc_now(),
        )
    if row is None or int(row["user_id"]) != user_id:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired credentials",
            headers={"WWW-Authenticate": "Bearer"},
        )
    return user_id


CurrentUser = Annotated[int, Depends(get_current_user_id)]
