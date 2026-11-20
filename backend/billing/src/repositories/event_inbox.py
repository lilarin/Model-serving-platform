from datetime import UTC, datetime

from common.schemas.identity import TenantRegistered
from common.schemas.tasks import InferenceTaskFailed, InferenceTaskSucceeded

from models.billing import InboxModel


class BillingEventInboxRepository:
    async def claim(
        self,
        event: TenantRegistered | InferenceTaskSucceeded | InferenceTaskFailed,
    ) -> bool:
        _, created = await InboxModel.get_or_create(  # pyright: ignore[reportUnknownMemberType]
            event_id=event.event_id,
            defaults={"event_type": event.event_type, "received_at": datetime.now(UTC)},
        )
        return created
