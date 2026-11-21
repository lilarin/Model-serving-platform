from typing import Annotated

from fastapi import Depends, Request

from src.repositories.billing_unit_of_work import PostgresBillingUnitOfWork
from src.services.billing import BillingService


async def billing_service(request: Request) -> BillingService:
    return BillingService(
        PostgresBillingUnitOfWork(),
        request.app.state.runtime.settings.trial_daily_request_limit,
    )


