from datetime import UTC, datetime, timedelta
from uuid import UUID, uuid4

import jwt
from pydantic import SecretStr

from src.dataclasses.identity import Identity
from src.enums.identity import Role


def create_access_token(identity: Identity, secret: SecretStr, minutes: int) -> str:
    now = datetime.now(UTC)
    return jwt.encode(  # pyright: ignore[reportUnknownMemberType]
        {
            "sub": str(identity.user_id),
            "tenant_id": str(identity.tenant_id),
            "role": identity.role.value,
            "jti": str(uuid4()),
            "exp": now + timedelta(minutes=minutes),
            "iat": now,
        },
        secret.get_secret_value(),
        algorithm="HS256",
    )


def decode_access_token(token: str, secret: SecretStr) -> Identity:
    payload = jwt.decode(  # pyright: ignore[reportUnknownMemberType]
        token, secret.get_secret_value(), algorithms=["HS256"]
    )
    return Identity(
        user_id=UUID(payload["sub"]),
        tenant_id=UUID(payload["tenant_id"]),
        role=Role(payload["role"]),
    )
