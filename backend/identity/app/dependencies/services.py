from typing import Annotated

from fastapi import Depends, Request

from src.repositories.identity import PostgresIdentityRepository
from src.repositories.unit_of_work import PostgresIdentityUnitOfWork
from src.services.admin_tenants import TenantAdministrationService
from src.services.api_keys import ApiKeyService
from src.services.credential_resolution import CredentialResolutionService
from src.services.identity import IdentityService


def repository() -> PostgresIdentityRepository:
    return PostgresIdentityRepository()


def unit_of_work() -> PostgresIdentityUnitOfWork:
    return PostgresIdentityUnitOfWork()


def identity_service(
    request: Request,
    repo: Annotated[PostgresIdentityRepository, Depends(repository)],
    work: Annotated[PostgresIdentityUnitOfWork, Depends(unit_of_work)],
) -> IdentityService:
    settings = request.app.state.settings
    return IdentityService(
        repo, work, settings.jwt_secret, settings.jwt_access_token_minutes
    )


def api_key_service(
    request: Request,
    repo: Annotated[PostgresIdentityRepository, Depends(repository)],
    work: Annotated[PostgresIdentityUnitOfWork, Depends(unit_of_work)],
) -> ApiKeyService:
    return ApiKeyService(repo, work, request.app.state.settings.api_key_hash_secret)


def credential_service(
    request: Request, repo: Annotated[PostgresIdentityRepository, Depends(repository)]
) -> CredentialResolutionService:
    return CredentialResolutionService(
        repo,
        request.app.state.settings.api_key_hash_secret,
        request.app.state.settings.jwt_secret,
    )


def tenant_administration_service(
    repo: Annotated[PostgresIdentityRepository, Depends(repository)],
) -> TenantAdministrationService:
    return TenantAdministrationService(repo)
