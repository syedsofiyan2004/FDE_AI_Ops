import re
from typing import Protocol
from uuid import UUID

from sqlalchemy import select, tuple_
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.core.telemetry import current_trace_id
from app.modules.audit.models import AuditEvent
from app.modules.audit.schemas import EventQuery, EventResponse, PromptTarget

_NUMBER_FIELDS = frozenset({"active_version", "version", "source_version", "restored_from_version"})
_KNOWLEDGE_TARGETS = frozenset(
    {"knowledge_base", "knowledge_document_version", "knowledge_revision"}
)
_KNOWLEDGE_NUMBERS = frozenset(
    {
        "version",
        "source_version",
        "document_version",
        "published_version",
        "document_count",
        "chunk_count",
        "evidence_count",
    }
)
_KNOWLEDGE_STATUSES = frozenset(
    {
        "draft",
        "in_review",
        "approved",
        "published",
        "superseded",
        "rejected",
        "withdrawn",
        "processing",
        "ready",
        "failed",
    }
)
_SHA256 = re.compile(r"[0-9a-f]{64}")
_RETRIEVAL_LIMITS: dict[str, tuple[float, float]] = {
    "top_k": (1, 8),
    "candidates": (5, 50),
    "min_similarity": (0, 1),
    "min_support": (0, 1),
    "max_context_chars": (500, 60_000),
}
_CONFIG_SETTINGS = {
    "model": str,
    "temperature": float,
    "max_output_tokens": int,
    "timeout_seconds": float,
    "keep_alive": str,
}
_MODEL = re.compile(r"[A-Za-z0-9][A-Za-z0-9_./:-]{0,199}")
_KEEP_ALIVE = re.compile(r"-?[0-9]{1,9}[smh]?")
_BUNDLES = frozenset({"administrator", "auditor", "prompt_manager", "support_analyst"})


def _settings(value: object) -> dict[str, object] | None:
    if not isinstance(value, dict):
        return None
    result: dict[str, object] = {}
    for key, expected in _CONFIG_SETTINGS.items():
        item: object = value.get(key)
        if expected is str:
            pattern = _MODEL if key == "model" else _KEEP_ALIVE
            valid = isinstance(item, str) and pattern.fullmatch(item) is not None
        elif expected is int:
            valid = type(item) is int and 1 <= item <= 4096
        else:
            valid = (
                isinstance(item, int | float) and not isinstance(item, bool) and 0 <= item <= 600
            )
        if valid:
            result[key] = item
    provider: object = value.get("provider")
    if provider in ("ollama", "bedrock"):
        result["provider"] = provider
    if provider == "bedrock":
        for key in ("keep_alive", "temperature"):
            if key in value and value[key] is None:
                result[key] = None
    for key, (low, high) in (("context_window", (2048, 32768)), ("seed", (0, 2_147_483_647))):
        item = value.get(key)
        if type(item) is int and low <= item <= high:
            result[key] = item
    retrieval = value.get("retrieval")
    if isinstance(retrieval, dict):
        safe: dict[str, object] = {}
        if retrieval.get("mode") in ("dense", "hybrid"):
            safe["mode"] = retrieval["mode"]
        for name, (minimum, maximum) in _RETRIEVAL_LIMITS.items():
            item = retrieval.get(name)
            if (
                isinstance(item, int | float)
                and not isinstance(item, bool)
                and minimum <= item <= maximum
            ):
                safe[name] = item
        if safe:
            result["retrieval"] = safe
    return result or None


def _knowledge_snapshot(values: dict[str, object]) -> dict[str, object]:
    safe: dict[str, object] = {}
    for key in sorted(_KNOWLEDGE_NUMBERS & values.keys()):
        item = values[key]
        if item is None or (type(item) is int and 0 <= item <= 2_147_483_647):
            safe[key] = item
    for key in ("status", "state"):
        if values.get(key) in _KNOWLEDGE_STATUSES:
            safe[key] = values[key]
    for key in ("manifest_sha256", "normalized_sha256"):
        item = values.get(key)
        if isinstance(item, str) and _SHA256.fullmatch(item):
            safe[key] = item
    for key in ("revoked", "replaced"):
        if type(values.get(key)) is bool:
            safe[key] = values[key]
    return safe


def _snapshot(target: str, values: dict[str, object] | None) -> dict[str, object] | None:
    """Keep the recorded public metadata shape; never pass arbitrary JSONB to the browser."""
    if values is None:
        return None
    safe: dict[str, object] = {}
    if target in {"prompt", "prompt_version", "runtime_config_version"}:
        for key in sorted(_NUMBER_FIELDS & values.keys()):
            item = values[key]
            if item is None or type(item) is int:
                safe[key] = item
    if target == "prompt_version" and values.get("status") in ("draft", "active", "archived"):
        safe["status"] = values["status"]
    if target == "prompt_version" and values.get("knowledge_strategy") in (
        "full_context",
        "retrieval",
    ):
        safe["knowledge_strategy"] = values["knowledge_strategy"]
    if target == "runtime_config_version":
        settings = _settings(values.get("settings"))
        if settings is not None:
            safe["settings"] = settings
    if target in _KNOWLEDGE_TARGETS:
        safe.update(_knowledge_snapshot(values))
    if target == "user":
        bundles = values.get("bundles")
        if isinstance(bundles, list):
            safe["bundles"] = [
                item for item in bundles if isinstance(item, str) and item in _BUNDLES
            ]
    return safe or None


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


async def list_events(
    session: AsyncSession, filters: EventQuery, *, actor_id: UUID | None
) -> list[EventResponse]:
    statement = select(AuditEvent)
    if actor_id is not None:
        statement = statement.where(AuditEvent.actor_id == actor_id)
    if filters.start is not None:
        statement = statement.where(AuditEvent.occurred_at >= filters.start)
    if filters.end is not None:
        statement = statement.where(AuditEvent.occurred_at < filters.end)
    if filters.action is not None:
        statement = statement.where(AuditEvent.action == filters.action)
    if filters.target_type is not None:
        statement = statement.where(AuditEvent.target_type == filters.target_type)
    if filters.before_id is not None:
        previous = await session.scalar(
            select(AuditEvent.occurred_at).where(AuditEvent.id == filters.before_id)
        )
        if previous is None:
            return []
        statement = statement.where(
            tuple_(AuditEvent.occurred_at, AuditEvent.id) < tuple_(previous, filters.before_id)
        )
    rows = await session.scalars(
        statement.order_by(AuditEvent.occurred_at.desc(), AuditEvent.id.desc()).limit(filters.limit)
    )
    return [
        EventResponse(
            id=row.id,
            occurred_at=row.occurred_at,
            actor_id=row.actor_id,
            actor_username=None,
            action=row.action,
            target_type=row.target_type,
            target_id=row.target_id,
            before=_snapshot(row.target_type, row.before),
            after=_snapshot(row.target_type, row.after),
            change_note=row.change_note,
            trace_id=row.trace_id,
            prompt=None,
        )
        for row in rows
    ]


class AccountDirectory(Protocol):
    async def find_account_id(self, username: str) -> UUID | None: ...
    async def account_usernames(self, ids: set[UUID]) -> dict[UUID, str]: ...


class PromptDirectory(Protocol):
    async def history_references(
        self, prompt_ids: set[UUID], version_ids: set[UUID]
    ) -> dict[UUID, tuple[str, int | None]]: ...


async def history(
    sessions: async_sessionmaker[AsyncSession],
    accounts: AccountDirectory,
    prompts: PromptDirectory | None,
    filters: EventQuery,
) -> list[EventResponse]:
    actor_id = filters.actor_id
    if filters.actor is not None:
        actor_id = await accounts.find_account_id(filters.actor)
        if actor_id is None:
            return []
    async with sessions() as session:
        events = await list_events(session, filters, actor_id=actor_id)
    actors = await accounts.account_usernames(
        {event.actor_id for event in events if event.actor_id is not None}
    )
    targets = (
        await prompts.history_references(
            {
                event.target_id
                for event in events
                if event.target_type == "prompt" and event.target_id is not None
            },
            {
                event.target_id
                for event in events
                if event.target_type == "prompt_version" and event.target_id is not None
            },
        )
        if prompts is not None
        else {}
    )
    for event in events:
        if event.actor_id is not None:
            event.actor_username = actors.get(event.actor_id)
        if event.target_id is not None and (prompt := targets.get(event.target_id)) is not None:
            event.prompt = PromptTarget(key=prompt[0], version=prompt[1])
    return events
