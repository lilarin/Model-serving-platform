from typing import Annotated

import httpx
from fastapi import APIRouter, Depends, HTTPException, Request, status
from fastapi_cache.decorator import cache
from pydantic import ValidationError

from app.dependencies.services import billing_service
from app.schemas.billing import PublicDeploymentPriceResponse
from src.services.billing import BillingService

router = APIRouter()


@router.get("/pricing", response_model=list[PublicDeploymentPriceResponse])
@cache()
async def public_pricing(
    request: Request,
    service: Annotated[BillingService, Depends(billing_service)],
) -> list[PublicDeploymentPriceResponse]:
    try:
        directory = await request.app.state.runtime.catalog_client.public_deployments()
    except (httpx.HTTPError, ValidationError) as error:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="pricing catalog is temporarily unavailable",
        ) from error
    prices = await service.public_prices(directory.deployments)
    return [
        PublicDeploymentPriceResponse(
            deployment_id=price.deployment_id,
            deployment_name=price.deployment_name,
            input_eur_per_million=price.input_eur_per_million,
            output_eur_per_million=price.output_eur_per_million,
        )
        for price in prices
    ]
