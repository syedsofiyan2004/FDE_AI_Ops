from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.telemetry import current_trace_id
from app.modules.audit.models import AuditEvent


def record_event(
    session: AsyncSession,
    *,
    actor_id: UUID | None,
    action: str,
    target_type: str,
    target_id: UUID | None = None,
    before: dict[str, object] | None = None,
    after: dict[str, object] | None = None,
    change_note: str | None = None,
) -> None:
    """Stage an event in the caller's transaction; do not commit independently."""
    session.add(
        AuditEvent(
            actor_id=actor_id,
            action=action,
            target_type=target_type,
            target_id=target_id,
            before=before,
            after=after,
            change_note=change_note,
            trace_id=current_trace_id(),
        )
    )


async def recent_events(session: AsyncSession) -> list[AuditEvent]:
    result = await session.scalars(
        select(AuditEvent).order_by(AuditEvent.occurred_at.desc(), AuditEvent.id).limit(100)
    )
    return list(result)
