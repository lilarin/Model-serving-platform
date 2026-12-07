from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status

from app.dependencies.catalog import model_runtime_controller
from app.schemas.model_runtime import (
    AdminModelRuntimesView,
    AdminModelRuntimeView,
    RuntimeConfigurationRequest,
)
from src.schemas.catalog import RuntimeConfigurationCommand
from src.services.model_runtime import ModelRuntimeController

router = APIRouter()


@router.get("/model-runtimes", response_model=AdminModelRuntimesView)
async def model_runtimes(
    controller: Annotated[ModelRuntimeController, Depends(model_runtime_controller)],
) -> AdminModelRuntimesView:
    result = await controller.admin_runtimes()
    return AdminModelRuntimesView.model_validate(result, from_attributes=True)


@router.put(
    "/deployments/{deployment_id}/runtime", response_model=AdminModelRuntimeView
)
async def configure_deployment_runtime(
    deployment_id: UUID,
    payload: RuntimeConfigurationRequest,
    controller: Annotated[ModelRuntimeController, Depends(model_runtime_controller)],
) -> AdminModelRuntimeView:
    try:
        result = await controller.configure_deployment(
            deployment_id,
            RuntimeConfigurationCommand.model_validate(payload.model_dump()),
        )
        return AdminModelRuntimeView.model_validate(result, from_attributes=True)
    except LookupError as error:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="deployment not found"
        ) from error
    except ValueError as error:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT, detail=str(error)
        ) from error
    except RuntimeError as error:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=str(error)
        ) from error
