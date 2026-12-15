from datetime import UTC, datetime
from typing import Protocol
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.core.errors import AppError
from app.modules.audit.service import record_event
from app.modules.prompts.admin_schemas import (
    CreatePrompt,
    CreateVersion,
    KnowledgeBindingView,
    PromptSummary,
    VersionDetail,
)
from app.modules.prompts.models import Prompt, PromptVersion, PromptVersionStatus


class KnowledgeDirectory(Protocol):
    """The knowledge module's public directory, wired by the composition root."""

    async def base_id_for_key(self, key: str) -> UUID | None: ...

    async def base_keys(self, ids: set[UUID]) -> dict[UUID, str]: ...

    async def is_published(self, base_id: UUID) -> bool: ...


class KnowledgeBaseUnknownError(AppError):
    status_code = 422
    code = "knowledge_base_unknown"
    public_message = "The selected knowledge base does not exist."
    field_path = ("body", "knowledge", "base_key")


class KnowledgeNotPublishedForPromptError(AppError):
    status_code = 409
    code = "knowledge_not_published"
    public_message = (
        "This version uses a knowledge base with no published revision. Publish the knowledge "
        "first so the assistant has approved content to answer from."
    )


def _detail(entry: PromptVersion, keys: dict[UUID, str]) -> VersionDetail:
    detail = VersionDetail.model_validate(entry)
    strategy = entry.knowledge_strategy
    if entry.knowledge_base_id is not None and strategy in ("full_context", "retrieval"):
        detail.knowledge = KnowledgeBindingView(
            base_id=entry.knowledge_base_id,
            base_key=keys.get(entry.knowledge_base_id),
            strategy="full_context" if strategy == "full_context" else "retrieval",
        )
    return detail


class PromptResourceNotFoundError(AppError):
    status_code = 404
    code = "prompt_resource_not_found"
    public_message = "The prompt or version was not found."


class PromptConflictError(AppError):
    status_code = 409
    code = "prompt_conflict"
    public_message = "The prompt key already exists or the selected version is already active."


class PromptActiveChangedError(AppError):
    status_code = 409
    code = "prompt_active_changed"
    public_message = (
        "The active version changed. Reload the history and review it before confirming again."
    )


class PromptSelfPublishError(AppError):
    status_code = 403
    code = "prompt_self_publish_forbidden"
    public_message = (
        "A draft must be published by someone other than its author. Ask another prompt manager "
        "or an administrator to review and publish it."
    )


def ensure_independent_publisher(status: PromptVersionStatus, author: str, actor: UUID) -> None:
    """A draft needs a second person; an archived version was approved when first published."""
    if status is PromptVersionStatus.DRAFT and author == str(actor):
        raise PromptSelfPublishError()


def activation_action(status: PromptVersionStatus) -> str:
    match status:
        case PromptVersionStatus.DRAFT:
            return "prompt.published"
        case PromptVersionStatus.ARCHIVED:
            return "prompt.rolled_back"
        case PromptVersionStatus.ACTIVE:
            raise PromptConflictError()


def _summary(prompt: Prompt, active: int | None, latest: int | None) -> PromptSummary:
    return PromptSummary(
        id=prompt.id,
        key=prompt.key,
        name=prompt.name,
        description=prompt.description,
        active_version=active,
        latest_version=latest,
        updated_at=prompt.updated_at,
    )


async def _prompt(session: AsyncSession, key: str, *, lock: bool = False) -> Prompt:
    query = select(Prompt).where(Prompt.key == key)
    if lock:
        query = query.with_for_update()
    result = await session.scalar(query)
    if result is None:
        raise PromptResourceNotFoundError()
    return result


async def _version(session: AsyncSession, prompt_id: UUID, number: int) -> PromptVersion:
    result = await session.scalar(
        select(PromptVersion).where(
            PromptVersion.prompt_id == prompt_id, PromptVersion.version == number
        )
    )
    if result is None:
        raise PromptResourceNotFoundError()
    return result


class PromptAdminService:
    def __init__(
        self,
        sessions: async_sessionmaker[AsyncSession],
        knowledge: KnowledgeDirectory | None = None,
    ) -> None:
        self.sessions = sessions
        self.knowledge = knowledge

    async def _knowledge_keys(self, entries: list[PromptVersion]) -> dict[UUID, str]:
        ids = {entry.knowledge_base_id for entry in entries if entry.knowledge_base_id is not None}
        if not ids or self.knowledge is None:
            return {}
        return await self.knowledge.base_keys(ids)

    async def history_references(
        self, prompt_ids: set[UUID], version_ids: set[UUID]
    ) -> dict[UUID, tuple[str, int | None]]:
        references: dict[UUID, tuple[str, int | None]] = {}
        if not (prompt_ids or version_ids):
            return references
        async with self.sessions() as session:
            if prompt_ids:
                prompts = await session.execute(
                    select(Prompt.id, Prompt.key).where(Prompt.id.in_(prompt_ids))
                )
                references.update({prompt_id: (key, None) for prompt_id, key in prompts})
            if version_ids:
                versions = await session.execute(
                    select(PromptVersion.id, Prompt.key, PromptVersion.version)
                    .join(Prompt, Prompt.id == PromptVersion.prompt_id)
                    .where(PromptVersion.id.in_(version_ids))
                )
                references.update(
                    {version_id: (key, number) for version_id, key, number in versions}
                )
        return references

    async def list_prompts(self) -> list[PromptSummary]:
        versions = (
            select(
                PromptVersion.prompt_id,
                func.max(PromptVersion.version).label("latest"),
                func.max(PromptVersion.version)
                .filter(PromptVersion.status == PromptVersionStatus.ACTIVE)
                .label("active"),
            )
            .group_by(PromptVersion.prompt_id)
            .subquery()
        )
        async with self.sessions() as session:
            rows = await session.execute(
                select(Prompt, versions.c.active, versions.c.latest)
                .outerjoin(versions, versions.c.prompt_id == Prompt.id)
                .order_by(Prompt.name, Prompt.key)
            )
            return [_summary(prompt, active, latest) for prompt, active, latest in rows]

    async def create_prompt(self, data: CreatePrompt, actor: UUID) -> PromptSummary:
        async with self.sessions.begin() as session:
            prompt = await session.scalar(
                insert(Prompt)
                .values(key=data.key, name=data.name, description=data.description)
                .on_conflict_do_nothing(index_elements=[Prompt.key])
                .returning(Prompt)
            )
            if prompt is None:
                raise PromptConflictError()
            record_event(
                session,
                actor_id=actor,
                action="prompt.created",
                target_type="prompt",
                target_id=prompt.id,
                after={"active_version": None},
            )
            return _summary(prompt, None, None)

    async def versions(self, key: str) -> list[VersionDetail]:
        async with self.sessions() as session:
            prompt = await _prompt(session, key)
            entries = list(
                await session.scalars(
                    select(PromptVersion)
                    .where(PromptVersion.prompt_id == prompt.id)
                    .order_by(PromptVersion.version.desc())
                )
            )
        keys = await self._knowledge_keys(entries)
        return [_detail(entry, keys) for entry in entries]

    async def create_version(self, key: str, data: CreateVersion, actor: UUID) -> VersionDetail:
        base_id: UUID | None = None
        if data.knowledge is not None:
            if self.knowledge is not None:
                base_id = await self.knowledge.base_id_for_key(data.knowledge.base_key)
            if base_id is None:
                raise KnowledgeBaseUnknownError()
        async with self.sessions.begin() as session:
            prompt = await _prompt(session, key, lock=True)
            if data.source_version is not None:
                await _version(session, prompt.id, data.source_version)
            latest = await session.scalar(
                select(func.max(PromptVersion.version)).where(PromptVersion.prompt_id == prompt.id)
            )
            version = PromptVersion(
                prompt_id=prompt.id,
                version=(latest or 0) + 1,
                status=PromptVersionStatus.DRAFT,
                system_prompt=data.system_prompt,
                change_note=data.change_note,
                created_by=str(actor),
                knowledge_base_id=base_id,
                knowledge_strategy=data.knowledge.strategy if data.knowledge else None,
            )
            prompt.updated_at = datetime.now(UTC)
            session.add(version)
            await session.flush()
            record_event(
                session,
                actor_id=actor,
                action="prompt.version_created",
                target_type="prompt_version",
                target_id=version.id,
                after={
                    "version": version.version,
                    "status": version.status,
                    "source_version": data.source_version,
                    "knowledge_strategy": version.knowledge_strategy,
                },
                change_note=data.change_note or None,
            )
            keys = {base_id: data.knowledge.base_key} if base_id and data.knowledge else {}
            return _detail(version, keys)

    async def publish(
        self, key: str, number: int, note: str, actor: UUID, expected_active_id: UUID | None
    ) -> VersionDetail:
        async with self.sessions.begin() as session:
            prompt = await _prompt(session, key, lock=True)
            version = await _version(session, prompt.id, number)
            ensure_independent_publisher(
                PromptVersionStatus(version.status), version.created_by, actor
            )
            if version.knowledge_base_id is not None and (
                self.knowledge is None
                or not await self.knowledge.is_published(version.knowledge_base_id)
            ):
                raise KnowledgeNotPublishedForPromptError()
            previous = await session.scalar(
                select(PromptVersion).where(
                    PromptVersion.prompt_id == prompt.id,
                    PromptVersion.status == PromptVersionStatus.ACTIVE,
                )
            )
            previous_id = previous.id if previous is not None else None
            if previous_id != expected_active_id:
                raise PromptActiveChangedError()
            action = activation_action(PromptVersionStatus(version.status))
            if previous is not None:
                previous.status = PromptVersionStatus.ARCHIVED
                await session.flush()  # PostgreSQL checks the active partial index immediately.
            now = datetime.now(UTC)
            version.status = PromptVersionStatus.ACTIVE
            version.activated_at = prompt.updated_at = now
            record_event(
                session,
                actor_id=actor,
                action=action,
                target_type="prompt_version",
                target_id=version.id,
                before={"active_version": previous.version if previous is not None else None},
                after={"active_version": version.version},
                change_note=note,
            )
            published = version
        keys = await self._knowledge_keys([published])
        return _detail(published, keys)
