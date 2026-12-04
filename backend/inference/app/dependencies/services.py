from typing import Annotated
from uuid import UUID

import httpx
from common.enums.credentials import CredentialRole
from common.schemas.credentials import CredentialRejected, CredentialResolved
from fastapi import Depends, Header, HTTPException, Request, status

from src.repositories.audit import AuditRepository
from src.repositories.tasks import TaskRepository
from src.repositories.unit_of_work_factory import PostgresInferenceUnitOfWorkFactory
from src.repositories.usage import UsageRepository
from src.services.audit import AuditService
from src.services.inference import InferenceService
from src.services.operations import InferenceOperations
from src.services.usage import UsageService


async def resolve_identity(
    request: Request, authorization: Annotated[str, Header()]
) -> CredentialResolved:
    scheme, separator, credential = authorization.partition(" ")
    if scheme != "Bearer" or not separator or not credential:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED, detail="unauthorized"
        )
    try:
        result = await request.app.state.runtime.identity.resolve(credential)
    except (httpx.HTTPError, ValueError) as error:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="identity service unavailable",
        ) from error
    if isinstance(result, CredentialRejected):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED, detail="unauthorized"
        )
    return result


async def tenant_id(
    identity: Annotated[CredentialResolved, Depends(resolve_identity)],
) -> UUID:
    return identity.tenant_id


async def admin_tenant_id(
    identity: Annotated[CredentialResolved, Depends(resolve_identity)],
) -> UUID:
    if identity.role is not CredentialRole.ADMIN:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="forbidden")
    return identity.tenant_id


async def task_repository() -> TaskRepository:
    return TaskRepository()


async def usage_repository() -> UsageRepository:
    return UsageRepository()


async def audit_repository() -> AuditRepository:
    return AuditRepository()


async def inference_operations() -> InferenceOperations:
    return InferenceOperations(PostgresInferenceUnitOfWorkFactory())


async def inference_service(
    request: Request,
    repository: Annotated[TaskRepository, Depends(task_repository)],
    writes: Annotated[InferenceOperations, Depends(inference_operations)],
) -> InferenceService:
    runtime = request.app.state.runtime
    return InferenceService(repository, runtime.catalog, writes)


async def usage_service(
    request: Request,
    repository: Annotated[UsageRepository, Depends(usage_repository)],
) -> UsageService:
    return UsageService(repository, request.app.state.runtime.settings.max_page_size)


async def audit_service(
    request: Request,
    repository: Annotated[AuditRepository, Depends(audit_repository)],
) -> AuditService:
    return AuditService(repository, request.app.state.runtime.settings.max_page_size)
