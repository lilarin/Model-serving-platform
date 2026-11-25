from typing import Annotated
from uuid import UUID

from common.middlewares.response_wrapper import wrap_response
from common.schemas.responses import UniformResponseSchema
from common.schemas.runtime import RuntimeTokenizeRequest, RuntimeTokenizeResponse
from fastapi import APIRouter, Depends

from app.dependencies.catalog import model_runtime_controller
from app.schemas.model_runtime import (
    GpuMemoryView,
    ModelRuntimeInstance,
    RuntimeActivationRequest,
    RuntimeActivationResponse,
    RuntimeConfigurationRequest,
)
from src.schemas.catalog import RuntimeConfigurationCommand
from src.services.model_runtime import ModelRuntimeController

router = APIRouter()


@router.get("/gpu-memory", response_model=UniformResponseSchema[GpuMemoryView])
@wrap_response
async def gpu_memory(
    controller: Annotated[ModelRuntimeController, Depends(model_runtime_controller)],
) -> GpuMemoryView:
    result = await controller.gpu_memory()
    return GpuMemoryView.model_validate(result, from_attributes=True)


@router.post(
    "/activate", response_model=UniformResponseSchema[RuntimeActivationResponse]
)
@wrap_response
async def activate(
    payload: RuntimeActivationRequest,
    controller: Annotated[ModelRuntimeController, Depends(model_runtime_controller)],
) -> RuntimeActivationResponse:
    result = await controller.activate(payload.deployment_revision_id)
    return RuntimeActivationResponse.model_validate(result, from_attributes=True)


@router.put(
    "/{revision_id}", response_model=UniformResponseSchema[ModelRuntimeInstance]
)
@wrap_response
async def configure_runtime(
    revision_id: UUID,
    payload: RuntimeConfigurationRequest,
    controller: Annotated[ModelRuntimeController, Depends(model_runtime_controller)],
) -> ModelRuntimeInstance:
    result = await controller.configure(
        revision_id,
        RuntimeConfigurationCommand.model_validate(payload.model_dump()),
    )
    return ModelRuntimeInstance.model_validate(result, from_attributes=True)


@router.post("/tokenize", response_model=UniformResponseSchema[RuntimeTokenizeResponse])
@wrap_response
async def tokenize(
    payload: RuntimeTokenizeRequest,
    controller: Annotated[ModelRuntimeController, Depends(model_runtime_controller)],
) -> RuntimeTokenizeResponse:
    return await controller.tokenize(payload)
