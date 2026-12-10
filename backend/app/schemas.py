import base64
import binascii
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, field_validator

MAX_CIPHERTEXT_BYTES = 1_048_592

Username = Annotated[
    str,
    StringConstraints(
        min_length=3,
        max_length=64,
        pattern=r"^[a-zA-Z0-9][a-zA-Z0-9_.-]*$",
    ),
]
Password = Annotated[str, Field(min_length=12, max_length=128)]


class RegisterRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    username: Username
    password: Password


class LoginRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    username: Username
    password: Annotated[str, Field(min_length=1, max_length=128)]


class EncryptedItemRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    ciphertext_b64: Annotated[str, Field(min_length=24, max_length=1_400_000)]
    nonce_b64: Annotated[str, Field(min_length=16, max_length=16)]

    @field_validator("ciphertext_b64")
    @classmethod
    def validate_ciphertext(cls, value: str) -> str:
        try:
            decoded = base64.b64decode(value, validate=True)
        except (binascii.Error, ValueError) as error:
            raise ValueError("ciphertext_b64 must be valid base64") from error
        if not 16 <= len(decoded) <= MAX_CIPHERTEXT_BYTES:
            raise ValueError("ciphertext_b64 must decode to 16 bytes through 1 MiB")
        return value

    @field_validator("nonce_b64")
    @classmethod
    def validate_nonce(cls, value: str) -> str:
        try:
            decoded = base64.b64decode(value, validate=True)
        except (binascii.Error, ValueError) as error:
            raise ValueError("nonce_b64 must be valid base64") from error
        if len(decoded) != 12:
            raise ValueError("nonce_b64 must decode to exactly 12 bytes")
        return value
