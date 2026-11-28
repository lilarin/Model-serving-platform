from datetime import UTC, datetime
from decimal import Decimal
from typing import Any, TypedDict, cast
from uuid import UUID

from common.enums.billing import BillingFailureCode, ReservationOperation
from common.schemas.tasks import (
    BillingTaskFailed,
    BillingTaskOutcome,
    BillingTaskSucceeded,
)
from tortoise import connections
from tortoise.backends.base.client import BaseDBAsyncClient

from models.tasks import InboxModel, TaskFailureModel, TaskModel
from models.usage import UsageProjectionModel
from src.dataclasses.task_status import OwnedTaskFailure
from src.dataclasses.usage import (
    DailyUsageRecord,
    UsageCostDayRecord,
    UsageCostSeriesRecord,
    UsageDeploymentRecord,
    UsageRequestRecord,
)
from src.enums.task_state import TaskState


class _DailyUsageRow(TypedDict):
    day: datetime
    requests: int
    trial_requests: int
    charged_eur: Decimal | None


class _UsageCostRow(TypedDict):
    day: datetime
    deployment_id: UUID
    charged_eur: Decimal | None


class _TaskIdRow(TypedDict):
    task_id: UUID


class _UsageRequestRow(TypedDict):
    task_id: UUID
    input_payload: dict[str, object]
    state: str
    deployment_id: UUID
    deployment_name: str | None
    accepted_at: datetime
    is_trial: bool
    charged_eur: Decimal
    input_tokens: int
    output_tokens: int
    output: str | None
    result_completed_at: datetime | None
    failure_code: str | None
    failure_message: str | None
    failure_completed_at: datetime | None
    attempt_number: int | None
    worker_id: str | None


class UsageRepository:
    def __init__(self, connection: BaseDBAsyncClient | None = None) -> None:
        self._connection = connection

    async def apply_outcome(self, outcome: BillingTaskOutcome) -> bool:
        connection = self._required_connection()
        _, inserted = await InboxModel.get_or_create(  # pyright: ignore[reportUnknownMemberType]
            event_id=outcome.event_id,
            defaults={"received_at": datetime.now(UTC)},
            using_db=connection,
        )
        if not inserted:
            return False

        task = (
            await TaskModel.filter(
                id=outcome.task_id,
                tenant_id=outcome.tenant_id,
                deployment_id=outcome.deployment_id,
            )
            .using_db(connection)
            .select_for_update()
            .first()
        )
        if task is None:
            raise LookupError(f"inference task not found: {outcome.task_id}")
        expected_operation = (
            ReservationOperation.TRIAL.value
            if outcome.trial
            else ReservationOperation.BILLABLE.value
        )
        if task.billing_operation != expected_operation:
            raise ValueError("billing outcome operation does not match task")

        if (
            isinstance(outcome, BillingTaskFailed)
            and outcome.failure_code == BillingFailureCode.USAGE_EXCEEDS_RESERVATION
        ):
            task.state = TaskState.FAILED
            await task.save(using_db=connection, update_fields=["state"])
            await TaskFailureModel.get_or_create(
                task_id=task.id,
                defaults={
                    "code": outcome.failure_code.value,
                    "message": outcome.failure_code.value,
                    "completed_at": outcome.failed_at,
                },
                using_db=connection,
            )

        projection = (
            await UsageProjectionModel.filter(task_id=outcome.task_id)
            .using_db(connection)
            .select_for_update()
            .first()
        )
        if projection is None:
            raise LookupError(f"usage projection not found: {outcome.task_id}")
        if projection.outcome_event_id is not None:
            if projection.outcome_event_id == outcome.event_id:
                return False
            raise ValueError("task already has a billing outcome")

        projection.outcome_event_id = outcome.event_id
        projection.is_trial = outcome.trial
        projection.completed_at = (
            outcome.completed_at
            if isinstance(outcome, BillingTaskSucceeded)
            else outcome.failed_at
        )
        projection.input_tokens = outcome.input_tokens
        projection.output_tokens = outcome.output_tokens
        projection.charged_eur = outcome.charged_eur
        projection.failure_code = (
            outcome.failure_code.value
            if isinstance(outcome, BillingTaskFailed)
            else None
        )
        await projection.save(
            using_db=connection,
            update_fields=[
                "outcome_event_id",
                "is_trial",
                "completed_at",
                "input_tokens",
                "output_tokens",
                "charged_eur",
                "failure_code",
            ],
        )
        return True

    async def daily(
        self, tenant_id: UUID, start: datetime, end: datetime
    ) -> list[DailyUsageRecord]:
        rows = cast(
            list[_DailyUsageRow],
            await self._query_dict(
                """
            SELECT date_trunc('day', accepted_at, 'UTC') AS day,
                   count(task_id) AS requests,
                   count(task_id) FILTER (WHERE is_trial) AS trial_requests,
                   sum(charged_eur) AS charged_eur
            FROM inference.usage_projections
            WHERE tenant_id = $1 AND accepted_at >= $2 AND accepted_at < $3
            GROUP BY day
            ORDER BY day
            """,
                [tenant_id, start, end],
            ),
        )
        return [
            DailyUsageRecord(
                day=row["day"].astimezone(UTC).date(),
                requests=row["requests"],
                trial_requests=row["trial_requests"],
                charged_eur=row["charged_eur"] or Decimal(0),
            )
            for row in rows
        ]

    async def models(self, tenant_id: UUID) -> list[UsageDeploymentRecord]:
        rows = await (
            UsageProjectionModel.filter(tenant_id=tenant_id)
            .using_db(self._connection)
            .order_by("deployment_id", "-accepted_at", "-task_id")
            .values_list("deployment_id", "deployment_name")
        )
        latest: dict[UUID, str | None] = {}
        for deployment_id, deployment_name in rows:
            latest.setdefault(deployment_id, deployment_name)
        return sorted(
            (
                UsageDeploymentRecord(deployment_id, deployment_name)
                for deployment_id, deployment_name in latest.items()
            ),
            key=lambda item: (
                item.deployment_name is None,
                item.deployment_name or "",
                str(item.deployment_id),
            ),
        )

    async def costs(
        self,
        tenant_id: UUID,
        start: datetime,
        end: datetime,
        deployment_ids: list[UUID],
    ) -> list[UsageCostSeriesRecord]:
        deployment_filter = ""
        values: list[Any] = [tenant_id, start, end]
        if deployment_ids:
            values.append(deployment_ids)
            deployment_filter = " AND deployment_id = ANY($4::uuid[])"
        rows = cast(
            list[_UsageCostRow],
            await self._query_dict(
                f"""
            SELECT date_trunc('day', accepted_at, 'UTC') AS day,
                   deployment_id,
                   sum(charged_eur) AS charged_eur
            FROM inference.usage_projections
            WHERE tenant_id = $1 AND accepted_at >= $2 AND accepted_at < $3
                  {deployment_filter}
            GROUP BY day, deployment_id
            ORDER BY deployment_id, day
            """,
                values,
            ),
        )
        names = {
            item.deployment_id: item.deployment_name
            for item in await self.models(tenant_id)
        }
        series: dict[UUID, list[UsageCostDayRecord]] = {}
        for row in rows:
            series.setdefault(row["deployment_id"], []).append(
                UsageCostDayRecord(
                    day=row["day"].astimezone(UTC).date(),
                    charged_eur=row["charged_eur"] or Decimal(0),
                )
            )
        return [
            UsageCostSeriesRecord(deployment_id, names[deployment_id], points)
            for deployment_id, points in series.items()
        ]

    async def requests(
        self,
        tenant_id: UUID,
        page: int,
        limit: int,
        start: datetime | None,
        end: datetime | None,
        deployment_ids: list[UUID],
        search: str | None,
    ) -> tuple[list[UsageRequestRecord], int]:
        filters: dict[str, Any] = {"tenant_id": tenant_id}
        if start is not None and end is not None:
            filters.update(accepted_at__gte=start, accepted_at__lt=end)
        if deployment_ids:
            filters["deployment_id__in"] = deployment_ids

        query = UsageProjectionModel.filter(**filters).using_db(self._connection)
        if search:
            escaped = (
                search.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
            )
            pattern = f"%{escaped}%"
            search_predicate = """
                  AND (
                      p.deployment_name ILIKE $5 ESCAPE $6
                      OR t.id::text ILIKE $5 ESCAPE $6
                      OR t.state ILIKE $5 ESCAPE $6
                      OR t.input_payload::text ILIKE $5 ESCAPE $6
                      OR r.text ILIKE $5 ESCAPE $6
                  )
            """
            search_from_where = """
                FROM inference.usage_projections AS p
                JOIN inference.tasks AS t ON t.id = p.task_id
                LEFT JOIN inference.task_results AS r ON r.task_id = t.id
                WHERE p.tenant_id = $1
                  AND ($2::timestamptz IS NULL OR p.accepted_at >= $2)
                  AND ($3::timestamptz IS NULL OR p.accepted_at < $3)
                  AND (cardinality($4::uuid[]) = 0 OR p.deployment_id = ANY($4::uuid[]))
            """
            values = [tenant_id, start, end, deployment_ids, pattern, "\\"]
            count_rows = cast(
                list[dict[str, int]],
                await self._query_dict(
                    f"SELECT count(*) AS total {search_from_where}{search_predicate}",
                    values,
                ),
            )
            total = count_rows[0]["total"]
            search_rows = cast(
                list[_TaskIdRow],
                await self._query_dict(
                    f"""
                    SELECT p.task_id {search_from_where}{search_predicate}
                    ORDER BY p.accepted_at DESC, p.task_id DESC
                    LIMIT $7 OFFSET $8
                    """,
                    [*values, limit, (page - 1) * limit],
                ),
            )
            selected_ids = [row["task_id"] for row in search_rows]
        else:
            total = await query.count()
            selected_ids = cast(
                list[UUID],
                await query.order_by("-accepted_at", "-task_id")
                .offset((page - 1) * limit)
                .limit(limit)
                .values_list("task_id", flat=True),
            )

        rows = await self._request_rows(selected_ids)
        return [self._request_record(row) for row in rows], total

    async def request(self, tenant_id: UUID, task_id: UUID) -> UsageRequestRecord:
        projection = await (
            UsageProjectionModel.filter(task_id=task_id, tenant_id=tenant_id)
            .using_db(self._connection)
            .first()
        )
        if projection is None:
            raise LookupError(str(task_id))
        rows = await self._request_rows([task_id])
        if not rows:
            raise LookupError(str(task_id))
        return self._request_record(rows[0])

    async def _request_rows(self, task_ids: list[UUID]) -> list[_UsageRequestRow]:
        if not task_ids:
            return []
        placeholders = ", ".join(f"${index}" for index in range(1, len(task_ids) + 1))
        rows = cast(
            list[_UsageRequestRow],
            await self._query_dict(
                f"""
                SELECT t.id AS task_id, t.input_payload, t.state,
                       p.deployment_id, p.deployment_name, p.accepted_at,
                       p.is_trial, p.charged_eur, p.input_tokens, p.output_tokens,
                       r.text AS output, r.completed_at AS result_completed_at,
                       f.code AS failure_code, f.message AS failure_message,
                       f.completed_at AS failure_completed_at,
                       a.attempt_number, w.worker_id
                FROM inference.usage_projections AS p
                JOIN inference.tasks AS t ON t.id = p.task_id
                LEFT JOIN inference.task_results AS r ON r.task_id = t.id
                LEFT JOIN inference.task_failures AS f ON f.task_id = t.id
                LEFT JOIN inference.task_attempts AS a
                    ON a.task_id = t.id AND a.active IS TRUE
                LEFT JOIN inference.worker_sessions AS w ON w.id = a.worker_session_id
                WHERE p.task_id IN ({placeholders})
                ORDER BY p.accepted_at DESC, p.task_id DESC
                """,
                task_ids,
            ),
        )
        return rows

    def _db(self) -> BaseDBAsyncClient:
        return self._connection or connections.get("default")

    async def _query_dict(self, query: str, values: list[Any]) -> list[dict[str, Any]]:
        connection = cast(Any, self._db())
        return await connection.execute_query_dict(query, values)

    def _required_connection(self) -> BaseDBAsyncClient:
        if self._connection is None:
            raise RuntimeError("apply_outcome requires the unit-of-work transaction")
        return self._connection

    @staticmethod
    def _request_record(row: _UsageRequestRow) -> UsageRequestRecord:
        failure = (
            OwnedTaskFailure(
                code=row["failure_code"],
                message=cast(str, row["failure_message"]),
                completed_at=cast(datetime, row["failure_completed_at"]),
            )
            if row["failure_code"] is not None
            else None
        )
        return UsageRequestRecord(
            task_id=row["task_id"],
            deployment_id=row["deployment_id"],
            deployment_name=row["deployment_name"],
            accepted_at=row["accepted_at"],
            input_payload=dict(row["input_payload"]),
            state=TaskState(row["state"]),
            is_trial=row["is_trial"],
            charged_eur=row["charged_eur"],
            input_tokens=row["input_tokens"],
            output_tokens=row["output_tokens"],
            output=row["output"],
            completed_at=(
                row["result_completed_at"]
                if row["output"] is not None
                else failure.completed_at
                if failure is not None
                else None
            ),
            failure=failure,
            attempt=row["attempt_number"],
            worker_id=row["worker_id"],
        )
