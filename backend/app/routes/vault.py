import uuid

import asyncpg
from fastapi import APIRouter, HTTPException, Request, status

from ..database import utc_now
from ..schemas import EncryptedItemRequest
from ..security import CurrentUser

router = APIRouter(prefix="/vault", tags=["vault"])


def serialize_vault_item(row: asyncpg.Record) -> dict[str, str]:
    return {
        "id": str(row["id"]),
        "ciphertext_b64": str(row["ciphertext_b64"]),
        "nonce_b64": str(row["nonce_b64"]),
        "created_at": row["created_at"].isoformat(),
        "updated_at": row["updated_at"].isoformat(),
    }


@router.post("/items", status_code=status.HTTP_201_CREATED)
async def create_vault_item(
    item: EncryptedItemRequest,
    current_user_id: CurrentUser,
    request: Request,
) -> dict[str, str]:
    item_id = uuid.uuid4()
    timestamp = utc_now()
    pool: asyncpg.Pool = request.app.state.db_pool
    async with pool.acquire() as connection:
        row = await connection.fetchrow(
            """
            INSERT INTO securevault.vault_items
                (id, user_id, ciphertext_b64, nonce_b64, created_at, updated_at)
            VALUES ($1, $2, $3, $4, $5, $5)
            RETURNING id, ciphertext_b64, nonce_b64, created_at, updated_at
            """,
            item_id,
            current_user_id,
            item.ciphertext_b64,
            item.nonce_b64,
            timestamp,
        )
    if row is None:
        raise RuntimeError("Vault item insert did not return the inserted item")
    return serialize_vault_item(row)


@router.get("/items")
async def list_vault_items(
    current_user_id: CurrentUser, request: Request
) -> list[dict[str, str]]:
    pool: asyncpg.Pool = request.app.state.db_pool
    async with pool.acquire() as connection:
        rows = await connection.fetch(
            """
            SELECT id, ciphertext_b64, nonce_b64, created_at, updated_at
            FROM securevault.vault_items
            WHERE user_id = $1
            ORDER BY updated_at DESC
            """,
            current_user_id,
        )
    return [serialize_vault_item(row) for row in rows]


@router.put("/items/{item_id}")
async def update_vault_item(
    item_id: str,
    item: EncryptedItemRequest,
    current_user_id: CurrentUser,
    request: Request,
) -> dict[str, str]:
    try:
        item_uuid = uuid.UUID(item_id)
    except ValueError as error:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Vault item not found",
        ) from error
    pool: asyncpg.Pool = request.app.state.db_pool
    async with pool.acquire() as connection:
        row = await connection.fetchrow(
            """
            UPDATE securevault.vault_items
            SET ciphertext_b64 = $1, nonce_b64 = $2, updated_at = $3
            WHERE id = $4 AND user_id = $5
            RETURNING id, ciphertext_b64, nonce_b64, created_at, updated_at
            """,
            item.ciphertext_b64,
            item.nonce_b64,
            utc_now(),
            item_uuid,
            current_user_id,
        )
    if row is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Vault item not found",
        )
    return serialize_vault_item(row)


@router.delete("/items/{item_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_vault_item(
    item_id: str, current_user_id: CurrentUser, request: Request
) -> None:
    try:
        item_uuid = uuid.UUID(item_id)
    except ValueError as error:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Vault item not found",
        ) from error
    pool: asyncpg.Pool = request.app.state.db_pool
    async with pool.acquire() as connection:
        row = await connection.fetchrow(
            "DELETE FROM securevault.vault_items "
            "WHERE id = $1 AND user_id = $2 RETURNING id",
            item_uuid,
            current_user_id,
        )
    if row is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Vault item not found",
        )
