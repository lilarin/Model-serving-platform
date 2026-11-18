from datetime import UTC, datetime
from uuid import NAMESPACE_OID, UUID, uuid5

import jwt
from common.enums.credentials import CredentialRejectionReason, CredentialRole
from common.schemas.credentials import (
    CredentialRejected,
    CredentialResolved,
    CredentialResolveResponse,
)
from jwt.exceptions import ExpiredSignatureError, PyJWTError
from pydantic import SecretStr

from src.repositories.identity import PostgresIdentityRepository
from src.services.api_keys import api_key_digest


class CredentialResolutionService:
    def __init__(
        self,
        repository: PostgresIdentityRepository,
        api_key_secret: SecretStr,
        jwt_secret: SecretStr,
    ) -> None:
        self._repository = repository
        self._api_key_secret = api_key_secret.get_secret_value().encode()
        self._jwt_secret = jwt_secret

    async def resolve(self, credential: str) -> CredentialResolveResponse:
        if credential.startswith("platform_"):
            return await self._resolve_api_key(credential)
        return self._resolve_access_token(credential)

    async def _resolve_api_key(self, credential: str) -> CredentialResolveResponse:
        record = await self._repository.credential(
            api_key_digest(credential, self._api_key_secret)
        )
        if record is None:
            reason = CredentialRejectionReason.INVALID
        elif record.revoked_at is not None:
            reason = CredentialRejectionReason.REVOKED
        elif record.expires_at <= datetime.now(UTC):
            reason = CredentialRejectionReason.EXPIRED
        else:
            return CredentialResolved(
                schema_version="v1",
                kind="resolved",
                credential_id=record.credential_id,
                account_id=record.account_id,
                tenant_id=record.tenant_id,
                role=CredentialRole(record.role.value),
                expires_at=record.expires_at,
            )
        return CredentialRejected(schema_version="v1", kind="rejected", reason=reason)

    def _resolve_access_token(self, credential: str) -> CredentialResolveResponse:
        try:
            payload = jwt.decode(  # pyright: ignore[reportUnknownMemberType]
                credential,
                self._jwt_secret.get_secret_value(),
                algorithms=["HS256"],
                options={"require": ["exp", "iat", "sub", "tenant_id", "role"]},
            )  # pyright: ignore[reportUnknownMemberType]
            return CredentialResolved(
                schema_version="v1",
                kind="resolved",
                credential_id=(
                    UUID(payload["jti"])
                    if "jti" in payload
                    else uuid5(NAMESPACE_OID, credential)
                ),
                account_id=UUID(payload["sub"]),
                tenant_id=UUID(payload["tenant_id"]),
                role=CredentialRole(payload["role"]),
                expires_at=datetime.fromtimestamp(payload["exp"], UTC),
            )
        except ExpiredSignatureError:
            reason = CredentialRejectionReason.EXPIRED
        except (PyJWTError, KeyError, TypeError, ValueError):
            reason = CredentialRejectionReason.INVALID
        return CredentialRejected(schema_version="v1", kind="rejected", reason=reason)
